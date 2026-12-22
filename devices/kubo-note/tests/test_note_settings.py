import asyncio
import io
import http.client
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from urllib.parse import urlsplit
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from bridge import authorize_bridge_device
from note_bluetooth_pair import windows_numeric_pair
from note_settings import (EnrollmentStore, PairJob, PairingBroker, SettingsRoute,
                           complete_pairing, encode_request, note_request, note_response)
from note_transport import BluetoothRequest, SettingsTransport
from note_web import API, SettingsMessage, SettingsError, SettingsHTTPServer, settings_page
from test_usb_sync import FakePala, TOKEN
from usb_sync import main, paired_config


class RecorderDeviceNameTests(unittest.TestCase):
    def test_backup_name_round_trips_through_settings(self):
        device = {"name": "kubo-backup", "language": "sk"}
        self.assertEqual(note_request({"op": "settings.save", **device}), {"op": "settings.save", **device})
        self.assertEqual(note_response({"ok": True, "device": device}, "USB")["device"], device)
        with self.assertRaises(SettingsError):
            note_request({"op": "settings.save", **device, "name": "a" * 13})


class RecorderTransportHealthTests(unittest.TestCase):
    def test_recorder_status_and_pairing_window_are_available_on_both_links(self):
        health = {"firmware": "v2.0-stage3", "pendingAudio": 0, "pendingDelivery": 3,
                  "sdUsedMiB": 32, "sdTotalMiB": 1024}
        for link in ("USB", "BLE"):
            device = {"name": "Kubo", "language": "sk", "rf": 1, **health}
            result = note_response({"ok": True, "device": device, "enableBlePairing": True}, link)
            for key, value in health.items():
                self.assertEqual(result["device"][key], value)
            self.assertTrue(result["capabilities"]["enableBlePairing"])
            self.assertNotIn("devicePortal", result["capabilities"])
        self.assertEqual(note_request({"op": "pair.enableBle"}), {"op": "pair.enableBle"})

    def test_invalid_or_absent_recorder_status_is_omitted(self):
        base = {"name": "Kubo", "language": "sk"}
        invalid = {"pendingAudio": False, "pendingDelivery": -1, "sdUsedMiB": 20,
                   "sdTotalMiB": 10, "firmware": "bad\nversion"}
        for fields in (invalid, {}):
            result = note_response({"ok": True, "device": {**base, **fields}}, "USB")
            self.assertEqual(result["device"], base)

    def test_ble_details_share_session_and_cannot_override_base_identity(self):
        replies = [{"ok": True, "device": {"name": "Kubo", "language": "sk"},
                    "pageCounts": {"wifi": 0, "peers": 0, "health": 1}},
                   {"ok": True, "health": {"firmware": "v2", "name": "wrong"}, "enableBlePairing": True}]
        with patch("usb_sync.config_exchange", side_effect=replies) as exchange:
            reply = paired_config(FakePala(), TOKEN, {"op": "get", "session": "a" * 32})
        base, page = [call.args[1] for call in exchange.call_args_list]
        self.assertIs(base["pagedHealth"], True)
        self.assertEqual(page, {"op": "get", "section": "health", "session": "a" * 32})
        self.assertEqual(reply["device"]["name"], "Kubo")
        self.assertEqual(reply["device"]["firmware"], "v2")
        self.assertTrue(reply["enableBlePairing"])

    def test_expired_password_session_hides_even_the_completed_first_page(self):
        locked = {"ok": False, "access": "locked", "language": "sk"}
        base = {"ok": True, "device": {"name": "Kubo", "language": "sk"},
                "pageCounts": {"wifi": 0, "peers": 0, "health": 1}}
        with patch("usb_sync.config_exchange", side_effect=[base, locked]):
            reply = paired_config(FakePala(), TOKEN, {"op": "get", "session": "a" * 32})
        self.assertEqual(reply, locked)


class DisplayPagesTests(unittest.TestCase):
    def test_reordering_and_disabling_are_preserved_in_request_and_readback(self):
        operation = {"op": "pages.save", "pages": "NetC"}
        self.assertEqual(note_request(operation), operation)

        device = {"name": "Willow", "language": "en", "displayPages": "NetC"}
        reply = note_response({"ok": True, "device": device}, "BLE")
        self.assertEqual(reply["device"], device)

    def test_fifth_page_is_preserved_for_new_firmware(self):
        operation = {"op": "pages.save", "pages": "MENtc"}
        self.assertEqual(note_request(operation), operation)
        device = {"name": "Willow", "language": "en", "displayPages": "MENtc"}
        self.assertEqual(note_response({"ok": True, "device": device}, "USB")["device"], device)

    def test_invalid_or_missing_page_preferences(self):
        for invalid in ("TECc", "TECX", "TCN", "TECN\0", ["T", "E", "C", "N"], None):
            with self.subTest(invalid=invalid), self.assertRaises(SettingsError):
                note_request({"op": "pages.save", "pages": invalid})
        for field in ({}, {"displayPages": "TttE"}):
            device = {"name": "Willow", "language": "en", **field}
            self.assertNotIn("displayPages", note_response({"ok": True, "device": device}, "USB")["device"])


