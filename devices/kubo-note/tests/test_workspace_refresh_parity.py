"""Exercise the shared Workspace read and authenticated snapshot sender."""
from contextlib import ExitStack, nullcontext
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / 'mac-bridge'))

from test_usb_sync import FakePala, PREFIX, TOKEN
from test_usb_weather import ManualHomePala
import usb_sync

from provider_task_views import AccessRevoked, TaskViewSnapshot, ViewItem
from workspace_calendar_feed import WorkspaceCalendarFeed
from workspace_sync import PairedWorkspaceSnapshot


class WorkspaceFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(ZoneInfo('Europe/Bratislava'))
        self.latest = self.snapshot('New provider item')
        self.read_calls = 0
        self.feed = WorkspaceCalendarFeed('test-note', 'list', SimpleNamespace(
            account_id=lambda: 'test-account', refresh=self.read), 'Europe/Bratislava')
        self.feed._day = self.now.date()
        self.feed._current = self.snapshot('Previous item')
        self.feed._next = float('inf')

    def snapshot(self, title):
        row = ViewItem('list', 'Fixture list', title, title, self.now.date(), False)
        return TaskViewSnapshot('online', self.now, (row,), (row,), saved_list_title='Fixture list')

    def read(self, views, selection):
        self.read_calls += 1
        return self.latest

    def request(self, note='test-note', timeout=1):
        return self.feed.payload_for(note, include_saved=True, refresh_timeout=timeout)

    def test_on_demand_read_replaces_warm_calendar_and_saved_items(self):
        warm = self.feed.payload_for('test-note', include_saved=True)
        self.assertEqual(warm['saved']['rows'][0]['title'], 'Previous item')
        self.assertEqual(self.read_calls, 0)
        result = self.request()
        self.assertEqual(result['rows'][0]['title'], 'New provider item')
        self.assertEqual(result['saved']['rows'][0]['title'], 'New provider item')
        self.assertEqual(self.read_calls, 1)

    def test_prior_days_inflight_read_cannot_satisfy_today(self):
        started, release = Event(), Event()
        today = self.now.date()
        yesterday = today - timedelta(days=1)
        days = []

        def read(views, selection):
            days.append(selection.calendar_start)
            if selection.calendar_start == yesterday:
                started.set()
                release.wait(5)
                return self.snapshot('Yesterday')
            return self.latest

        with patch.object(self.feed._reader, 'refresh', read):
            with self.feed._lock:
                prior = self.feed._schedule(yesterday, force=True)
            self.assertTrue(started.wait(2))
            wait = prior.wait

            def finish_prior(timeout):
                release.set()
                return wait(timeout)

            try:
                with patch.object(prior, 'wait', finish_prior):
                    result = self.request()
            finally:
                release.set()
        self.assertEqual(result['saved']['rows'][0]['title'], 'New provider item')
        self.assertEqual(days, [yesterday, today])

    def test_gesture_crossing_local_midnight_returns_the_new_days_view(self):
        class Clock(datetime):
            instant = self.now.replace(hour=23, minute=59, second=59, microsecond=999000)

            @classmethod
            def now(cls, zone):
                return cls.instant.astimezone(zone)

        days = []

        def read(views, selection):
            days.append(selection.calendar_start)
            updated = Clock.instant
            if len(days) == 1:
                Clock.instant += timedelta(milliseconds=2)
            item = ViewItem("list", "List", "row", "Current day", selection.calendar_start, False)
            return TaskViewSnapshot("online", updated, (item,), (item,), saved_list_title="List")

        with patch("workspace_calendar_feed.datetime", Clock), patch.object(self.feed._reader, "refresh", read):
            payload = self.request()
        self.assertEqual(payload.get("status"), "online")
        self.assertEqual(payload["rows"][0]["start"], (self.now.date() + timedelta(days=1)).isoformat())
        self.assertEqual(days, [self.now.date(), self.now.date() + timedelta(days=1)])

    def test_foreign_paired_note_cannot_trigger_a_source_read(self):
        self.assertIsNone(self.request(note='other-note'))
        self.assertEqual(self.read_calls, 0)

    def test_denied_provider_snapshot_has_a_distinct_on_demand_status(self):
        self.latest = TaskViewSnapshot("unavailable", denied=True)
        self.assertEqual(self.request(), {"status": "denied"})
        self.assertEqual(self.feed.payload_for("test-note", include_saved=True), {"status": "unavailable"})

    def test_transient_account_lookup_does_not_leave_refresh_worker_locked(self):
        with patch.object(self.feed._reader, "account_id", side_effect=OSError("temporary fault")):
            self.assertEqual(self.request(), {"status": "unavailable"})
        self.assertEqual(self.request()["status"], "online")

    def test_only_valid_hw_serials_match_case_and_windows_usb_octets(self):
        self.feed.note_id = "70:04:1D:D7:B1:28"
        self.assertEqual(self.request(note="70041dd7b128")["status"], "online")
        self.assertEqual(self.request(note="70:04:1D:D7:B1:28")["status"], "online")
        self.assertIsNone(self.request(note="70:04:1D:D7:B1:29"))
        self.assertIsNone(self.request(note="7004:1dd7:b128"))
        self.feed.note_id = "note-X"
        self.assertIsNone(self.request(note="note-x"))
        self.assertEqual(self.read_calls, 2)

    def test_timed_out_forced_read_returns_unavailable_without_replacing_cache(self):
        release = Event()

        def slow_read(views, selection):
            release.wait(2)
            return self.latest

        try:
            with patch.object(self.feed._reader, 'refresh', slow_read):
                self.assertEqual(self.request(timeout=.01), {'status': 'unavailable'})
                warm = self.feed.payload_for('test-note', include_saved=True)
                self.assertEqual(warm['saved']['rows'][0]['title'], 'Previous item')
        finally:
            release.set()


class WorkspaceSourceStatusTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("requests.adapters.HTTPAdapter.send",
                                side_effect=AssertionError("Workspace fixtures must use local provider responses")))
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        self.grant = self.state / "workspace-read-token.json"
        config = {"workspace_calendar": {"note_id": "paired", "saved_list_id": "list"},
                  "device_tokens": {"paired": "fixture-pair"}}
        (self.state / "config.json").write_text(json.dumps(config), encoding="utf-8")
        self.https = PairedWorkspaceSnapshot(self.state, config)
        self.watcher = PairedWorkspaceSnapshot(self.state, config)

    @staticmethod
    def grant_data(account, *, authorized=True):
        from workspace_tasks_mcp import _scopes
        return json.dumps({"refresh_token": account, "scopes": _scopes("primary") if authorized else [],
                           "client_id": "fixture", "client_secret": "fixture"}).encode()

    def set_grant(self, account, *, authorized=True):
        self.grant.write_bytes(self.grant_data(account, authorized=authorized))

    @staticmethod
    def account_rows(reader, views, selection):
        now = datetime.now(selection.zone)
        title = {"fixture-one": "First account", "fixture-two": "Second account"}[
            reader._session.credentials.refresh_token]
        item = ViewItem("list", "List", title, title, selection.calendar_start, False)
        return TaskViewSnapshot("online", now, (item,), (item,), saved_list_title="List")

    def https_read(self):
        return self.https.payload_for("paired", include_saved=True, refresh_timeout=2)

    def watcher_read(self):
        return json.loads(self.watcher.read("paired"))

    def assert_account(self, payload, title):
        self.assertEqual(payload.get("status"), "online")
        self.assertEqual([row["title"] for row in payload["rows"]], [title])
        self.assertEqual([row["title"] for row in payload["saved"]["rows"]], [title])

    def test_both_running_consumers_reload_approved_grant_even_with_same_file_times(self):
        self.set_grant("fixture-one")
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            for read in (self.https_read, self.watcher_read):
                self.assert_account(read(), "First account")
            times = self.grant.stat()
            self.set_grant("fixture-two")
            os.utime(self.grant, ns=(times.st_atime_ns, times.st_mtime_ns))
            for read in (self.https_read, self.watcher_read):
                with self.subTest(consumer=read.__name__):
                    self.assert_account(read(), "Second account")
            self.grant.unlink()
            for read in (self.https_read, self.watcher_read):
                self.assertEqual(read(), {"status": "denied"})
            self.set_grant("fixture-two", authorized=False)
            for read in (self.https_read, self.watcher_read):
                self.assertEqual(read(), {"status": "denied"})
            self.set_grant("fixture-two")
            for read in (self.https_read, self.watcher_read):
                self.assert_account(read(), "Second account")

    def test_replacement_without_current_rows_clears_the_notes_old_account_cache(self):
        self.set_grant("fixture-one")
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assert_account(self.https_read(), "First account")
        self.set_grant("fixture-two")
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", return_value=TaskViewSnapshot("unavailable")):
            self.assertEqual(self.https_read(), {"status": "denied"})
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assert_account(self.https_read(), "Second account")

    def test_replacement_during_credential_loading_cannot_relabel_the_old_session(self):
        from workspace_tasks_mcp import parse_read_grant

        self.set_grant("fixture-one")

        def replace_before_reader(raw, calendar):
            self.set_grant("fixture-two")
            return parse_read_grant(raw, calendar)

        with patch("workspace_tasks_mcp.parse_read_grant", replace_before_reader), \
                patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assertEqual(self.https_read(), {"status": "denied"})
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assert_account(self.https_read(), "Second account")

    def test_replacement_during_background_cache_readback_cannot_publish_old_rows(self):
        from workspace_calendar_feed import calendar_payload

        self.set_grant("fixture-one")
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assert_account(self.https_read(), "First account")

            def replace_before_return(snapshot, **options):
                payload = calendar_payload(snapshot, **options)
                self.set_grant("fixture-two")
                return payload

            with patch("workspace_calendar_feed.calendar_payload", replace_before_return):
                self.assertEqual(self.https.payload_for("paired", include_saved=True), {"status": "denied"})
            self.assert_account(self.https_read(), "Second account")

    def test_desktop_replacement_while_old_account_read_is_inflight(self):
        import bridge_preferences
        from workspace_tasks_mcp import parse_read_grant

        self.set_grant("fixture-one")
        (self.state / "workspace-tasks-client.json").touch()
        approved = parse_read_grant(self.grant_data("fixture-two"), "primary")
        from test_workspace_tasks_mcp import Session
        provider = Session([{"taskLists": [{"id": "list", "title": "Notes"}]}, {}, {}])

        def check_account(session, method, url, **options):
            self.assertEqual(session.credentials.refresh_token, "fixture-two")
            return provider.request(method, url, **options)

        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", self.account_rows):
            self.assert_account(self.https_read(), "First account")
            self.assert_account(self.watcher_read(), "First account")

        started, release = Event(), Event()

        def read(reader, views, selection):
            if reader._session.credentials.refresh_token == "fixture-one":
                started.set()
                release.wait(5)
            return self.account_rows(reader, views, selection)

        old = []
        with patch("workspace_tasks_mcp.GoogleTasksMcp.refresh", read):
            thread = Thread(target=lambda: old.append(self.https_read()))
            thread.start()
            try:
                self.assertTrue(started.wait(2))
                with patch.object(bridge_preferences, "STATE", self.state), \
                        patch("workspace_tasks_mcp.authorize_read_grant", return_value=approved), \
                        patch("google.auth.transport.requests.AuthorizedSession.request", check_account):
                    response = bridge_preferences.dispatch({"op": "bridge.processing.google.login",
                                                            "provider": "workspace"})
                    self.assertTrue(response["processing"]["workspaceLoginConfigured"])
                queries = [options["json"]["params"] for _, _, options in provider.calls]
                self.assertEqual([query["name"] for query in queries], ["list_task_lists", "list_tasks", "list_events"])
                self.assertEqual(queries[1]["arguments"]["filter"]["taskListId"], "list")
                self.assertEqual(queries[2]["arguments"]["calendarId"], "primary")
                self.assert_account(self.https_read(), "Second account")
                self.assert_account(self.watcher_read(), "Second account")
            finally:
                release.set()
                thread.join(3)
            self.assertFalse(thread.is_alive())
            self.assertEqual(old, [{"status": "unavailable"}])
            self.assert_account(self.https.payload_for("paired", include_saved=True), "Second account")

    def test_transient_setup_failure_preserves_cache_over_both_response_forms(self):
        source = PairedWorkspaceSnapshot(Path("unused"), {"workspace_calendar": {"note_id": "paired"}})
        with patch("workspace_sync.configured_calendar_feed", side_effect=OSError("temporary fault")):
            self.assertEqual(source.payload_for("paired", include_saved=True, refresh_timeout=1),
                             {"status": "unavailable"})
            self.assertEqual(source.read("paired"), b'{"status":"unavailable"}')

    def test_explicit_revocation_is_distinct_from_unconfigured_workspace(self):
        source = PairedWorkspaceSnapshot(Path("unused"), {"workspace_calendar": {"note_id": "paired"}})
        with patch("workspace_sync.configured_calendar_feed", side_effect=AccessRevoked("grant removed")):
            self.assertEqual(source.payload_for("paired", include_saved=True, refresh_timeout=1), {"status": "denied"})
            self.assertEqual(source.read("paired"), b'{"status":"denied"}')
        unconfigured = PairedWorkspaceSnapshot(Path("unused"), {})
        self.assertIsNone(unconfigured.payload_for("paired", include_saved=True, refresh_timeout=1))
        self.assertEqual(unconfigured.read("paired"), b'{"status":"unsupported"}')


