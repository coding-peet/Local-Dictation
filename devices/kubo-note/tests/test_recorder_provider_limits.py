from contextlib import closing
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
from bridge import Bridge
from recorder_delivery import _calendar_event, _title_plan, plan_digest
from recording_parts import SegmentedTranscription
from test_long_recording import wav
from test_workspace_recorder_delivery import FakeTasks, TARGET


class ArchivedTasksTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.api = Mock()
        self.api.tasklists.return_value.get.side_effect = lambda *, tasklist: Mock(
            execute=lambda: {"id": "acct"} if tasklist == "@default" else {"id": "general", "title": "General"})
        self.enterContext(patch("recorder_delivery._api")).return_value.__enter__.return_value = self.api
        self.title = self.enterContext(patch("recorder_delivery.note_title", return_value="Entire recording"))
        self.config = {"processing_mode": "kubo", "google_routes": {"general": {"id": "general", "title": "General"}}}
        self.device = TARGET["note_id"]
        self.note = TARGET["first_note"]

    def receipt(self, full, pieces=None):
        store = SegmentedTranscription(self.state)
        pieces = pieces or [full]
        self.assertEqual(full, " ".join(pieces))
        # Keep the host PCM fixture small while exercising the real multipart intake and receipt.
        with patch("recording_parts.PART_BYTES", 96000):
            pcm = b"\x01\x02" * 48000
            for index, piece in enumerate(pieces):
                result = store.receive(self.device, self.note, index, len(pieces), zlib.crc32(pcm), wav(pcm),
                                       lambda audio: {"text": piece})
        return result["text"]

    def run_route(self, route, text, **fields):
        body = {"note": self.note, "text": text, "reasonCodes": True, **fields}
        return Bridge(self.state, self.config).dispatch("/pala/recorder-" + route, json.dumps(body).encode(),
                                                       "application/json", device=self.device)

    def test_wire_boundary_archive_and_retry_deliver_one_clean_preview(self):
        for byte_count in (31999, 32000, 32001):
            with self.subTest(byte_count=byte_count):
                self.note += 1
                remainder = byte_count - 3 - 3 * 8000
                pieces = ["ž" * 4000] * 3 + ["ž" * (remainder // 2) + "x" * (remainder % 2)]
                full = " ".join(pieces)
                self.assertEqual(len(full.encode()), byte_count)
                wire = self.receipt(full, pieces)
                created = {}
                def insert(*, tasklist, body):
                    saved = {"id": str(self.note), **body}
                    created.update(saved)
                    return Mock(execute=lambda: saved)
                tasks = self.api.tasks.return_value
                tasks.insert.side_effect = insert
                tasks.get.return_value.execute.side_effect = lambda: created.copy()
                initial = self.run_route("plan", wire, plan="", ownerProtocol=True)
                self.assertIn("digest", initial)
                again = self.run_route("plan", wire, plan=initial["plan"], ownerProtocol=True)
                self.assertEqual(again, initial)
                self.assertTrue(self.run_route("apply", wire, mode="write", ownerProtocol=True, **again)["confirmed"])
                self.assertTrue(self.run_route("apply", wire, mode="reconcile", ownerProtocol=True, **again)["confirmed"])
                self.assertEqual(tasks.insert.call_count, 1)
                self.assertTrue(created["notes"].startswith(full[:100]))
                self.assertLess(len(created["notes"]), len(full))
                self.assertIn("Web Companion", created["notes"])
                self.assertNotIn(str(self.note), created["notes"])
                self.assertTrue(any(f.read_bytes() == full.encode() for f in
                                    (self.state / "recording-transcripts").glob("*.txt")))
                self.title.assert_called_with(full)
                tasks.insert.reset_mock()

    def test_provider_size_boundary_counts_astral_text_and_preserves_accepted_notes(self):
        for body, compact in [("📌" * 4096, False), ("📌" * 4096 + "a", True)]:
            with self.subTest(compact=compact):
                self.note += 1
                wire = self.receipt(body)
                plan = self.run_route("plan", wire, plan="")
                self.assertIn("digest", plan)
                from recorder_delivery import prepare_delivery
                with prepare_delivery(self.state, self.config, self.device, self.note, None, wire, plan=plan["plan"]) as ready:
                    self.assertEqual(ready.actions[0][1] == body, not compact)

    def test_unseen_archive_tail_must_match_durable_piece_and_affects_claim(self):
        full = "ordinary recording. " * 1700 + "end."
        wire = self.receipt(full)
        claim = self.run_route("plan", wire, plan="")
        self.assertIn("digest", claim)
        path, = (self.state / "recording-transcripts").glob("*.txt")
        path.write_text(full + " Pridaj do kalendára.", encoding="utf-8")
        self.assertFalse(self.run_route("apply", wire, mode="write", **claim)["confirmed"])
        self.api.tasks.return_value.insert.assert_not_called()

    def test_late_explicit_destination_does_not_send_a_truncated_task(self):
        full = "slovo " * 5800 + "pridaj do kalendára."
        wire = self.receipt(full)
        event = self.enterContext(patch("recorder_delivery._calendar_plan", side_effect=ValueError("captured full")))
        self.config.update(destination="google", calendar="primary")
        with self.assertRaisesRegex(ValueError, "captured full"):
            self.run_route("plan", wire, plan="")
        self.assertEqual(event.call_args.args[0], full)
        self.api.tasks.return_value.insert.assert_not_called()

    def test_mcp_archived_ordinary_note_and_explicit_command(self):
        self.config["workspace_tasks_delivery"] = TARGET
        client = FakeTasks()
        self.enterContext(patch("workspace_tasks_delivery.connected_tasks")).return_value.__enter__.return_value = client
        full = "📌" * 8200 + " last phrase."
        wire = self.receipt(full)
        initial = self.run_route("plan", wire, plan="")
        self.assertIn("digest", initial)
        self.assertTrue(self.run_route("apply", wire, mode="write", **initial)["confirmed"])
        self.assertTrue(self.run_route("apply", wire, mode="reconcile", **initial)["confirmed"])
        self.assertEqual(len(client.creates), 1)
        self.assertIn("Web Companion", client.creates[0][2])
        self.note += 1
        command_wire = self.receipt(full + " Pridaj do kalendára.")
        self.assertFalse(self.run_route("plan", command_wire, plan="")["confirmed"])
        self.assertEqual(len(client.creates), 1)


class CalendarClaimsTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.grant = Mock(account="", refresh_token="old", scopes=["https://www.googleapis.com/auth/calendar.calendarlist.readonly"])
        self.enterContext(patch("google_store.google_credentials", return_value=self.grant))
        self.primary = "one@example.test"
        self.config = {"destination": "google", "calendar": "primary", "timezone": "UTC"}
        self.api = self.enterContext(patch("googleapiclient.discovery.build")).return_value
        self.api.calendarList.return_value.get.side_effect = lambda calendarId, **_: Mock(execute=lambda: {
            "id": self.primary if calendarId == "primary" else calendarId,
            "primary": calendarId == "primary", "accessRole": "owner"})
        self.events = self.api.events.return_value
        self.events.get.side_effect = self.read_request
        self.events.insert.side_effect = self.insert_request
        self.rows = {}
        self.timeout_after_insert = False
        self.payload = {"note": 51, "text": "Do kalendára zajtra porada.", "captured": "2032-01-02T10:00:00Z",
                        "plan": _title_plan("C1 203201031000 30 5 Porada"), "reasonCodes": True, "ownerProtocol": True}

    def read_request(self, *, calendarId, eventId):
        def execute():
            row = self.rows[(calendarId, eventId)]
            return {**row, "start": {"dateTime": "2032-01-03T10:00:00Z"},
                    "end": {"dateTime": "2032-01-03T10:30:00Z"}}
        return Mock(execute=execute)

    def insert_request(self, *, calendarId, body):
        def execute():
            self.rows[(calendarId, body["id"])] = {**body, "creator": {"email": self.primary}}
            if self.timeout_after_insert:
                raise TimeoutError("lost reply")
            return self.rows[(calendarId, body["id"])]
        return Mock(execute=execute)

    def route(self, verb, **extra):
        return Bridge(self.state, self.config).dispatch("/pala/recorder-" + verb,
            json.dumps({**self.payload, **extra}).encode(), "application/json", device="dev")

    def test_same_account_renewal_recovers_lost_response_once_and_other_account_is_held(self):
        original = self.route("plan")
        self.assertIn("digest", original)
        self.timeout_after_insert = True
        self.assertFalse(self.route("apply", mode="write", **original)["confirmed"])
        self.grant.refresh_token = "renewed"
        self.assertEqual(self.route("plan"), original)
        self.primary = "another@example.test"
        self.assertFalse(self.route("apply", mode="write", **original)["confirmed"])
        self.primary = "one@example.test"
        self.timeout_after_insert = False
        self.assertTrue(self.route("apply", mode="write", **original)["confirmed"])
        self.assertTrue(self.route("apply", mode="reconcile", **original)["confirmed"])
        self.assertEqual(self.events.insert.call_count, 1)
        self.assertEqual({key[0] for key in self.rows}, {self.primary})

    def test_definitively_denied_insert_can_resume_after_consent_but_denied_readback_cannot_reinsert(self):
        from googleapiclient.errors import HttpError
        from httplib2 import Response
        denial = HttpError(Response({"status": "403"}), b"{}")
        claim = self.route("plan")
        self.events.insert.side_effect = lambda **_: Mock(execute=Mock(side_effect=denial))
        self.assertFalse(self.route("apply", mode="write", **claim)["confirmed"])
        self.assertEqual(self.rows, {})
        self.grant.refresh_token = "reauthorized"
        self.assertEqual(self.route("plan"), claim)
        self.events.insert.side_effect = self.insert_request
        self.events.get.side_effect = lambda **_: Mock(execute=Mock(side_effect=denial))
        self.assertFalse(self.route("apply", mode="write", **claim)["confirmed"])
        self.assertEqual(len(self.rows), 1)
        self.events.get.side_effect = self.read_request
        self.assertTrue(self.route("apply", mode="write", **claim)["confirmed"])
        self.assertEqual(self.events.insert.call_count, 2)

    def seed_legacy(self):
        p = self.payload
        event = _calendar_event(p["plan"])
        digest = plan_digest("dev", p["note"], p["captured"], p["text"], hashlib.sha256(b"old").hexdigest(),
                             self.config["calendar"], "calendar", p["plan"], ["UTC", event])
        with closing(sqlite3.connect(self.state / "calendar-attempts.sqlite")) as db, db:
            db.execute("CREATE TABLE recorder_attempts (digest TEXT PRIMARY KEY, device TEXT, note INTEGER, owner TEXT)")
            db.execute("INSERT INTO recorder_attempts VALUES (?,?,?,?)", (digest, "dev", p["note"], "a" * 32))
        self.grant.refresh_token = "renewed"
        return digest, hashlib.sha256(("work1-" + digest).encode()).hexdigest()

    def test_old_account_label_cannot_bind_another_principals_grant(self):
        p = self.payload
        old = plan_digest("dev", p["note"], p["captured"], p["text"], "old@example.test",
                          self.config["calendar"], "calendar", p["plan"], ["UTC", _calendar_event(p["plan"])])
        self.seed_legacy()
        with closing(sqlite3.connect(self.state / "calendar-attempts.sqlite")) as db, db:
            db.execute("UPDATE recorder_attempts SET digest=?", (old,))
        self.grant.account = "old@example.test"
        self.assertEqual(self.route("plan").get("reason"), "plan_conflict")
        self.events.insert.assert_not_called()

    def test_events_only_existing_grant_uses_provider_identity_or_requests_sign_in(self):
        self.grant.scopes = ["https://www.googleapis.com/auth/calendar.events.owned"]
        list_events = self.events.list.return_value.execute
        list_events.return_value = {"accessRole": "owner", "items": [
            {"organizer": {"email": self.primary, "self": True}},
            {"organizer": {"email": "guest@example.test"}}]}
        claim = self.route("plan")
        self.assertIn("digest", claim)
        self.grant.refresh_token = "new"
        self.assertEqual(self.route("plan"), claim)
        list_events.return_value = {"accessRole": "owner", "items": []}
        self.assertEqual(self.route("plan").get("reason"), "account_unavailable")
        self.events.insert.assert_not_called()

    def test_rotated_legacy_claim_needs_event_on_original_calendar_from_original_creator(self):
        self.config["calendar"] = "shared@example.test"
        old, event_id = self.seed_legacy()
        original = self.primary
        saved = {"id": event_id, "summary": "Porada", "creator": {"email": original},
                 "organizer": {"self": True, "email": self.config["calendar"]},
                 "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 5}]}}
        for primary, row in ((original, None), ("another@example.test", saved), (original, {**saved, "summary": "Other"})):
            with self.subTest(primary=primary, row=row):
                self.primary = primary
                if row:
                    self.rows[(self.config["calendar"], event_id)] = row
                result = self.route("plan")
                self.assertEqual(result.get("reason"), "plan_conflict")
                self.assertFalse(self.route("apply", digest=old, owner="a" * 32, mode="write")["confirmed"])
        self.primary = original
        self.rows[(self.config["calendar"], event_id)] = saved
        claim = self.route("plan")
        self.assertEqual((claim.get("digest"), claim.get("owner")), (old, "a" * 32))
        self.assertTrue(self.route("apply", mode="write", **claim)["confirmed"])
        self.events.insert.assert_not_called()
