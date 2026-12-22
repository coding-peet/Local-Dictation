import hashlib
import hmac
import json
import sys
import contextlib
import os
import tempfile
import threading
from unittest.mock import patch
from pathlib import Path
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from test_usb_sync import FakePala, PREFIX, TOKEN
from usb_sync import UsbSyncError, transfer_forecast, watch_paired


TODAY = "2026-11-20"
FORECAST = {
    "fetched_at": 1795176000,
    "days": [
        {"date": TODAY, "minimum": 6, "maximum": 13, "code": 3},
        {"date": "2026-11-21", "minimum": 4, "maximum": 12, "code": 2},
    ],
}


class ForecastPala(FakePala):
    def __init__(self, *, corrupt=False, wrong_display=False, retained=None):
        super().__init__()
        self.forecast = bytearray()
        self.stored = b""
        self.retained = retained
        self.corrupt = corrupt
        self.wrong_display = wrong_display

    def write(self, frame):
        self.assert_frame(frame)
        command, *args = frame[len(PREFIX):].decode("ascii").split()
        if command not in {"WEATHER", "PUT", "WEATHER-COMMIT", "WEATHER-READ", "READWEATHER"}:
            return super().write(frame)
        self.calls.append((command, args))
        if command == "WEATHER":
            self.length, self.digest = int(args[0]), args[1]
            self.reply("OK")
        elif command == "PUT":
            assert int(args[0]) == len(self.forecast)
            self.forecast.extend(bytes.fromhex(args[1]))
            self.reply("OK")
        elif command == "WEATHER-COMMIT":
            assert len(self.forecast) == self.length
            assert hashlib.sha256(self.forecast).hexdigest() == self.digest
            self.stored = bytes(self.forecast) if self.retained is None else json.dumps(self.retained).encode()
            self.reply("OK")
        elif command == "WEATHER-READ":
            if not json.loads(self.stored)["days"]:
                self.reply(f"FORECAST {len(self.stored)} -")
                return len(frame)
            maximum = 14 if self.wrong_display else 13
            self.reply(f"FORECAST {len(self.stored)} {TODAY} 6 {maximum} 3")
        else:
            offset, length = map(int, args)
            payload = self.stored
            if self.corrupt:
                payload = b"X" + payload[1:]
            self.reply(f"DATA {offset} {payload[offset:offset + length].hex()}")
        return len(frame)


class ReceiptPala(FakePala):
    def __init__(self, bad_ack=False):
        super().__init__()
        self.bad_ack = bad_ack

    def write(self, frame):
        self.assert_frame(frame)
        command, *args = frame[len(PREFIX):].decode("ascii").split()
        if command != "DELIVERY":
            return super().write(frame)
        self.calls.append((command, args))
        payload, signature = args
        assert hmac.compare_digest(signature, self.proof(f"delivery {payload}"))
        proof = self.proof(f"delivery-saved {payload}")
        self.reply(f"DELIVERY-SAVED {payload} {proof if not self.bad_ack else 'wrong'}")
        return len(frame)


class ManualHomePala(ReceiptPala):
    def __init__(self, *, legacy=False, bad_result=False, bad_ack=False, maximum=4,
                 supports_manual=False, manual_error=None):
        super().__init__(bad_ack=bad_ack)
        self.legacy = legacy
        self.supports_manual = supports_manual
        self.manual_error = manual_error
        self.bad_result = bad_result
        self.maximum = maximum
        self.results = []

    def write(self, frame):
        self.assert_frame(frame)
        command, *args = frame[len(PREFIX):].decode("ascii").split()
        if command == "HOME-REQUEST":
            self.reply("HOME 17")
        elif command == "HOME-RESULT":
            value, signature = args
            assert signature == self.proof(f"home-result {value}")
            if self.legacy:
                self.reply("ERROR COMMAND")
            elif value.endswith(",failed") and not self.supports_manual:
                self.reply("ERROR DELIVERY")
            else:
                self.results.append(value)
                proof = self.proof(f"home-result-saved {value}")
                self.reply(f"HOME-RESULT-SAVED {value} {proof if not self.bad_result else 'wrong'}")
        elif command == "HOME-SAVED":
            self.results.append(("legacy", args))
            self.reply("OK")
        elif command == "DELIVERY" and args[0].startswith("m,") and not self.supports_manual:
            self.reply("ERROR DELIVERY")
        elif command == "DELIVERY" and args[0].startswith("m,") and self.manual_error:
            assert args[1] == self.proof(f"delivery {args[0]}")
            self.reply(f"ERROR {self.manual_error}")
        elif command == "DELIVERY" and args[0].startswith("h") and int(args[0][1]) > self.maximum:
            self.reply("ERROR DELIVERY")
        else:
            return super().write(frame)
        self.calls.append((command, args))
        return len(frame)