class PairedWorkspaceNote(ManualHomePala):
    write_chunk = 224

    def __init__(self, *, request=17, receipt_status="online", corrupt=False):
        super().__init__(supports_manual=True)
        self.request = request
        self.receipt_status = receipt_status
        self.corrupt = corrupt
        self.received = bytearray()
        self.saved = None

    def write(self, frame):
        command, *args = frame[len(PREFIX):].decode("ascii").split()
        if command == "WORKSPACE-REQUEST":
            value = str(self.request)
            self.reply(f"WORKSPACE {value} {self.proof(f'workspace {value}')}")
        elif command == "WORKSPACE-BEGIN":
            manifest, signature = args
            assert signature == self.proof(f"workspace-begin {manifest}")
            self.generation, self.length, self.digest = manifest.split(",")
            assert self.generation == str(self.request)
            self.reply("OK")
        elif command == "WORKSPACE-PUT":
            assert self.length and int(args[0]) == len(self.received)
            self.received.extend(bytes.fromhex(args[1]))
            self.reply("OK")
        elif command == "WORKSPACE-COMMIT":
            generation, signature = args
            assert generation == self.generation
            assert signature == self.proof(f"workspace-commit {generation}")
            assert len(self.received) == int(self.length)
            assert hashlib.sha256(self.received).hexdigest() == self.digest
            if self.receipt_status == "online":
                self.saved = bytes(self.received)
            receipt = f"{generation},{self.digest},{self.receipt_status}"
            proof = self.proof(f"workspace-saved {receipt}")
            self.reply(f"WORKSPACE-SAVED {receipt} {proof if not self.corrupt else 'wrong'}")
        else:
            return super().write(frame)
        self.assert_frame(frame)
        self.calls.append((command, args))
        return len(frame)


