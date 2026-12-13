import json
from contextlib import contextmanager
from types import SimpleNamespace
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import usb_sync
from zoneinfo import ZoneInfo

from recorder_delivery import DateChoiceRequired, _calendar_plan, _calendar_event, dispatch_work, prepare_delivery


class RecorderDateChoiceTests(unittest.TestCase):
    captured = "2032-04-02T23:14:00Z"
    text = "Pridaj do kalendára zajtra o 15.00 test agendy Kubo na 15 minút."
    event = {"kind": "event", "title": "Test agendy Kubo", "due": "2032-04-04T15:00",
             "end": "2032-04-04T15:15", "minutes": -1, "yearless": False,
             "originalTimeText": "zajtra o 15.00"}
    config = {"destination": "google", "calendar": "primary", "processing_mode": "kubo"}

    def test_overnight_returns_both_concrete_dates_before_any_write(self):
        with patch("bridge.codex", return_value=json.dumps(self.event)), patch("google_store.apply_google") as write:
            with self.assertRaises(DateChoiceRequired) as caught:
                _calendar_plan(self.text, self.captured, ZoneInfo("Europe/Bratislava"))
            choices = caught.exception.choices
            self.assertEqual([c["due"] for c in choices], ["2032-04-03T15:00", "2032-04-04T15:00"])
            for choice in choices:
                self.assertEqual(_calendar_event(choice["plan"])["due"], choice["due"])
            write.assert_not_called()

    def test_wifi_question_is_typed_and_cannot_apply_without_a_plan(self):
        with tempfile.TemporaryDirectory() as folder, patch("bridge.codex", return_value=json.dumps(self.event)):
            reply = dispatch_work(Path(folder), self.config, "/pala/recorder-plan", "fixture",
                                  {"note": 1073874004, "text": self.text, "captured": self.captured,
                                   "plan": "", "dateChoices": True, "reasonCodes": True})
            self.assertFalse(reply["confirmed"])
            self.assertEqual(reply["reason"], "date_choice_required")
            self.assertEqual(len(reply["dateChoices"]), 2)
            self.assertNotIn("digest", reply)

    def test_nonexistent_dst_date_is_not_offered(self):
        event = {**self.event, "due": "2032-03-29T02:30", "end": "2032-03-29T02:45",
                 "originalTimeText": "zajtra o 02.30"}
        with patch("bridge.codex", return_value=json.dumps(event)):
            with self.assertRaises(DateChoiceRequired) as caught:
                _calendar_plan(self.text, "2032-03-28T00:15Z", ZoneInfo("Europe/Bratislava"))
        self.assertEqual(len(caught.exception.choices), 1)
        self.assertEqual(caught.exception.choices[0]["due"], "2032-03-29T02:30")

    def test_selected_plan_survives_retry_without_another_model_call(self):
        with patch("bridge.codex", return_value=json.dumps(self.event)):
            with self.assertRaises(DateChoiceRequired) as caught:
                _calendar_plan(self.text, self.captured, ZoneInfo("Europe/Bratislava"))
        credentials = Mock(account="fixture", refresh_token="fixture")
        with tempfile.TemporaryDirectory() as folder, patch("bridge.codex") as model, \
                patch("google_store.google_credentials", return_value=credentials), \
                patch("google_store.verified_calendar", return_value=("fixture@example.test", "fixture@example.test")):
            for choice in caught.exception.choices:
                with prepare_delivery(Path(folder), self.config, "fixture", 1073874004,
                                      self.captured, self.text, plan=choice["plan"]) as first:
                    digest = first.digest
                    self.assertEqual(first.action["due"], choice["due"])
                with prepare_delivery(Path(folder), self.config, "fixture", 1073874004,
                                      self.captured, self.text, plan=choice["plan"]) as retry:
                    self.assertEqual(retry.digest, digest)
            model.assert_not_called()