class ManualHomeTests(unittest.TestCase):
    def test_watcher_delivers_the_manual_reply_over_usb_and_bluetooth(self):
        from usb_sync import main, UsbFailure

        sample = "h4,17,2,19:32,1795000900,-1,0,29,1795000200"
        usage_only = sample.replace("h4,17,", "h4,-1,")
        no_provider_fields = "h2,-1,2,19:32"
        cases = (
            ("usb", sample, "full", sample, True, 4, False, None, "full", [f"m,17,{sample}"]),
            ("ble", sample, "error", no_provider_fields, True, 4, False, None, "full",
             [f"m,17,{no_provider_fields}"]),
            ("usb", sample, "partial", usage_only, True, 4, True, None, "failed", [f"m,17,{usage_only}"]),
            ("ble", sample, "full", sample, True, 4, False, "SAVE", "failed", [f"m,17,{sample}"]),
            ("usb", sample, "error", no_provider_fields, False, 4, False, None, "error",
             [f"m,17,{no_provider_fields}", sample]),
            ("ble", sample, "full", sample, False, 2, False, None, "partial",
             [f"m,17,{sample}", sample, "h3,17,2,19:32,29,1795000200", "h2,17,2,19:32"]),
            ("usb", usage_only, "full", usage_only, False, 2, False, None, "error",
             [f"m,17,{usage_only}", usage_only, "h3,-1,2,19:32,29,1795000200", no_provider_fields]),
        )
        for transport, dashboard, freshness, update, manual, maximum, bad_ack, failure, expected, frames in cases:
            with self.subTest(transport=transport, freshness=freshness, manual=manual, maximum=maximum,
                              bad_ack=bad_ack, failure=failure):
                recording_calls = []

                def drain_recordings(*_args):
                    recording_calls.append(True)
                    if freshness == "error":
                        raise RuntimeError("local ASR unavailable")

                device = ManualHomePala(supports_manual=manual, maximum=maximum,
                                        bad_ack=bad_ack, manual_error=failure)
                stop = threading.Event()

                def run_ble(_tokens, _stop, drain, _error, **_options):
                    if transport == "ble":
                        drain(device, "fixture-note", TOKEN, False)

                def run_usb(*_args, refresh_attachment, **_options):
                    if transport == "usb":
                        refresh_attachment("fixture-port", TOKEN)

                # A locally managed Note rejects remote renames. That must not abort
                # weather refresh or change the manual result already acknowledged.
                local_name = transport == "ble" and freshness == "error"
                refused = UsbSyncError("Note manages its own name",
                                       diagnostic=UsbFailure("firmware", Command="NAME", FirmwareCode="COMMAND"))
                # A subsequently failing display-name operation cannot change the manual result.
                with tempfile.TemporaryDirectory() as folder, contextlib.ExitStack() as stack:
                    fresh = stack.enter_context(patch(
                        "pala_google.manual_home_response", create=True,
                        return_value=SimpleNamespace(dashboard=dashboard, outcome=freshness, update=update)))
                    for dependency in (
                        patch("pair.STATE", Path(folder)),
                        patch("bridge.managed_stop_event", return_value=stop),
                        patch("bridge.local_dictation_settings", return_value={}),
                        patch("note_web.serve_settings"),
                        patch("note_transport.SettingsTransport.serve_bluetooth", return_value=False),
                        patch("usb_sync._open_link", return_value=contextlib.nullcontext(device)),
                        patch("usb_sync.drain_bluetooth_backlog", side_effect=drain_recordings),
                        patch("pala_google.manual_home_dashboard", return_value=(dashboard, freshness)),
                        patch("pala_google.home_dashboard_payload", side_effect=AssertionError("second lookup")),
                        patch("pala_google.home_delivery_payload", return_value="2026-12-02,2,0"),
                        patch("usb_sync.transfer_holidays"),
                        patch("usb_sync.transfer_note_name",
                              side_effect=refused if local_name else OSError("unavailable name")),
                        patch("usb_sync.watch_paired", side_effect=run_usb),
                        patch("bluetooth_sync.start_bluetooth_watcher", side_effect=run_ble),
                        patch.object(sys, "platform", "win32"),
                        patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                        patch.dict(os.environ, PALA_NOTE_SETTINGS_OWNER="a" * 32),
                    ):
                        stack.enter_context(dependency)
                    forecast = stack.enter_context(patch("weather.ForecastCache.get", return_value=None))
                    config = {"device_tokens": {"fixture-note": TOKEN}}
                    Path(folder, "config.json").write_text(json.dumps(config), encoding="utf-8")
                    try:
                        main()
                    except SystemExit as error:
                        self.assertIn(str(error), ("unavailable name", "Kubo Note did not verify the delivery counters.",
                                                   "Kubo Note reported SAVE."))
                self.assertEqual([args[0] for command, args in device.calls if command == "DELIVERY"], frames)
                if local_name:
                    forecast.assert_called_once_with()
                self.assertEqual(recording_calls, [True] if transport == "ble" else [])
                self.assertEqual(device.results, [f"17,{expected}"])
                self.assertEqual(fresh.call_count, 1)
                self.assertEqual(fresh.call_args.args[2], "fixture-note")

    def test_explicit_failure_downgrades_only_for_older_firmware(self):
        from usb_sync import manual_home_request

        for supports_manual, expected in ((True, "17,failed"), (False, "17,error")):
            with self.subTest(supports_manual=supports_manual):
                device = ManualHomePala(supports_manual=supports_manual)
                manual_home_request(device, TOKEN, completed=17, outcome="failed")
                self.assertEqual(device.results, [expected])

    def test_result_refuses_a_bad_receipt_and_legacy_success_for_incomplete_data(self):
        from usb_sync import manual_home_request
        device = ManualHomePala(bad_result=True)
        with self.assertRaisesRegex(UsbSyncError, "verify"):
            manual_home_request(device, TOKEN, completed=17, outcome="full")
        self.assertNotIn(("legacy", ["17"]), device.results)
        for outcome, expected in (("full", [("legacy", ["17"])]), ("partial", []), ("error", [])):
            with self.subTest(outcome=outcome):
                device = ManualHomePala(legacy=True)
                manual_home_request(device, TOKEN, completed=17, outcome=outcome)
                self.assertEqual(device.results, expected)