class IdleSleepSettingsTests(unittest.TestCase):
    def test_activity_is_forwarded_to_the_same_note_with_the_session(self):
        session = "a" * 48
        transport = Mock(return_value=({"ok": True}, "BLE"))
        route = SettingsRoute(transport, None)
        result = route({"op": "settings.activity", "_target": "fixture-note", "session": session, "minutes": 99})
        self.assertEqual(result, {"ok": True, "transport": "BLE"})
        transport.assert_called_once_with({"op": "settings.activity", "_target": "fixture-note", "session": session})


    def test_custom_timeout_and_default_round_trip(self):
        for minutes in (0, 1, 99):
            operation = {"op": "sleep.save", "minutes": minutes}
            self.assertEqual(note_request(operation), operation)
            device = {"name": "Willow", "language": "en", "sleepMinutes": minutes}
            self.assertEqual(note_response({"ok": True, "device": device}, "BLE")["device"], device)

    def test_invalid_values_and_unsupported_firmware(self):
        for value in (-1, 100, True, 1.5, "3", None):
            with self.subTest(value=value), self.assertRaises(SettingsError):
                note_request({"op": "sleep.save", "minutes": value})
        old = {"name": "Willow", "language": "en"}
        self.assertNotIn("sleepMinutes", note_response({"ok": True, "device": old}, "USB")["device"])


class DeviceHealthSettingsTests(unittest.TestCase):
    def test_battery_and_heap_utilization_are_visible_with_existing_settings(self):
        base = {"name": "Willow", "language": "en"}
        health = {"batteryPercent": 0, "ramUsage": [43, 78], "psramUsage": [12, 91]}
        for transport in ("USB", "BLE"):
            with self.subTest(transport=transport):
                reply = {"ok": True, "device": {**base, **health}}
                self.assertEqual(note_response(reply, transport)["device"], {**base, **health})

    def test_old_and_invalid_readings_do_not_hide_existing_settings(self):
        base = {"name": "Willow", "language": "en"}
        for health in ({}, {"batteryPercent": True, "ramUsage": [62, 40], "psramUsage": [0, 101]},
                       {"batteryPercent": 101, "ramUsage": [True, 8], "psramUsage": [5]}):
            with self.subTest(health=health):
                reply = {"ok": True, "device": {**base, **health}}
                self.assertEqual(note_response(reply, "BLE")["device"], base)


class RecorderSettingsTests(unittest.TestCase):
    def test_recorder_capability_and_password_policy_round_trip(self):
        base = {"name": "Note", "language": "en"}
        for transport in ("USB", "BLE"):
            reply = {"ok": True, "device": {**base, "rf": 1, "pa": False}}
            device = note_response(reply, transport)["device"]
            self.assertIs(device["recorderFirst"], True)
            self.assertIs(device["webPasswordRequired"], False)
        old_recorder = {"ok": True, "device": {**base, "memoryTrash": False, "r": 1}}
        self.assertIs(note_response(old_recorder, "USB")["device"]["recorderFirst"], True)
        legacy = {"ok": True, "device": {**base, "memoryTrash": True, "r": 1}}
        self.assertNotIn("recorderFirst", note_response(legacy, "USB")["device"])

    def test_password_policy_accepts_only_explicit_booleans(self):
        for required in (True, False):
            request = {"op": "auth.policy", "required": required}
            self.assertEqual(note_request(request), request)
        for value in (0, 1, "false", None):
            with self.subTest(value=value), self.assertRaises(SettingsError):
                note_request({"op": "auth.policy", "required": value})

    def test_note_is_first_with_generic_settings_copy(self):
        page = settings_page().decode("utf-8")
        self.assertLess(page.index('<section id="note"'), page.index('<section id="wireless-radios"'))
        self.assertIn("Bridge connections", page)
        self.assertNotIn('id="bridge-processing-form"', page)
        self.assertNotIn("Enable Kubo processing", page)