class PairedDateChoiceTests(unittest.TestCase):
    choices = [{"plan": "V2.first", "due": "2032-04-03T15:00", "end": "2032-04-03T15:15"},
               {"plan": "V2.second", "due": "2032-04-04T15:00", "end": "2032-04-04T15:15"}]

    def test_usb_and_ble_use_bounded_frames_and_wait_for_the_user(self):
        for transport in ("USB", "BLE"):
            link = Mock(transport=transport)
            with patch("usb_sync._exchange", side_effect=[["OK"], ["DATE-SELECTED", "V2.second"]]) as exchange:
                self.assertEqual(usb_sync.transfer_recorder_date_choice(link, 1073874004, self.choices), "V2.second")
                self.assertEqual(exchange.call_args_list[1].kwargs["reply_timeout"], 40)
                self.assertTrue(exchange.call_args_list[0].args[1].startswith("WORK-DATE-OPTION "))
                self.assertTrue(exchange.call_args_list[1].args[1].startswith("WORK-DATE "))

    def test_single_valid_date_requires_an_explicit_confirmation(self):
        with patch("usb_sync._exchange", side_effect=[["OK"], ["DATE-PENDING"]]) as exchange:
            self.assertIsNone(usb_sync.transfer_recorder_date_choice(Mock(), 42, self.choices[1:]))
            self.assertIn("V2.second", exchange.call_args_list[0].args[1])
            self.assertIn("V2.second", exchange.call_args_list[1].args[1])

    def test_one_item_sync_finishes_the_chosen_recording_in_the_same_call(self):
        selected = {"plan": ""}
        digest = "a" * 64
        def exchange(link, wire, **kwargs):
            if wire.startswith("WORK-NEXT "):
                return ["WORK", "42", "TEXT"]
            if wire == "WORK-PLAN 42":
                return ["PLAN", selected["plan"] or "-"]
            if wire.startswith("WORK-CLAIM "):
                return ["CLAIMED"]
            if wire.startswith("WORK-DONE "):
                return ["DELIVERED", "42"]
            raise AssertionError(wire)
        @contextmanager
        def prepare(*args, **kwargs):
            if not kwargs.get("plan"):
                raise DateChoiceRequired(self.choices)
            yield SimpleNamespace(plan=selected["plan"], digest=digest)
        def choose(*args):
            selected["plan"] = "V2.second"
            return selected["plan"]
        link = SimpleNamespace(recorder_work_plans=True, recorder_owner=False)
        stop = Mock()
        stop.is_set.return_value = False
        with patch("usb_sync._exchange", side_effect=exchange), \
                patch("usb_sync._export_transcript", return_value=(b"test", None)), \
                patch("recorder_delivery.prepare_delivery", side_effect=prepare), \
                patch("usb_sync.transfer_recorder_date_choice", side_effect=choose), \
                patch("recorder_delivery.settle_recorder_delivery", return_value=True) as settle:
            saved, pending = usb_sync._drain_recorder_work(
                link, "token", SimpleNamespace(config={}, state=Path(".")),
                "fixture", stop, Mock(), only_note=42, one=True)
        self.assertTrue(saved)
        self.assertFalse(pending)
        settle.assert_called_once()

    def test_timeout_keeps_the_original_recording_pending(self):
        with patch("usb_sync._exchange", side_effect=[["OK"], ["DATE-PENDING"]]):
            self.assertIsNone(usb_sync.transfer_recorder_date_choice(Mock(), 1073874004, self.choices))

    def test_serial_date_choice_updates_retry_only_after_the_prompt(self):
        firmware = Path(__file__).resolve().parents[1] / "pala_note/src/app/usb_sync.cpp"
        section = firmware.read_text(encoding="utf8").split('if (command == "WORK-DATE-OPTION" ||', 1)[1]
        section = section.split('if (command == "WORK-PLAN")', 1)[0]
        chosen = section.index('selectRecorderCalendarDate(')
        accepted = section.index('reply("DATE-SELECTED "')
        self.assertIn('writeNoteQueueState(id, "organizing", nullptr, false, true)', section[chosen:accepted])
        self.assertIn('writeNoteQueueState(id, "retry", "date_choice_required", true)', section[accepted:])

    def test_unknown_selected_plan_is_rejected(self):
        with patch("usb_sync._exchange", side_effect=[["OK"], ["DATE-SELECTED", "V2.foreign"]]):
            with self.assertRaises(usb_sync.UsbSyncError):
                usb_sync.transfer_recorder_date_choice(Mock(), 1073874004, self.choices)


if __name__ == "__main__":
    unittest.main()
