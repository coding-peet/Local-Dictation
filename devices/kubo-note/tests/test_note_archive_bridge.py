"""Exercise archive HTTP operations through the same authenticated USB framing as the watcher."""
import base64
import contextlib
import http.client
import io
import json
from pathlib import Path
import sys
import threading
import time
import unittest
import wave
from unittest.mock import patch

NOTE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NOTE / "mac-bridge"))

from note_archive import BLE_BLOCK_BYTES, BLOCK_BYTES, BLOCKS_PER_SESSION, FIRST_BATCH_BLOCKS, NoteArchive, UsbArchive
from note_settings import PREFIX, note_response
from note_transport import BluetoothRequest, SettingsTransport
from note_web import API, SettingsError, SettingsHTTPServer, settings_page
from test_usb_sync import FakePala, TOKEN
from usb_sync import BufferedSerial, UsbReplyTimeout, UsbSyncError, paired_archive_session, paired_config


class ArchiveNote(FakePala):
    def __init__(self):
        super().__init__()
        stream = io.BytesIO()
        with wave.open(stream, "wb") as audio:
            audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(range(256)) * 1000)
        self.files = {"wav": stream.getvalue(), "txt": ("Full transcript \u010d. " * 15000).encode()}
        self.commands = []
        self.version = 1
        self.list_reply = None
        self.read_reply = None
        self.authenticated = False

    def write(self, raw):
        if not raw.startswith(PREFIX):
            count = super().write(raw)
            if raw.startswith(b"KUBO_USB_V1 AUTH "):
                self.authenticated = True
            if raw == b"KUBO_USB_V1 CLOSE\n":
                self.authenticated = False
            return count
        assert self.authenticated
        request = json.loads(raw[len(PREFIX):])
        self.commands.append(request)
        op = request["op"]
        if op == "get":
            response = {"device": {"name": "Kubo", "language": "en", "archiveVersion": self.version}}
        elif op == "archive.list":
            if self.list_reply is not None:
                response = self.list_reply
            elif request["month"]:
                response = {"items": [{"id": 194, "text": True, "utc": ""}], "next": None}
            else:
                response = {"items": ["000000", "202611"], "next": 27}
        elif op == "archive.stat":
            response = {"size": len(self.files[request["kind"]])}
        elif op == "archive.read":
            size, start = request["length"], request["offset"]
            assert 0 < size <= BLOCK_BYTES
            chunk = self.files[request["kind"]][start:start + size]
            response = self.read_reply or {"data": base64.b64encode(chunk).decode("ascii")}
        else:
            raise AssertionError(op)
        frame = PREFIX + json.dumps({"ok": True, **response}).encode() + b"\n"
        self.outbox = io.BytesIO(frame)
        return len(raw)


class SleepyUsbNote(ArchiveNote, BufferedSerial):
    """Drive the production USB handshake branch with real challenge HMACs."""

    def __init__(self, *, lose_hello=0, lose_auth=0):
        super().__init__()
        self.lose_hello, self.lose_auth = lose_hello, lose_auth
        self.late_challenge = b""

    def write(self, raw):
        sent = super().write(raw)
        if raw.startswith(b"KUBO_USB_V1 HELLO "):
            if self.lose_hello:
                self.lose_hello -= 1
                self.late_challenge = self.outbox.read()
                self.outbox = io.BytesIO()
            elif self.late_challenge:
                self.outbox = io.BytesIO(self.late_challenge + self.outbox.read())
                self.late_challenge = b""
        if raw.startswith(b"KUBO_USB_V1 AUTH ") and self.lose_auth:
            self.lose_auth -= 1
            self.outbox = io.BytesIO()
        return sent