class WorkspaceWireTests(unittest.TestCase):
    def sync(self, note, read):
        return usb_sync.sync_requested_workspace(note, TOKEN, read)

    def test_paired_snapshot_verifies_utf8_payload_on_cdc_and_ble_frame_sizes(self):
        item = "Test \u0161\u00fa"
        payload = json.dumps({"status": "online", "saved": {"rows": [item] * 30}},
                             ensure_ascii=False).encode("utf-8")
        for chunk in (96, 224):
            with self.subTest(chunk=chunk):
                note = PairedWorkspaceNote()
                note.write_chunk = chunk
                self.assertEqual(self.sync(note, lambda: payload), "online")
                self.assertEqual(note.saved, payload)
                self.assertEqual(note.calls[-1][0], "CLOSE")

    def test_unavailable_response_reports_offline(self):
        note = PairedWorkspaceNote(receipt_status="offline")
        self.assertEqual(self.sync(note, lambda: b'{"status":"unavailable"}'), "offline")
        self.assertIsNone(note.saved)

    def test_legacy_and_idle_notes_do_not_trigger_provider_or_write(self):
        def unexpected():
            self.fail("No Workspace read should run")

        for note in (FakePala(), PairedWorkspaceNote(request=0)):
            self.assertIsNone(self.sync(note, unexpected))
            self.assertEqual(note.calls[-1][0], "CLOSE")

    def test_receipt_must_authenticate_the_saved_payload(self):
        note = PairedWorkspaceNote(corrupt=True)
        with self.assertRaisesRegex(usb_sync.UsbSyncError, "verify the saved Workspace"):
            self.sync(note, lambda: b'{"status":"online"}')
        self.assertEqual(note.calls[-1][0], "CLOSE")