class UsbWeatherTests(unittest.TestCase):
    def test_home_usage_falls_back_to_previous_dashboard_on_older_note(self):
        from usb_sync import transfer_delivery_counts

        class OlderNote(ReceiptPala):
            def write(self, frame):
                if frame.startswith((PREFIX + b"DELIVERY h4,", PREFIX + b"DELIVERY h3,")):
                    self.calls.append(("DELIVERY", frame[len(PREFIX):].decode().split()[1:]))
                    self.reply("ERROR DELIVERY")
                    return len(frame)
                return super().write(frame)

        dashboard = "h4,17,2,19:32,1795000900,-1,0,29,1795000200"
        for device, expected in (
            (ReceiptPala(), [dashboard]),
            (OlderNote(), [dashboard, "h3,17,2,19:32,29,1795000200", "h2,17,2,19:32"]),
        ):
            saved = transfer_delivery_counts(device, (TOKEN,), "2026-11-20,2,1", dashboard=dashboard)
            self.assertEqual(saved, expected[-1])
            self.assertEqual([args[0] for command, args in device.calls if command == "DELIVERY"], expected)

    def test_counts_only_uses_the_paired_session_and_checks_the_acknowledgment(self):
        from usb_sync import transfer_delivery_counts

        payload = "2026-11-20,2,1"
        device = ReceiptPala()
        transfer_delivery_counts(device, (TOKEN,), payload)
        self.assertEqual([command for command, _ in device.calls], ["HELLO", "AUTH", "DELIVERY", "CLOSE"])
        with self.assertRaisesRegex(UsbSyncError, "verify the delivery counters"):
            transfer_delivery_counts(ReceiptPala(bad_ack=True), (TOKEN,), payload)

    def test_refreshes_on_each_attachment_even_when_transcription_is_unavailable(self):
        port = SimpleNamespace(vid=0x303A, pid=0x1001, serial_number="paired", device="COM24")
        attached = [[port], [port], [], [port], [port]]
        seen = []

        class Stop:
            cycle = 0

            def is_set(self):
                return self.cycle == len(attached)

            def wait(self, _seconds):
                self.cycle += 1

        stop = Stop()
        watch_paired(lambda: attached[stop.cycle], {"paired": TOKEN}, lambda: False,
                     self.fail, stop, self.fail,
                     prepare_attachment=lambda name, token: seen.append((stop.cycle, name, token)))
        self.assertEqual(seen, [(0, "COM24", TOKEN), (3, "COM24", TOKEN)])

    def test_weather_is_verified_in_one_session_without_selecting_recordings(self):
        device = ForecastPala()
        result = transfer_forecast(device, (TOKEN,), FORECAST)
        self.assertEqual(result, FORECAST["days"][0])
        self.assertEqual(json.loads(device.stored), FORECAST)
        self.assertEqual([c for c, _ in device.calls].count("AUTH"), 1)
        self.assertIn(("WEATHER-READ", []), device.calls)
        self.assertEqual(device.calls[-1][0], "CLOSE")
        self.assertTrue(all(c not in ("NEXT", "SELECT", "READ", "TEXT", "COMMIT")
                            for c, _ in device.calls))

    def test_clearing_weather_verifies_empty_saved_payload(self):
        disabled = {"fetched_at": 1795176001, "days": [], "location": ""}
        device = ForecastPala()
        self.assertIsNone(transfer_forecast(device, (TOKEN,), disabled))
        self.assertEqual(json.loads(device.stored), disabled)

    def test_clearing_weather_accepts_an_already_saved_disabled_state(self):
        disabled = {"fetched_at": 1795176001, "days": [], "location": ""}
        earlier = {**disabled, "fetched_at": 1795176000}
        device = ForecastPala(retained=earlier)
        self.assertIsNone(transfer_forecast(device, (TOKEN,), disabled))
        self.assertEqual(json.loads(device.stored), earlier)

    def test_unavailable_weather_accepts_only_same_location_offline_fallback(self):
        unavailable = {"fetched_at": 1795176001, "days": [], "location": "6ffc5c9ac843179d"}
        cached = {**FORECAST, "location": unavailable["location"]}
        self.assertIsNone(transfer_forecast(ForecastPala(retained=cached), (TOKEN,), unavailable))
        different = {**cached, "location": "4eb14249fcb425da"}
        with self.assertRaisesRegex(UsbSyncError, "verify the updated weather location"):
            transfer_forecast(ForecastPala(retained=different), (TOKEN,), unavailable)

    def test_rejects_changed_sd_bytes(self):
        with self.assertRaisesRegex(UsbSyncError, "stored forecast differs"):
            transfer_forecast(ForecastPala(corrupt=True), (TOKEN,), FORECAST)

    def test_rejects_mismatched_current_display_values(self):
        with self.assertRaisesRegex(UsbSyncError, "current weather differs"):
            transfer_forecast(ForecastPala(wrong_display=True), (TOKEN,), FORECAST)