class SettingsHandshakeTests(unittest.TestCase):
    def setUp(self):
        self.now = 0

        def tick():
            self.now += .05
            return self.now

        clock = patch("usb_sync.time.monotonic", side_effect=tick)
        clock.start()
        self.addCleanup(clock.stop)

    def test_idle_hello_and_lost_auth_recover_on_same_handle(self):
        note = SleepyUsbNote(lose_hello=1, lose_auth=1)
        with paired_archive_session(note, TOKEN) as exchange:
            self.assertTrue(exchange({"op": "archive.stat", "id": 194, "kind": "txt"})["ok"])
        self.assertEqual([cmd for cmd, _ in note.calls], ["HELLO", "HELLO", "AUTH", "CLOSE", "HELLO", "AUTH", "CLOSE"])
        nonces = [args[0] for cmd, args in note.calls if cmd == "HELLO"]
        self.assertEqual(len(set(nonces)), 3)
        self.assertEqual(len(note.commands), 1)
        self.assertLess(self.now, 6)

    def test_watcher_releases_usb_quickly_and_only_retries_the_handshake(self):
        from usb_sync import transfer_paired_clock

        note = SleepyUsbNote(lose_hello=1, lose_auth=1)
        note.watched = True
        # The fixture declines CLOCK on legacy firmware. Losing a handshake
        # response may retry authentication, never the application command.
        self.assertFalse(transfer_paired_clock(note, (TOKEN,)))
        self.assertEqual([cmd for cmd, _ in note.calls],
                         ["HELLO", "HELLO", "AUTH", "CLOSE", "HELLO", "AUTH", "CLOCK", "CLOSE"])
        self.assertEqual(len({args[0] for cmd, args in note.calls if cmd == "HELLO"}), 3)
        self.assertLess(self.now, 6)

        for key in (TOKEN, "different-paired-note-token"):
            self.now = 0
            note = SleepyUsbNote(lose_hello=9 if key == TOKEN else 0)
            note.watched = True
            with self.assertRaises(UsbSyncError):
                transfer_paired_clock(note, (key,))
            self.assertEqual([cmd for cmd, _ in note.calls], ["HELLO", "HELLO"] if key == TOKEN else ["HELLO"])
            self.assertLess(self.now, 4)

        # A one-shot recovery command can still wait for slow initial storage.
        self.now = 0
        with self.assertRaises(UsbReplyTimeout):
            transfer_paired_clock(SleepyUsbNote(lose_hello=9), (TOKEN,))
        self.assertGreaterEqual(self.now, 35)

    def test_settings_retry_waits_for_a_slow_waking_note(self):
        note = SleepyUsbNote(lose_hello=1)
        read = note.read_until

        def delayed(*args):
            if len(note.calls) == 2 and self.now < 2:
                return b""
            return read(*args)

        with patch.object(note, "read_until", side_effect=delayed):
            self.assertTrue(paired_config(note, TOKEN, {"op": "get"})["ok"])
        self.assertEqual([cmd for cmd, _ in note.calls], ["HELLO", "HELLO", "AUTH", "CLOSE"])
        self.assertGreaterEqual(self.now, 2)
        self.assertLess(self.now, 3)

    def test_repeated_handshake_timeout_is_bounded_and_wrong_peer_is_rejected(self):
        for note, token, expected in (
                (SleepyUsbNote(lose_hello=9), TOKEN, ["HELLO", "HELLO"]),
                (SleepyUsbNote(lose_auth=9), TOKEN, ["HELLO", "AUTH", "CLOSE", "HELLO", "AUTH", "CLOSE"]),
                (SleepyUsbNote(), "different-paired-note-token", ["HELLO"])):
            self.now = 0
            with self.assertRaises(UsbSyncError):
                paired_config(note, token, {"op": "get"})
            self.assertEqual([cmd for cmd, _ in note.calls], expected)
            self.assertFalse(note.commands)
            self.assertLess(self.now, 10)

    def test_usb_setting_is_sent_only_once_after_the_handshake_recovers(self):
        note = SleepyUsbNote(lose_hello=1)
        with patch("usb_sync.config_exchange", side_effect=SettingsError("Mutation receipt unavailable")) as exchange:
            with self.assertRaises(SettingsError):
                paired_config(note, TOKEN, {"op": "auth.policy", "required": True})
        exchange.assert_called_once_with(note, {"op": "auth.policy", "required": True})
        self.assertEqual([cmd for cmd, _ in note.calls], ["HELLO", "HELLO", "AUTH", "CLOSE"])

    def test_bluetooth_settings_do_not_repeat_a_failed_hello(self):
        note = ArchiveNote()
        def silent_hello(raw):
            count = FakePala.write(note, raw)
            note.outbox = io.BytesIO()
            return count
        with patch.object(note, "write", side_effect=silent_hello):
            with self.assertRaises(UsbReplyTimeout):
                paired_config(note, TOKEN, {"op": "get"})
        self.assertEqual([cmd for cmd, _ in note.calls], ["HELLO"])