class WorkspaceWatcherTests(unittest.TestCase):
    def test_manual_watcher_handles_usb_and_ble_aliases_and_reports_workspace_failure(self):
        selected = "70:04:1D:D7:B1:28"
        for transport, serial, status in (("usb", selected, "online"),
                                          ("ble", "70041dd7b128", "online"),
                                          ("ble", "70041dd7b128", "offline")):
            with self.subTest(transport=transport, status=status):
                note = PairedWorkspaceNote(receipt_status=status)
                stop = Event()
                now = datetime.now(ZoneInfo("Europe/Bratislava"))
                row = ViewItem("list", "Fixture list", "new", "New test row", now.date(), False)
                snapshot = (TaskViewSnapshot("online", now, (row,), (row,), saved_list_title="Fixture list")
                            if status == "online" else TaskViewSnapshot("unavailable"))
                feed = WorkspaceCalendarFeed(selected, "list", SimpleNamespace(
                    account_id=lambda: "account", refresh=lambda views, selection: snapshot), "Europe/Bratislava")
                dashboard = "h2,1,0,-"

                def watch_usb(*args, refresh_attachment, **options):
                    if transport == "usb":
                        refresh_attachment("fixture-port", TOKEN)

                def watch_ble(_tokens, _stop, drain, _error, **options):
                    if transport == "ble":
                        drain(note, serial, TOKEN, False)

                with TemporaryDirectory() as folder, ExitStack() as stack:
                    state = Path(folder)
                    cfg = {"device_tokens": {serial: TOKEN}, "workspace_calendar": {"note_id": selected}}
                    (state / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
                    for dependency in (
                        patch("pair.STATE", state),
                        patch("bridge.managed_stop_event", return_value=stop),
                        patch("bridge.local_dictation_settings", return_value={}),
                        patch("note_web.serve_settings"),
                        patch("note_transport.SettingsTransport.serve_bluetooth", return_value=False),
                        patch("workspace_sync.configured_calendar_feed", return_value=feed),
                        patch("weather.ForecastCache.get", return_value=None),
                        patch("pala_google.manual_home_response", return_value=SimpleNamespace(
                            dashboard=dashboard, outcome="full", update=dashboard)),
                        patch("usb_sync._open_link", return_value=nullcontext(note)),
                        patch("usb_sync.drain_bluetooth_backlog", return_value=False),
                        patch("usb_sync.transfer_holidays"),
                        patch("usb_sync.transfer_note_name"),
                        patch("usb_sync.watch_paired", side_effect=watch_usb),
                        patch("bluetooth_sync.start_bluetooth_watcher", side_effect=watch_ble),
                        patch.object(sys, "platform", "win32"),
                        patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                        patch.dict(os.environ, PALA_NOTE_SETTINGS_OWNER="a" * 32),
                    ):
                        stack.enter_context(dependency)
                    usb_sync.main()
                commands = [command for command, args in note.calls]
                self.assertLess(commands.index("WORKSPACE-COMMIT"), commands.index("HOME-RESULT"))
                start = commands.index("HOME-REQUEST")
                finish = commands.index("HOME-RESULT")
                self.assertNotIn("CLOSE", commands[start:finish])
                self.assertLess(commands.index("WORKSPACE-COMMIT"), commands.index("DELIVERY"))
                self.assertEqual(note.results, ["17,full" if status == "online" else "17,workspace"])
                if status == "online":
                    saved = json.loads(note.saved)
                    self.assertEqual(saved["rows"][0]["title"], "New test row")
                    self.assertEqual(saved["saved"]["rows"][0]["title"], "New test row")


if __name__ == '__main__':
    unittest.main()
