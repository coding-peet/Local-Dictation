import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from recorder_delivery import Delivery
from recorder_recovery import adopt_task, require_pending


class RecoveryTests(unittest.TestCase):
    def test_adoption_cannot_replace_the_id_of_an_inflight_insert(self):
        started, release = Event(), Event()
        with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(max_workers=2) as pool:
            api = Mock()
            tasks = api.tasks.return_value
            def insert():
                started.set()
                if not release.wait(5):
                    raise RuntimeError("test timed out")
                return {"id": "inserted"}
            def read(**kwargs):
                request = Mock()
                request.execute.return_value = {"id": kwargs["task"], "title": "Caption", "notes": "body"}
                return request
            tasks.insert.return_value.execute.side_effect = insert
            tasks.get.side_effect = read
            key = "work1-" + "a" * 64 + "-0"
            plan = Delivery("a" * 64, "general", "list", [(key, "body")], api, Path(temp), "V2", "Caption")
            writer = pool.submit(plan.settle, "write")
            try:
                self.assertTrue(started.wait(5))
                adoption = pool.submit(adopt_task, plan, "other")
            finally:
                release.set()
            self.assertTrue(writer.result(5))
            with self.assertRaises(ValueError):
                adoption.result(5)
            self.assertTrue(plan.settle("reconcile"))
            tasks.insert.assert_called_once()

    def test_compact_reconciliation_needs_known_id_with_complete_remote_body(self):
        from recorder_recovery import reconcile_compact_claim
        from recording_parts import _archive_name, _compact_transcript
        from google_tasks import settle_clean_task

        with tempfile.TemporaryDirectory() as temp:
            state, device, note = Path(temp), "paired", 52
            api = Mock()
            full = "First words " * 640 + "Final action."
            preview = _compact_transcript(full, note, _archive_name(device, note))
            key = "work1-" + "a" * 64 + "-0"
            prior = Delivery("a" * 64, "general", "bound", [(key, preview)], api, state, "V2.title", "Caption", account="account")
            current = Delivery("b" * 64, "general", "bound", [("current", full)], api, state, "V2.title", "Caption", account="account")
            saved = {"id": "known-id", "title": "Caption", "notes": preview}
            api.tasks.return_value.get.return_value.execute.return_value = saved
            api.tasks.return_value.insert.return_value.execute.return_value = saved
            self.assertEqual(settle_clean_task(state, api, "bound", key, "write", title="Caption", notes=preview),
                             "known-id")
            api.reset_mock()
            with self.assertRaisesRegex(ValueError, "complete"):
                reconcile_compact_claim(prior, current, prior.digest, device, note, preview, full)
            self.assertFalse((state / "google-delivery.sqlite").exists())
            saved["notes"] = full
            with self.assertRaisesRegex(ValueError, "claim"):
                reconcile_compact_claim(prior, current, "c" * 64, device, note, preview, full)
            from dataclasses import replace
            with self.assertRaisesRegex(ValueError, "account"):
                reconcile_compact_claim(prior, replace(current, account="other"), prior.digest, device, note, preview, full)
            with self.assertRaisesRegex(ValueError, "preview"):
                reconcile_compact_claim(prior, current, prior.digest, device, note, preview, "different")
            reconcile_compact_claim(prior, current, prior.digest, device, note, preview, full)
            self.assertTrue((state / "google-delivery.sqlite").exists())
            api.tasks.return_value.get.assert_called_with(tasklist="bound", task="known-id")
            api.tasks.return_value.insert.assert_not_called()
            api.tasks.return_value.patch.assert_not_called()

    def test_compact_reconciliation_refuses_changed_purchase_set(self):
        from recorder_recovery import reconcile_compact_claim
        from recording_parts import _archive_name, _compact_transcript

        with tempfile.TemporaryDirectory() as temp:
            full = "Milk " * 1450 + "Bread"
            preview = _compact_transcript(full, 52, _archive_name("paired", 52))
            args = dict(kind="shopping", list_id="list", api=Mock(), state=Path(temp), plan="V2", purchase=True,
                        account="account")
            prior = Delivery(digest="a" * 64, actions=[("p", "Milk")], **args)
            current = Delivery(digest="b" * 64, actions=[("q", "Milk"), ("r", "Bread")], **args)
            with self.assertRaisesRegex(ValueError, "actions"):
                reconcile_compact_claim(prior, current, prior.digest, "paired", 52, preview, full)
            args["api"].tasks.assert_not_called()

    def test_acknowledge_cli_checks_full_task_and_replays_historical_digest(self):
        from contextlib import ExitStack
        import io
        import recorder_recovery
        from google_tasks import settle_clean_task
        from recorder_delivery import _prepare_saved_delivery, _title_plan
        from recording_parts import _archive_name, _compact_transcript

        device, note, captured = "paired", 52, "2026-01-03T11:00:00Z"
        full = "Introduction " * 590 + "Final action."
        preview = _compact_transcript(full, note, _archive_name(device, note))
        selected = _title_plan("Caption")
        config = {"processing_mode": "kubo", "google_routes": {"general": {"id": "list", "title": "General"}}}
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            state = Path(temp)
            api = Mock()
            api.tasklists.return_value.get.return_value.execute.return_value = {"id": "account"}
            stack.enter_context(patch("recorder_delivery._api")).return_value.__enter__.return_value = api
            stack.enter_context(patch("recorder_delivery._verify_task_list"))
            with _prepare_saved_delivery(state, config, device, note, captured, preview, plan=selected) as before:
                claim = before.digest
                key, old_body = before.actions[0]
                saved = {"id": "original", "title": "Caption", "notes": old_body}
                api.tasks.return_value.get.return_value.execute.return_value = saved
                api.tasks.return_value.insert.return_value.execute.return_value = saved
                self.assertEqual(settle_clean_task(state, api, "list", key, "write", title="Caption", notes=old_body),
                                 "original")
            api.reset_mock()
            stack.enter_context(patch("serial.tools.list_ports.comports", return_value=[]))
            stack.enter_context(patch("pair.STATE", state))
            stack.enter_context(patch.object(recorder_recovery, "paired_port", return_value=(device, "fixture")))
            stack.enter_context(patch.object(recorder_recovery, "EnrollmentStore"))
            stack.enter_context(patch.object(recorder_recovery, "read_object", return_value=config))
            stack.enter_context(patch.object(recorder_recovery, "_open_link"))
            for entry in ("_paired_session", "_recorder_protocol", "_expect_ok"):
                stack.enter_context(patch.object(recorder_recovery, entry, return_value=True))
            stack.enter_context(patch.object(recorder_recovery, "_export_transcript",
                                            return_value=(preview.encode(), captured)))
            stack.enter_context(patch("usb_sync._export_transcript", return_value=(full.encode(), captured)))
            stack.enter_context(patch("sys.argv", ["recover", "--port", "SIM", "--device", device, "--note",
                                                  str(note), "--acknowledge", "--digest", claim]))
            stack.enter_context(patch("sys.stdout", new_callable=io.StringIO))
            done = []

            def exchange(_, cmd):
                if cmd.startswith("WORK-STATUS"):
                    return ["STATUS", "DELIVERED" if done else "PENDING", claim]
                if cmd.startswith("WORK-PLAN"):
                    return ["PLAN", selected]
                if cmd == f"WORK-DONE {note} {claim}":
                    done.append(cmd)
                    return ["DELIVERED", str(note)]
                raise AssertionError(cmd)

            stack.enter_context(patch.object(recorder_recovery, "_exchange", side_effect=exchange))
            with self.assertRaisesRegex(ValueError, "complete"):
                recorder_recovery.main()
            self.assertEqual(done, [])
            saved["notes"] = full
            recorder_recovery.main()
            recorder_recovery.main()
            self.assertEqual(done, [f"WORK-DONE {note} {claim}"])
            api.tasks.return_value.insert.assert_not_called()
            api.tasks.return_value.patch.assert_not_called()

    def test_device_status_must_match_expected_digest(self):
        with patch("recorder_recovery._exchange", return_value=["STATUS", "PENDING", "b" * 64]):
            with self.assertRaises(ValueError):
                require_pending(object(), 23, "a" * 64)

    def test_adopt_checks_entire_remote_body_and_never_mutates_google(self):
        with tempfile.TemporaryDirectory() as temp:
            api = Mock()
            get = api.tasks.return_value.get
            saved = get.return_value.execute
            key = "work1-" + "a" * 64 + "-0"
            plan = Delivery("a" * 64, "general", "list", [(key, "full body")], api, Path(temp), "V2", "Caption")
            saved.return_value = {"id": "id", "title": "Caption", "notes": "wrong"}
            with self.assertRaises(ValueError):
                adopt_task(plan, "id")
            saved.return_value["notes"] = "full body"
            self.assertEqual(adopt_task(plan, "id"), "id")
            self.assertTrue(plan.settle("reconcile"))
            saved.return_value["id"] = "different"
            with self.assertRaises(ValueError):
                adopt_task(plan, "different")
            api.tasks.return_value.insert.assert_not_called()
            api.tasks.return_value.patch.assert_not_called()