class UsbArchiveTests(unittest.TestCase):
    def setUp(self):
        self.note = ArchiveNote()
        self.target = "aabbccddeeff"
        self.port = ("fixture-usb", self.target, TOKEN)
        self.lock = threading.Lock()
        transport = SettingsTransport(lambda: self.port, lambda port, data: paired_config(self.note, port[2], data),
                                      self.lock, threading.Event(), True)
        self.transport = transport
        self.archive = UsbArchive(lambda target, cancelled: transport.archive_session(
            target, cancelled, lambda port: paired_archive_session(self.note, port[2])))

    @contextlib.contextmanager
    def server(self):
        def route(data):
            reply, link = self.transport.request(data)
            return {**note_response(reply, link), "_selectedDevice": reply.get("_selectedDevice")}

        with SettingsHTTPServer(route, settings_page(), archive=self.archive) as server:
            self.server_instance = server
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                yield
            finally:
                server.shutdown()
                worker.join()

    def request(self, method, path, headers=None, value=None):
        with contextlib.closing(http.client.HTTPConnection("127.0.0.1", self.server_instance.server_port, timeout=5)) as connection:
            connection.request(method, path, json.dumps(value) if value is not None else None, headers or {})
            response = connection.getresponse()
            return response.status, response.read(), dict(response.getheaders())

    def headers(self):
        status, data, _ = self.request("GET", API, {"X-Pala-Settings": "1"})
        self.assertEqual(status, 200)
        page = json.loads(data)
        return {"Content-Type": "application/json", "Origin": self.server_instance.origin,
                "X-Pala-Settings": "1", "X-Pala-CSRF": page["csrf"]}, page

    def post(self, headers, **data):
        status, body, _ = self.request("POST", API, headers, data)
        return status, json.loads(body)

    def test_browser_reads_pages_full_utf8_download_and_audio_ranges(self):
        with self.server():
            hdr, page = self.headers()
            self.assertTrue(page["capabilities"]["archive"])
            status, html, headers = self.request("GET", "/archive")
            self.assertEqual((status, html), (200, (NOTE / "mac-bridge/note_archive.html").read_bytes()))
            for path in ("/archive", "/settings"):
                csp = self.request("GET", path)[2]["Content-Security-Policy"]
                self.assertIn("media-src 'self'", csp)
                self.assertIn("form-action 'self'", csp)
            self.assertTrue(page["targetKey"])
            for month, expected in (("", ["000000", "202611"]), ("000000", [{"id": 194, "text": True, "utc": ""}])):
                status, result = self.post(hdr, op="archive.list", legacy=True, month=month, cursor=0)
                self.assertEqual((200, expected), (status, result["items"]))
                self.assertTrue(self.note.commands[-1]["legacy"])
            for kind in ("txt", "wav"):
                status, result = self.post(hdr, op="archive.file", id=194, kind=kind)
                url = result["url"]
                self.assertEqual(status, 200)
                self.assertRegex(url, r"^/archive/file/[A-Za-z0-9_-]{43}$")
                self.assertNotIn(self.target, url)
                full = self.note.files[kind]
                status, body, reply = self.request("GET", url + "?download=1")
                self.assertEqual((status, body), (200, full))
                self.assertEqual(reply["Cache-Control"], "no-store")
                self.assertEqual(reply["Content-Disposition"], f'attachment; filename="note-194.{kind}"')
                self.assertEqual(reply["Content-Type"], "audio/wav" if kind == "wav" else "text/plain; charset=utf-8")
                for spec, start, end in (("9-11", 9, 12), ("-15", len(full)-15, len(full)),
                                         ("200000-", 200000, len(full)), ("7-999999", 7, len(full))):
                    status, body, reply = self.request("GET", url, {"Range": "bytes=" + spec})
                    self.assertEqual((status, body), (206, full[start:end]))
                    self.assertEqual(reply["Content-Range"], f"bytes {start}-{end-1}/{len(full)}")
                    self.assertTrue(reply["Content-Disposition"].startswith("inline;"))
                    self.assertEqual(reply["Accept-Ranges"], "bytes")
                for spec in ("-0", "999999-", "3-1", "8-10,13-18", "-"):
                    status, _, reply = self.request("GET", url, {"Range": "bytes=" + spec})
                    self.assertEqual((status, reply["Content-Range"]), (416, f"bytes */{len(full)}"))

    def test_http_grants_require_supported_paired_usb_and_same_origin(self):
        with self.server():
            for value in (0, True, 3, None):
                self.note.version = value
                hdr, page = self.headers()
                self.assertNotIn("archive", page["capabilities"])
                self.assertEqual(self.post(hdr, op="archive.file", id=194, kind="txt")[0], 403)
            self.note.version = 1
            reply = {"ok": True, "device": {"name": "Test", "language": "en", "archiveVersion": 1}}
            self.assertNotIn("archive", note_response(reply, "BLE")["capabilities"])
            reply["device"]["archiveVersion"] = 2
            for link in ("USB", "BLE"):
                self.assertTrue(note_response(reply, link)["capabilities"]["archive"])
            hdr, _ = self.headers()
            _, result = self.post(hdr, op="archive.file", id=194, kind="txt", _target="forged")
            url = result["url"]
            for headers in ({"Host": "invalid"}, {"Origin": "http://example.test"}, {"Sec-Fetch-Site": "cross-site"},
                            {"Sec-Fetch-Site": "same-site"}, {"Sec-Fetch-Dest": "iframe"},
                            {"Referer": "http://127.0.0.1:42/other"}):
                self.assertEqual(self.request("GET", url, headers)[0], 403)
            for headers in ({"Origin": "http://example.test"}, {"X-Pala-CSRF": "invalid"}):
                self.assertEqual(self.post({**hdr, **headers}, op="archive.list", legacy=False, month="", cursor=0)[0], 403)
            for path in (url + "?a=2", url + "?download=0", url + "suffix"):
                self.assertEqual(self.request("GET", path)[0], 404)
            self.server_instance.files[url.rsplit("/", 1)[1]] = (time.monotonic() - 1, None)
            self.assertEqual(self.request("GET", url)[0], 404)

    def test_successful_seeks_renew_a_playing_file_until_it_goes_idle(self):
        now = 100
        with self.server(), patch("note_web.time") as clock:
            clock.monotonic.side_effect = lambda: now
            hdr, _ = self.headers()
            _, grant = self.post(hdr, op="archive.file", id=194, kind="wav")
            for _ in range(5):
                now += 250
                self.assertEqual(self.request("GET", grant["url"], {"Range": "bytes=15-45"})[0], 206)
            now += 301
            self.assertEqual(self.request("GET", grant["url"])[0], 404)

    def test_replacement_and_disconnection_never_read_another_note_or_ble(self):
        with self.server():
            hdr, _ = self.headers()
            _, result = self.post(hdr, op="archive.file", id=194, kind="wav")
            count = len(self.note.commands)
            for port in (None, ("other", "112233445566", TOKEN)):
                self.port = port
                self.assertEqual(self.request("GET", result["url"])[0], 409)
                self.assertEqual(self.request("GET", result["url"], {"Range": "bytes=999999-"})[0], 409)
                _, failed = self.post(hdr, op="archive.file", id=194, kind="txt")
                self.assertFalse(failed["ok"])
                self.assertNotIn("url", failed)
                self.assertTrue(self.transport.bluetooth.empty())
                self.assertEqual(len(self.note.commands), count)

    def test_changed_size_zero_files_and_invalid_blocks(self):
        with self.server():
            hdr, _ = self.headers()
            _, grant = self.post(hdr, op="archive.file", id=194, kind="txt")
            self.note.files["txt"] = b""
            self.assertEqual(self.request("GET", grant["url"])[0], 409)
            _, empty = self.post(hdr, op="archive.file", id=194, kind="txt")
            self.assertEqual(self.request("GET", empty["url"])[:2], (200, b""))
            self.assertEqual(self.request("GET", empty["url"], {"Range": "bytes=0-"})[0], 416)
            _, wav = self.post(hdr, op="archive.file", id=194, kind="wav")
            self.note.read_reply = {"data": "!" * (BLOCK_BYTES // 3 * 4)}
            self.assertEqual(self.request("GET", wav["url"])[0], 409)

    def test_validate_pages_and_keep_password_sessions_out_of_urls(self):
        with self.server():
            hdr, _ = self.headers()
            session = "b" * 48
            hdr["X-Pala-Note-Session"] = session
            for values in ({"legacy": 0, "month": "", "cursor": 0}, {"legacy": False, "month": "../", "cursor": 0},
                           {"legacy": True, "month": "", "cursor": -1}):
                self.assertFalse(self.post(hdr, op="archive.list", **values)[1]["ok"])
            for values in ({"id": False, "kind": "wav"}, {"id": 0, "kind": "txt"}, {"id": 3, "kind": "log"}):
                self.assertFalse(self.post(hdr, op="archive.file", **values)[1]["ok"])
            query = {"op": "archive.list", "month": "", "cursor": 20, "legacy": False}
            for bad in ({"next": 20, "items": []}, {"next": None, "items": ["202699"]}, {"items": []}):
                self.note.list_reply = bad
                self.assertFalse(self.post(hdr, **query)[1]["ok"])
            self.note.list_reply = {"next": 21, "items": []}
            self.assertEqual(self.post(hdr, **query)[1], {"ok": True, "next": 21, "items": []})
            _, grant = self.post(hdr, op="archive.file", id=194, kind="txt")
            self.assertNotIn(session, grant["url"])
            self.assertEqual(self.request("GET", grant["url"], {"Range": "bytes=0-8"})[0], 206)
            self.assertTrue(all(c["session"] == session for c in self.note.commands if c["op"].startswith("archive.")))

    def test_slow_usb_yields_after_the_time_slice_before_the_block_limit(self):
        file = self.archive.file(self.target, 194, "wav")
        with patch("note_archive.time") as clock:
            clock.monotonic.side_effect = (index * .31 for index in range(1000))
            chunks = self.archive.chunks(file, 0, file.size)
            self.assertEqual(len(next(chunks)), 4 * BLOCK_BYTES)
            self.assertEqual(len(next(chunks)), 4 * BLOCK_BYTES)
            self.assertFalse(self.lock.locked())
            chunks.close()

    def test_stream_batches_release_usb_before_yield_and_cancel_before_next_read(self):
        file = self.archive.file(self.target, 194, "wav")
        chunks = self.archive.chunks(file, 0, file.size)
        batch = next(chunks)
        self.assertEqual(len(batch), BLOCK_BYTES * FIRST_BATCH_BLOCKS)
        second_batch = next(chunks)
        self.assertGreater(len(second_batch), len(batch))
        self.assertLessEqual(len(second_batch), BLOCK_BYTES * BLOCKS_PER_SESSION)
        self.assertTrue(self.lock.acquire(blocking=False))
        self.lock.release()
        self.assertFalse(self.note.authenticated)
        self.assertEqual(b"".join([batch, second_batch, *chunks]), self.note.files["wav"])
        calls = [name for name, _ in self.note.calls]
        self.assertEqual(calls.count("AUTH"), calls.count("CLOSE"))
        reads = sum(c["op"] == "archive.read" for c in self.note.commands)
        self.assertLess(calls.count("AUTH"), reads)
        before = len(self.note.commands)
        cancel = lambda: len(self.note.commands) >= before + 2
        with self.assertRaises(ConnectionAbortedError):
            next(self.archive.chunks(file, 0, file.size, cancelled=cancel))
        self.assertEqual(len(self.note.commands) - before, 2)
        self.assertFalse(self.lock.locked())
        self.assertFalse(self.note.authenticated)


class BluetoothArchiveTests(unittest.TestCase):
    request = UsbArchiveTests.request
    post = UsbArchiveTests.post
    server = UsbArchiveTests.server

    def setUp(self):
        self.target = "aabbccddeeff"
        self.secret = "d" * 48
        self.serving = self.target
        self.required = True
        self.version = 2
        self.discovered_usb = None
        self.wire = ArchiveNote()
        self.requests = []
        self.inner_sessions = 0
        self.stop = threading.Event()
        self.transport = SettingsTransport(lambda: self.discovered_usb, self.fail, threading.Lock(), self.stop, True)
        self.archive = NoteArchive(self.fail, self.transport.archive_bluetooth)
        self.wire.files["wav"] = self.wire.files["wav"][:20_000]
        self.wire.files["txt"] = self.wire.files["txt"][:25_000]

        def exchange(request):
            self.requests.append(request)
            if self.required and request.get("session") != self.secret:
                return {"ok": False, "access": "locked", "errorCode": "ErrPasswordRequired"}
            op = request["op"]
            if op == "get":
                if request.get("section") == "health":
                    return {"ok": True, "health": {"archiveVersion": self.version}}
                return {"ok": True, "device": {"name": "Kubo", "language": "sk", "archiveVersion": self.version}}
            if op == "archive.list":
                return {"ok": True, "items": ["202612"], "next": None}
            raw = self.wire.files[request["kind"]]
            if op == "archive.stat":
                return {"ok": True, "size": len(raw)}
            self.assertEqual(op, "archive.read")
            size, start = request["length"], request["offset"]
            self.assertGreater(size, 0)
            self.assertLessEqual(size, BLE_BLOCK_BYTES)
            return {"ok": True, "data": base64.b64encode(raw[start:start+size]).decode()}

        @contextlib.contextmanager
        def session():
            self.inner_sessions += 1
            yield exchange

        def worker():
            while not self.stop.is_set():
                if self.transport.wants_bluetooth(self.serving):
                    self.transport.serve_bluetooth(self.serving, exchange, keep_open=True, archive_session=session)
                else:
                    self.stop.wait(.005)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.stop.set)

    def open_visit(self, *, session=True):
        settings = {"X-Pala-Settings": "1"}
        if session:
            settings["X-Pala-Note-Session"] = self.secret
        _, raw, _ = self.request("GET", API, settings)
        page = json.loads(raw)
        self.assertTrue(page["capabilities"]["archive"])
        hdr = {**settings, "X-Pala-CSRF": page["csrf"], "Origin": self.server_instance.origin,
               "Content-Type": "application/json"}
        status, raw, response = self.request("POST", API, hdr, {"op": "archive.open"})
        self.assertEqual((status, json.loads(raw)), (200, {"ok": True}))
        cookie = response["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Path=" + API, cookie)
        self.assertNotIn(self.secret, cookie)
        hdr.pop("X-Pala-Note-Session", None)
        specific = {"X-Pala-Settings": "1", "Cookie": cookie.split(";")[0],
                    "X-Pala-Archive-Transport": "BLE", "X-Pala-Archive-Target": page["targetKey"]}
        status, raw, _ = self.request("GET", API, specific)
        page = json.loads(raw)
        self.assertEqual((status, page["transport"], page["targetKey"]), (200, "BLE", specific["X-Pala-Archive-Target"]))
        return {**hdr, "X-Pala-CSRF": page["csrf"]}, specific

    def test_only_ble_version_two_can_offer_or_resume_a_full_archive(self):
        with self.server():
            hdr, visit = self.open_visit()
            _, grant = self.post(hdr, op="archive.file", id=194, kind="wav")
            self.stop.wait(.45)  # Simulate the old GATT connection ending before firmware replacement.
            self.version = 1
            status, body, _ = self.request("GET", grant["url"])
            self.assertEqual((status, json.loads(body)["errorCode"]), (409, "ErrRefreshDeviceIdentity"))
            status, body, _ = self.request("GET", API, visit)
            self.assertEqual((status, json.loads(body)["errorCode"]), (409, "ErrRefreshDeviceIdentity"))
            status, body, _ = self.request("GET", API, {"X-Pala-Settings": "1", "X-Pala-Note-Session": self.secret})
            page = json.loads(body)
            self.assertEqual(status, 200)
            self.assertNotIn("archive", page["capabilities"])
            self.assertEqual(self.post({**hdr, "X-Pala-CSRF": page["csrf"]}, op="archive.open")[0], 403)

    def test_file_grants_stay_on_ble_and_expiry_is_checked_by_native_reads(self):
        with self.server():
            hdr, visit = self.open_visit()
            self.discovered_usb = ("COM-FIXTURE", "other", TOKEN)
            self.assertEqual(self.post(hdr, op="archive.list", legacy=False, cursor=0, month="")[1]["items"], ["202612"])
            for kind in ("txt", "wav"):
                _, grant = self.post(hdr, op="archive.file", id=194, kind=kind)
                url = grant["url"]
                self.assertNotIn(self.secret, url)
                full = self.wire.files[kind]
                self.assertEqual(self.request("GET", url+"?download=1")[:2], (200, full))
                self.assertEqual(self.request("GET", url, {"Range": "bytes=900-2000"})[:2], (206, full[900:2001]))
            reads = sum(r["op"] == "archive.read" for r in self.requests)
            self.assertGreater(reads, 100)
            self.assertLess(self.inner_sessions, reads // 5)
            self.assertTrue(all(r.get("session") == self.secret for r in self.requests if r["op"].startswith("archive.")))
            self.secret = "e" * 48
            self.assertEqual(json.loads(self.request("GET", url)[1])["errorCode"], "ErrPasswordRequired")
            self.assertEqual(self.post(hdr, op="archive.file", id=194, kind="txt")[1]["errorCode"], "ErrPasswordRequired")
            self.assertEqual(json.loads(self.request("GET", API, visit)[1])["errorCode"], "ErrPasswordRequired")

    def test_archive_csrf_and_cookie_cannot_enable_general_settings_or_cross_target_reads(self):
        with self.server():
            hdr, visit = self.open_visit()
            self.assertFalse(json.loads(self.request("GET", API, {"X-Pala-Settings": "1", "Cookie": visit["Cookie"]})[1])["ok"])
            count = len(self.requests)
            for op in ("wifi.remove", "auth.policy", "pair.start", "archive.open"):
                self.assertEqual(self.post(hdr, op=op, ssid="private")[0], 403)
            for change in ({"X-Pala-Archive-Transport": "USB"}, {"X-Pala-Archive-Target": "c" * 64}, {"Cookie": ""}):
                self.assertEqual(self.request("GET", API, {**visit, **change})[0], 403)
            self.assertEqual(len(self.requests), count)
            # Even a maliciously reinserted cookie value stays bound to its original target.
            cookie_name, token = visit["Cookie"].split("=")
            altered = visit["X-Pala-Archive-Target"].replace(visit["X-Pala-Archive-Target"][0], "0", 1)
            if altered == visit["X-Pala-Archive-Target"]:
                altered = "1" + altered[1:]
            forged = cookie_name.replace(visit["X-Pala-Archive-Target"], altered) + "=" + token
            self.assertEqual(self.request("GET", API, {**visit, "X-Pala-Archive-Target": altered, "Cookie": forged})[0], 403)
            self.assertEqual(len(self.requests), count)

    def test_dedicated_link_continues_across_elapsed_windows_and_opportunistic_link_yields(self):
        for dedicated, expected in ((True, 3), (False, 1)):
            now = 0
            sessions = []
            replies = []
            stop = threading.Event()
            transport = SettingsTransport(self.fail, self.fail, threading.Lock(), stop, True)

            @contextlib.contextmanager
            def session():
                sessions.append(True)
                yield lambda payload: {"ok": True, "health": {"archiveVersion": 2}}

            def read(exchange):
                nonlocal now
                self.assertTrue(exchange({"op": "archive.stat", "id": 194, "kind": "txt"})["ok"])
                replies.append(True)
                now += 45
                if len(replies) == 3:
                    stop.set()
                else:
                    transport.bluetooth.put_nowait(BluetoothRequest(
                        {"op": "archive.batch", "_target": self.target}, archive_work=read))
                return b"one batch"

            transport.bluetooth.put_nowait(BluetoothRequest({"op": "archive.batch", "_target": self.target}, archive_work=read))
            with patch("note_transport.time") as clock:
                clock.monotonic.side_effect = lambda: now
                self.assertTrue(transport.serve_bluetooth(self.target, self.fail, keep_open=dedicated, archive_session=session))
            self.assertEqual(len(replies), expected)
            self.assertEqual(len(sessions), 1)

    def test_ble_password_disabled_and_bound_request_cancellation(self):
        self.required = False
        with self.server():
            hdr, _ = self.open_visit(session=False)
            self.assertTrue(self.post(hdr, op="archive.file", id=194, kind="txt")[1]["ok"])
        self.assertFalse(any("session" in r for r in self.requests))
        self.serving = "another"
        # Wait for the worker for the former peer to release its dedicated session.
        self.stop.wait(.45)
        cancelled = threading.Event()
        timer = threading.Timer(.15, cancelled.set)
        timer.start()
        try:
            with self.assertRaises(SettingsError):
                self.transport.archive_bluetooth(self.target, cancelled.is_set, self.fail)
        finally:
            timer.cancel()
        self.assertTrue(self.transport.bluetooth.empty())