class LoopbackSettingsTests(unittest.TestCase):
    def setUp(self):
        def route(data):
            self.calls.append(data)
            return {"ok": True}

        self.calls = []
        page = settings_page()
        self.assertIn(b"<!doctype html", page.lower())
        self.server = SettingsHTTPServer(route, page)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, headers=None, value=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        try:
            conn.request(method, path, json.dumps(value) if value is not None else None, headers or {})
            response = conn.getresponse()
            body = response.read()
            return response.status, body, dict(response.getheaders())
        finally:
            conn.close()

    def test_http_serializes_typed_cause_and_preserves_english_diagnostics(self):
        def reject(_):
            raise SettingsError(SettingsMessage.ErrTransferBusy)
        self.server.route = reject
        status, body, _ = self.request("GET", API, {"X-Pala-Settings": "1"})
        self.assertEqual(status, 200)
        reply = json.loads(body)
        self.assertEqual(reply["errorCode"], "ErrTransferBusy")
        self.assertEqual(reply["error"], "The current Note transfer is busy. Try again shortly.")
        _, body, _ = self.request("GET", API)
        self.assertEqual(json.loads(body)["errorCode"], "ErrOpenFromLocalDictation")

    def test_device_error_code_uses_local_diagnostic_and_preserves_auth_boundary(self):
        reply = note_response({"ok": False, "errorCode": "ErrRestoreFailed",
                               "error": "untrusted diagnostic"}, "USB", "trash.restore")
        self.assertIs(reply["error"], SettingsMessage.ErrRestoreFailed)
        reply = note_response({"ok": False, "errorCode": "unknown", "error": "untrusted"}, "BLE")
        self.assertIs(reply["error"], SettingsMessage.ErrSettingsRejected)
        reply = note_response({"ok": False, "access": "locked", "language": "sk",
                               "bridge": "private"}, "BLE")
        self.assertEqual(reply["language"], "sk")
        self.assertNotIn("bridge", reply)

    def test_passive_status_reflects_only_the_pages_device_without_opening_it(self):
        port = [("COM5", "note-a", "fixture")]
        self.server.route = Mock(return_value={"ok": True, "_selectedDevice": "note-a",
                                               "device": {}, "transport": "USB"})
        transport = SettingsTransport(lambda: port[0], Mock(side_effect=AssertionError),
                                      threading.Lock(), threading.Event(), True)
        transport.device = "note-a"
        self.server.presence = transport.presence
        headers = {"X-Pala-Settings": "1"}
        status, body, _ = self.request("GET", API, headers)
        self.assertEqual(status, 200)
        page = json.loads(body)
        self.assertTrue(page["capabilities"]["connectionStatus"])
        status_path = API + "/status"
        self.assertEqual(self.request("GET", status_path, headers)[0], 403)
        headers["X-Pala-CSRF"] = page["csrf"]
        self.assertEqual(self.request("GET", status_path, {**headers, "Origin": "https://example.invalid"})[0], 403)
        def probe():
            status, body, _ = self.request("GET", API + "/status", headers)
            self.assertEqual(status, 200)
            return json.loads(body)
        self.assertEqual(probe(), {"state": "usb-attached"})
        port[0] = ("COM6", "note-b", "fixture-b")
        self.assertEqual(probe(), {"state": "absent"})
        port[0] = None
        self.assertEqual(probe(), {"state": "absent"})
        with patch("note_web.time.monotonic", return_value=float("inf")):
            self.assertEqual(self.request("GET", API + "/status", headers)[0], 403)
        self.server.route.assert_called_once()
        transport.read_usb.assert_not_called()
        with patch("note_transport.time.monotonic", return_value=100):
            transport.observe_ble("note-a", True)
            self.assertEqual(transport.presence("note-a", "BLE"), "ble-recent")
            self.assertEqual(transport.presence("note-b", "BLE"), "unknown")
            transport.observe_ble("note-a", False)
            self.assertEqual(transport.presence("note-a", "BLE"), "not-seen")
            transport.observe_ble("note-a", True)
        with patch("note_transport.time.monotonic", return_value=131):
            self.assertEqual(transport.presence("note-a", "BLE"), "not-seen")
        self.assertTrue(transport.bluetooth.empty())

    def test_api_requires_loopback_host_exact_origin_and_nonce(self):
        self.assertEqual(self.request("GET", "/settings")[0], 200)
        self.assertEqual(self.request("GET", API)[0], 403)
        self.assertEqual(self.request("GET", API, {"Host": "example.invalid", "X-Pala-Settings": "1"})[0], 403)
        status, body, headers = self.request("GET", API, {"X-Pala-Settings": "1"})
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        nonce = json.loads(body)["csrf"]
        trusted = {"Content-Type": "application/json", "Origin": self.server.origin,
                   "X-Pala-Settings": "1", "X-Pala-CSRF": nonce}
        operation = {"op": "wifi.save", "ssid": "Example", "password": "synthetic secret"}
        for override in [{"Origin": "https://example.invalid"}, {"X-Pala-CSRF": "bad"}, {"Host": "example.invalid"}]:
            self.assertEqual(self.request("POST", API, {**trusted, **override}, operation)[0], 403)
        self.assertEqual(self.calls, [{"op": "get"}])
        self.assertEqual(self.request("POST", API, trusted, operation)[0], 200)
        self.assertEqual(self.calls, [{"op": "get"}, {**operation, "_target": None}])

    def test_two_browser_tabs_keep_separate_confirmed_device_bindings(self):
        targets = iter(["known-note-a", "known-note-b", "known-note-a"])

        def route(data):
            if data["op"] == "get":
                return {"ok": True, "_selectedDevice": next(targets)}
            self.calls.append(data)
            return {"ok": True}

        self.server.route = route
        headers = {"X-Pala-Settings": "1"}
        tab_a = json.loads(self.request("GET", API, headers)[1])
        tab_b = json.loads(self.request("GET", API, headers)[1])
        self.assertNotEqual(tab_a["csrf"], tab_b["csrf"])
        self.assertNotIn("_selectedDevice", tab_a)
        refreshed_a = json.loads(self.request("GET", API, headers)[1])
        self.assertEqual(refreshed_a["targetKey"], tab_a["targetKey"])
        self.assertNotEqual(tab_b["targetKey"], tab_a["targetKey"])
        self.assertNotIn("known-note-a", json.dumps(tab_a))
        for tab in (tab_a, tab_b):
            auth = {**headers, "Content-Type": "application/json", "Origin": self.server.origin,
                    "X-Pala-CSRF": tab["csrf"]}
            self.assertEqual(self.request("POST", API, auth, {"op": "wifi.remove", "ssid": "Example",
                                                            "_target": "should-be-ignored"})[0], 200)
        self.assertEqual([call["_target"] for call in self.calls], ["known-note-a", "known-note-b"])

    def test_html_resource_normalizes_windows_line_endings(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "note_settings_page.inc"
            page.write_bytes(b'R"PALAHTML(\r\n<!doctype html>\r\n)PALAHTML"\r\n')
            self.assertEqual(settings_page(page), b"\n<!doctype html>\n")


class NoteSettingsTests(unittest.TestCase):
    def test_developer_mode_round_trip_is_typed_and_usb_only(self):
        from note_settings import note_request, note_response

        for enabled in (False, True):
            request = {"op": "developer.save", "enabled": enabled}
            self.assertEqual(note_request(request), request)
            reply = {"ok": True, "device": {"name": "Kubo", "language": "sk", "developerMode": enabled}}
            self.assertIs(note_response(reply, "USB")["device"]["developerMode"], enabled)
            for transport in ("BLE", "Wi-Fi"):
                self.assertNotIn("developerMode", note_response(reply, transport)["device"])
        for unknown in (0, 1, "false", None):
            with self.assertRaises(SettingsError):
                note_request({"op": "developer.save", "enabled": unknown})

    def test_note_settings_keep_optional_codex_window_selection(self):
        from note_settings import note_request, note_response

        base = {"op": "settings.save", "name": "Kubo", "language": "sk"}
        self.assertEqual(note_request(base), base)
        for weekly in (True, False):
            request = {**base, "weeklyCodexLimit": weekly}
            self.assertEqual(note_request(request), request)
            reply = {"ok": True, "device": {"name": "Kubo", "language": "sk", "weeklyCodexLimit": weekly},
                     "wifi": [], "peers": []}
            self.assertIs(note_response(reply, "USB")["device"]["weeklyCodexLimit"], weekly)
        with self.assertRaises(SettingsError):
            note_request({**base, "weeklyCodexLimit": "weekly"})

    def test_host_preferences_are_rejected_before_contacting_the_note(self):
        route = SettingsRoute(self.fail, None)
        for op in ("bridge.save", "bridge.processing.save", "bridge.processing.check", "bridge.processing.codex.check"):
            with self.subTest(op=op), self.assertRaises(SettingsError):
                route({"op": op})

    def test_locked_ble_read_does_not_include_bridge_or_other_settings(self):
        def transport(request):
            self.assertEqual(request["op"], "get")
            if request.get("session"):
                return {"ok": True, "device": {"name": "Kubo", "language": "sk"}, "wifi": [], "peers": []}, "BLE"
            return {"ok": False, "access": "locked", "_selectedDevice": "fixture-note",
                    "device": {"name": "Private Note"}, "wifi": [{"ssid": "Private network"}]}, "BLE"

        route = SettingsRoute(transport, None)
        locked = route({"op": "get"})
        self.assertEqual(locked["access"], "locked")
        self.assertEqual(locked["_selectedDevice"], "fixture-note")
        self.assertFalse({"device", "wifi", "bridge", "capabilities"} & locked.keys())
        signed_in = route({"op": "get", "session": "a1" * 24})
        self.assertNotIn("bridge", signed_in)
        self.assertEqual(signed_in["device"]["name"], "Kubo")

    def test_note_response_omits_all_credentials(self):
        wire = {"ok": True, "device": {"name": "Kubo", "language": "sk", "token": "secret"},
                "wifi": [{"ssid": "MyWiFi", "password": "secret"}],
                "peers": [{"id": "bridge-a", "name": "Bridge", "token": "secret", "primary": True}],
                "token": "secret"}
        route = SettingsRoute(lambda data: (wire, "USB"), None)
        public = route({"op": "get"})
        self.assertNotIn("bridge", public)
        self.assertNotIn("secret", json.dumps(public))
        self.assertEqual(public["wifi"], [{"ssid": "MyWiFi"}])
        self.assertEqual(public["peers"], [{"id": "bridge-a", "name": "Bridge", "primary": True}])
        self.assertEqual(public["bridgeOrder"], ["bridge-a"])

    def test_trash_capability_and_only_requested_metadata_pass_through(self):
        replies = {
            "get": {"ok": True, "device": {"name": "Kubo", "language": "en", "memoryTrash": True}},
            "trash.status": {"ok": True, "days": 90, "count": 1, "audio": "private fixture"},
            "trash.entry": {"ok": True, "entry": {"num": 7, "tag": "note", "trashedAt": 0,
                "capturedUtc": "2026-11-21T00:15:00Z", "preview": "private fixture"}},
            "trash.restore": {"ok": True, "extra": "private fixture"},
            "trash.retention": {"ok": True, "extra": "private fixture"},
            "trash.empty": {"ok": True, "more": True, "extra": "private fixture"},
        }
        requests = []

        def transfer(data):
            requests.append(data)
            return replies[data["op"]], "BLE"

        route = SettingsRoute(transfer, None)
        self.assertTrue(route({"op": "get"})["device"]["memoryTrash"])
        self.assertEqual(route({"op": "trash.status"}), {"ok": True, "transport": "BLE", "days": 90, "count": 1})
        entry = {"num": 7, "tag": "note", "trashedAt": 0, "capturedUtc": "2026-11-21T00:15:00Z"}
        self.assertEqual(route({"op": "trash.entry", "index": 0, "_target": "bound-note", "extra": "ignored"}),
                         {"ok": True, "transport": "BLE", "entry": entry})
        self.assertEqual(requests[-1], {"op": "trash.entry", "index": 0, "_target": "bound-note"})
        self.assertEqual(route({"op": "trash.restore", "num": 7}), {"ok": True, "transport": "BLE"})
        self.assertEqual(route({"op": "trash.retention", "days": 3650}), {"ok": True, "transport": "BLE"})
        self.assertEqual(route({"op": "trash.empty", "confirmation": "EMPTY TRASH"}),
                         {"ok": True, "transport": "BLE", "more": True})
        self.assertEqual(requests[-1], {"op": "trash.empty", "confirmation": "EMPTY TRASH"})
        del replies["get"]["device"]["memoryTrash"]
        self.assertNotIn("memoryTrash", route({"op": "get"})["device"])

    def test_trash_request_rejects_invalid_metadata_or_missing_exact_confirmation(self):
        route = SettingsRoute(self.fail, None)
        for bad in ({"op": "trash.entry", "index": -1}, {"op": "trash.entry", "index": True},
                    {"op": "trash.restore", "num": 0}, {"op": "trash.retention", "days": 3651},
                    {"op": "trash.retention", "days": 0}, {"op": "trash.empty"},
                    {"op": "trash.empty", "confirmation": "EMPTY TRASH "},
                    {"op": "trash.empty", "confirmation": "MOVE ALL"}):
            with self.subTest(bad=bad), self.assertRaises(SettingsError):
                route(bad)

    def test_trash_malformed_reply_cannot_signal_permanent_deletion_complete(self):
        route = SettingsRoute(lambda data: ({"ok": True, "more": "false"}, "USB"), None)
        self.assertFalse(route({"op": "trash.empty", "confirmation": "EMPTY TRASH"})["ok"])

    def test_usb_config_uses_existing_authentication_and_reassembles_ble_pages(self):
        class Device(FakePala):
            def write(self, frame):
                if frame.startswith(b"PALA_CONFIG_V1 "):
                    data = json.loads(frame.removeprefix(b"PALA_CONFIG_V1 "))
                    self.calls.append(("config", data))
                    if "section" in data:
                        reply = {"ok": True, data["section"]: [{"ssid": "MyWiFi"}]}
                    else:
                        reply = {"ok": True, "pageCounts": {"wifi": 1, "peers": 0}}
                    self.outbox = io.BytesIO(encode_request(reply))
                    return len(frame)
                return super().write(frame)

        device = Device()
        result = paired_config(device, TOKEN, {"op": "get"})
        self.assertEqual([call[0] for call in device.calls], ["HELLO", "AUTH", "config", "config", "CLOSE"])
        self.assertEqual(result["wifi"], [{"ssid": "MyWiFi"}])

    def test_settings_transport_does_not_write_to_a_replacement_usb_target(self):
        attached = [("COM24", "note1", TOKEN)]
        requests = []

        def read(port, data):
            requests.append((port[1], data))
            return {"ok": True}

        transport = SettingsTransport(lambda: attached[0], read, threading.Lock(), threading.Event(), False)
        transport.request({"op": "get"})
        attached[0] = ("COM25", "note2", TOKEN)
        with self.assertRaisesRegex(SettingsError, "Refresh"):
            transport.request({"op": "wifi.remove", "ssid": "Example"})
        self.assertEqual(requests, [("note1", {"op": "get"})])

    def test_bluetooth_settings_request_allows_a_full_connection_and_exchange(self):
        transport = SettingsTransport(lambda: None, None, threading.Lock(), threading.Event(), True)
        request = BluetoothRequest({"op": "get"}, result={"ok": True})
        with patch.object(request.done, "wait", return_value=True) as wait, \
                patch("note_transport.BluetoothRequest", return_value=request):
            self.assertEqual(transport.request({"op": "get"}), ({"ok": True}, "BLE"))
        wait.assert_called_once_with(40)

    def test_recording_advertisement_serves_an_active_settings_request_and_yields(self):
        transport = SettingsTransport(lambda: None, None, threading.Lock(), threading.Event(), True)
        first = BluetoothRequest({"op": "get"})
        second = BluetoothRequest({"op": "get"})
        transport.bluetooth.put_nowait(first)
        requests = []

        def exchange(data):
            requests.append(data)
            if len(requests) == 1:
                transport.bluetooth.put_nowait(second)
            else:
                transport.stop.set()
            return {"ok": True}

        transport.serve_bluetooth("note1", exchange)
        self.assertEqual(requests, [{"op": "get"}])
        self.assertTrue(first.done.is_set())
        self.assertFalse(second.done.is_set())
        self.assertTrue(transport.wants_bluetooth("note1"))

        transport.serve_bluetooth("note1", exchange, keep_open=True)
        self.assertEqual(requests, [{"op": "get"}, {"op": "get"}])
        self.assertTrue(second.done.is_set())

    def test_disconnected_settings_window_leaves_next_request_for_reconnect(self):
        stop, disconnected = threading.Event(), threading.Event()
        transport = SettingsTransport(lambda: None, None, threading.Lock(), stop, True)
        first = BluetoothRequest({"op": "get"})
        second = BluetoothRequest({"op": "get"})
        transport.bluetooth.put_nowait(first)
        calls = []

        def exchange(_body):
            calls.append("old")
            if len(calls) == 1:
                disconnected.set()
                transport.bluetooth.put_nowait(second)
            else:
                stop.set()
            return {"ok": True}

        transport.serve_bluetooth("note1", exchange, keep_open=True, disconnected=disconnected.is_set)
        self.assertTrue(first.done.is_set())
        self.assertFalse(second.done.is_set())
        self.assertTrue(transport.wants_bluetooth("note1"))
        transport.serve_bluetooth("note1", lambda _: calls.append("new") or {"ok": True})
        self.assertTrue(second.done.is_set())
        self.assertEqual(calls, ["old", "new"])

    def test_pair_status_preserves_independent_legacy_credentials_and_cert_chunks(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            discovery = "pala-1234567890abcdef12345678"
            serial = "010203040506"
            legacy = {"discovery_id": discovery, "token": "baseline-api-token", "device_tokens": {serial: TOKEN}}
            store = EnrollmentStore(state, legacy)
            chunk_calls = []
            ticket = "ticket-for-note"
            paired = {"ok": True, "state": "paired", "id": discovery, "serial": serial,
                      "advertiser": "111213141516", "token": "independent-pairing-token"}

            def exchange(data):
                match data["op"]:
                    case "pair.start":
                        self.assertEqual(data["host"], f"{discovery}.local")
                        self.assertEqual(data["name"], "My Bridge")
                        return {"ok": True, "state": "approved", "ticket": ticket}
                    case "pair.certificate":
                        self.assertEqual(data["ticket"], ticket)
                        chunk_calls.append((data["offset"], len(data["chunk"]), data["final"]))
                        return {"ok": True}
                    case "pair.status":
                        return paired
                raise AssertionError("Unexpected pairing operation.")

            complete_pairing(PairJob("usb", "My Bridge"), exchange, store, "A" * 544,
                             f"{discovery}.local", attached_serial=serial)
            self.assertEqual(chunk_calls, [(0, 240, False), (240, 240, False), (480, 64, True)])
            self.assertEqual(legacy["device_tokens"][serial], TOKEN)
            self.assertEqual(store.tokens()[serial], paired["token"])
            bridge = type("BridgeFixture", (), {"config": legacy, "state": state})
            self.assertTrue(authorize_bridge_device(bridge, "Bearer " + TOKEN))
            self.assertTrue(authorize_bridge_device(bridge, "Bearer " + paired["token"]))
            self.assertFalse(authorize_bridge_device(bridge, "Bearer remote-unpaired-token"))

    def test_transport_only_ble_enrollment_waits_for_receipt_after_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            store = EnrollmentStore(Path(folder), {})
            bridge = store.bridge_id()
            ticket = "note-transient-ticket"
            requests = []

            def exchange(data):
                requests.append(data)
                if data["op"] == "pair.start":
                    return {"ok": True, "state": "approved", "ticket": ticket}
                return {"ok": True, "state": "paired", "id": bridge, "serial": "010203040506",
                        "advertiser": "020304050607", "token": TOKEN}

            self.assertEqual(complete_pairing(PairJob("ble", "My Bridge"), exchange, store), "010203040506")
            self.assertEqual([call["op"] for call in requests], ["pair.start", "pair.status"])
            self.assertNotIn("host", requests[0])
            self.assertEqual(requests[0]["name"], "My Bridge")
            self.assertEqual(store.tokens()["010203040506"], TOKEN)

    def test_broker_only_exposes_explicit_numeric_code_and_can_cancel(self):
        configured_name = "Workshop"
        broker = PairingBroker(lambda _: None, True, lambda: configured_name)
        started = broker.route({"op": "pair.start", "transport": "ble"})
        self.assertEqual(started["bridgeName"], "Workshop")
        configured_name = "Renamed during pairing"
        self.assertEqual(broker.route({"op": "pair.status", "ticket": started["ticket"]})["bridgeName"], "Workshop")
        ticket = started["ticket"]
        job = broker.claim_ble()
        self.assertIsNone(broker.claim_ble())
        with self.assertRaises(SettingsError):
            broker.route({"op": "pair.confirm", "ticket": ticket, "accepted": True})
        self.assertTrue(job.show_code("061234"))
        self.assertEqual(broker.route({"op": "pair.status", "ticket": ticket})["code"], "061234")
        self.assertEqual(broker.route({"op": "pair.confirm", "ticket": ticket, "accepted": True})["state"], "pending")
        self.assertTrue(job.accepted)
        response = broker.route({"op": "pair.confirm", "ticket": ticket, "accepted": False})
        self.assertEqual(response["state"], "cancelled")
        self.assertNotIn("code", response)



class WindowsPairingTests(unittest.IsolatedAsyncioTestCase):
    async def test_requires_the_exact_numeric_ceremony_and_protection(self):
        for old_bond, callback_kind in ((False, 8), (False, 1), (True, 8)):
            with self.subTest(old_bond=old_bond, callback_kind=callback_kind):
                callback_complete = asyncio.Event()
                receipts = []
                args = SimpleNamespace(pairing_kind=callback_kind, pin="061234",
                    accept=lambda: receipts.append("accept"),
                    get_deferral=lambda: SimpleNamespace(complete=callback_complete.set))

                class Custom:
                    def add_pairing_requested(self, handler):
                        self.handler = handler
                        return 17

                    def remove_pairing_requested(self, token):
                        receipts.append(("removed", token))

                    async def pair_with_protection_level_async(self, ceremony, protection):
                        receipts.append((ceremony, protection))
                        self.handler(None, args)
                        if callback_kind == 8:
                            await asyncio.wait_for(callback_complete.wait(), timeout=2)
                        return SimpleNamespace(status=0, protection_level_used=3)

                info = SimpleNamespace(pairing=SimpleNamespace(is_paired=old_bond, can_pair=True, custom=Custom()))
                native = SimpleNamespace(device_information=SimpleNamespace(id="synthetic"),
                                         close=lambda: receipts.append("closed"))

                async def open_address(address):
                    self.assertEqual(address, 0x010203040506)
                    return native

                async def load_info(name):
                    self.assertEqual(name, "synthetic")
                    return info

                modules = {
                    "winrt.windows.devices.bluetooth": SimpleNamespace(BluetoothLEDevice=SimpleNamespace(
                        from_bluetooth_address_async=open_address)),
                    "winrt.windows.devices.enumeration": SimpleNamespace(
                        DeviceInformation=SimpleNamespace(create_from_id_async=load_info),
                        DevicePairingKinds=SimpleNamespace(CONFIRM_PIN_MATCH=8),
                        DevicePairingProtectionLevel=SimpleNamespace(ENCRYPTION_AND_AUTHENTICATION=3),
                        DevicePairingResultStatus=SimpleNamespace(PAIRED=0)),
                }
                job = PairJob("ble", "My Bridge")
                device = SimpleNamespace(address="01:02:03:04:05:06")
                with patch.dict(sys.modules, modules):
                    if old_bond:
                        with self.assertRaisesRegex(SettingsError, "Remove this exact Note"):
                            await windows_numeric_pair(device, job)
                        self.assertEqual(receipts, ["closed"])
                    elif callback_kind != 8:
                        with self.assertRaisesRegex(SettingsError, "not confirmed"):
                            await windows_numeric_pair(device, job)
                        self.assertEqual(receipts, [(8, 3), ("removed", 17), "closed"])
                    else:
                        pairing = asyncio.create_task(windows_numeric_pair(device, job))
                        for _ in range(20):
                            if job.snapshot()["state"] == "confirm":
                                break
                            await asyncio.sleep(.01)
                        self.assertEqual(job.snapshot()["code"], "061234")
                        self.assertNotIn("accept", receipts)
                        job.confirm(True)
                        await asyncio.wait_for(pairing, timeout=2)
                        self.assertEqual(receipts, [(8, 3), "accept", ("removed", 17), "closed"])


class ManagedWatcherSettingsTests(unittest.TestCase):
    def test_managed_bluetooth_drains_ordinary_backlog_before_weather(self):
        stop = threading.Event()
        link = FakePala()
        actions = []
        forecast = {"days": []}

        def start_bluetooth(_tokens, _stop, drain, _error, **_options):
            link.failed = False
            drain(link, "fixture-note", TOKEN, False, delivery_only=True)
            drain(link, "fixture-note", TOKEN, True)
            # If GATT closes while waiting for the next settings request,
            # do not start a slow Home lookup on the dead connection.
            with patch("note_transport.SettingsTransport.serve_bluetooth",
                       side_effect=lambda *a, **kw: setattr(link, "failed", True)):
                before = list(actions)
                drain(link, "fixture-note", TOKEN, True)
                self.assertEqual(actions, before)
            link.failed = False
            actions.append("ordinary advertisement")
            drain(link, "fixture-note", TOKEN, False)
            actions.append("ordinary advertisement while ASR is busy")
            drain(link, "fixture-note", TOKEN, False)

        def drain_recordings(_link, _token, bridge, *_args):
            if not bridge.local_transcription_ready():
                return False
            actions.append("recording")
            return True

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "synthetic-profile"
            self.enterContext(patch("usb_sync.sync_requested_workspace",
                                    side_effect=lambda *_: actions.append("workspace")))
            with (patch("pair.STATE", state),
                  patch("bridge.Bridge") as bridge,
                  patch("bridge.managed_stop_event", return_value=stop),
                  patch("bridge.local_dictation_settings", return_value={}),
                  patch("note_web.serve_settings"),
                  patch("note_transport.SettingsTransport.serve_bluetooth",
                        side_effect=lambda _device, _exchange, *, keep_open, archive_session, disconnected=None:
                            actions.append(("settings", keep_open))),
                  patch("usb_sync.transfer_paired_clock", side_effect=lambda *_: actions.append("clock")),
                  patch("usb_sync.manual_home_request", return_value=0),
                  patch("usb_sync.transfer_note_name", side_effect=lambda *_: actions.append("metadata")),
                  patch("pala_google.home_dashboard_payload",
                        side_effect=["h2,3,0,19:30", "h2,3,0,-", "h2,3,1,-", "h2,3,1,-"]),
                  patch("usb_sync.transfer_delivery_counts",
                        side_effect=lambda *_, dashboard: actions.append(("home", dashboard))),
                  patch("usb_sync.transfer_holidays", side_effect=lambda *_: actions.append("holidays")),
                  patch("weather.ForecastCache.get",
                        side_effect=lambda: actions.append("weather lookup") or forecast),
                  patch("usb_sync.transfer_forecast",
                        side_effect=lambda *_: actions.append("weather transfer")),
                  patch("usb_sync.drain_bluetooth_backlog", side_effect=drain_recordings),
                  patch("usb_sync.watch_paired", side_effect=lambda *_args, **_kwargs: stop.set()),
                  patch("bluetooth_sync.start_bluetooth_watcher", side_effect=start_bluetooth),
                  patch.object(sys, "platform", "win32"),
                  patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                  patch.dict(os.environ, PALA_NOTE_SETTINGS_OWNER="a" * 32)):
                bridge.return_value.local_transcription_ready.side_effect = [True, False]
                main()

        self.assertEqual(actions, ["workspace", ("home", "h2,3,0,19:30"), ("settings", True), ("home", "h2,3,0,-"), "ordinary advertisement",
                                   ("settings", False), "clock", "recording", "metadata",
                                   ("home", "h2,3,1,-"), "workspace", "holidays",
                                   "weather lookup", "weather transfer",
                                   "ordinary advertisement while ASR is busy", ("settings", False), "clock",
                                   "metadata", ("home", "h2,3,1,-"), "workspace", "holidays", "weather lookup", "weather transfer"])
        self.assertEqual(bridge.return_value.local_transcription_ready.call_count, 2)

    def test_managed_watcher_first_run_serves_page_until_its_owner_stops(self):
        owner = "a" * 32
        stop = threading.Event()
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "synthetic-profile"
            descriptor = state / "note-settings-runtime.json"
            with (patch("pair.STATE", state), patch("bridge.STATE", state),
                  patch("bridge.managed_stop_event", return_value=stop),
                  patch("bridge.local_dictation_settings", return_value={}),
                  patch("serial.tools.list_ports.comports", return_value=[]),
                  patch("bluetooth_sync.start_bluetooth_watcher", return_value=None),
                  patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                  patch.dict(os.environ, PALA_NOTE_SETTINGS_OWNER=owner)):
                process = threading.Thread(target=main, daemon=True)
                process.start()
                try:
                    deadline = time.monotonic() + 3
                    while process.is_alive() and not descriptor.exists() and time.monotonic() < deadline:
                        time.sleep(.01)
                    self.assertTrue(descriptor.is_file())
                    status = json.loads(descriptor.read_text())
                    self.assertEqual(status["Owner"], owner)
                    link = urlsplit(status["Url"])
                    self.assertEqual((link.scheme, link.hostname, link.path), ("http", "127.0.0.1", "/settings"))
                    connection = http.client.HTTPConnection(link.hostname, link.port, timeout=3)
                    try:
                        connection.request("GET", API, headers={"X-Pala-Settings": "1"})
                        reply = connection.getresponse()
                        data = json.loads(reply.read())
                        self.assertFalse(data["ok"])
                        self.assertTrue(data["capabilities"]["pair"])
                        self.assertNotIn("bridge", data)
                        self.assertIn("csrf", data)
                    finally:
                        connection.close()
                finally:
                    stop.set()
                    process.join(4)
                self.assertFalse(process.is_alive())
                self.assertFalse(descriptor.exists())
                self.assertFalse((state / "config.json").exists())


class SyncTimingSettingsTests(unittest.TestCase):
    def test_timing_round_trip_and_validation(self):
        for mode in range(4):
            request = {"op": "sync.save", "mode": mode}
            self.assertEqual(note_request(request), request)
            device = {"name": "Willow", "language": "en", "syncTiming": mode}
            self.assertEqual(note_response({"ok": True, "device": device}, "USB")["device"], device)
        for mode in (-1, 4, True, "0", None):
            with self.subTest(mode=mode), self.assertRaises(SettingsError):
                note_request({"op": "sync.save", "mode": mode})
        device = {"name": "Willow", "language": "en"}
        self.assertNotIn("syncTiming", note_response({"ok": True, "device": device}, "BLE")["device"])

class NavigationAndPriorityTests(unittest.TestCase):
    def test_wireless_radios_round_trip_without_coercion(self):
        for wifi, bluetooth in ((True, True), (False, True), (True, False), (False, False)):
            radios = {"wifiEnabled": wifi, "bluetoothEnabled": bluetooth}
            with self.subTest(**radios):
                request = {"op": "radios.save", **radios}
                self.assertEqual(note_request(request), request)
                device = {"name": "Willow", "language": "en", **radios}
                self.assertEqual(note_response({"ok": True, "device": device}, "BLE")["device"], device)
        for invalid in ({"wifiEnabled": False}, {"wifiEnabled": 0, "bluetoothEnabled": True}):
            with self.assertRaises(SettingsError):
                note_request({"op": "radios.save", **invalid})

    def test_wrap_and_wireless_priority_are_strict_booleans(self):
        ops = ({"op": "pages.save", "pages": "TECNm", "wrap": False},
               {"op": "wireless.save", "preferBluetooth": True})
        for op in ops:
            self.assertEqual(note_request(op), op)
            field = "wrap" if op["op"] == "pages.save" else "preferBluetooth"
            with self.assertRaises(SettingsError):
                note_request(dict(op, **{field: 1}))
        device = {"name": "Willow", "language": "en", "pageWrap": False, "preferBluetooth": True}
        self.assertEqual(note_response({"ok": True, "device": device}, "USB")["device"], device)
