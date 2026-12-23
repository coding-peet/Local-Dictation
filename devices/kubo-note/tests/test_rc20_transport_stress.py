"""RC20 PC stress run with the real Bridge and no sockets, radios or accounts.

Only the Note, ASR output, provider and background scheduling are simulated.
Exercise 90 normal recordings and 10 offline recordings across Bridge restarts.
"""
import asyncio
from contextlib import closing, redirect_stderr, redirect_stdout
import hashlib
from http.client import HTTPResponse
import io
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from bluetooth_sync import BleLink
from bridge import Bridge, Handler
from pala_google import DeliveryQueue
from recording_parts import pack_wav
from test_bluetooth_sync import GattPeer
from test_usb_sync import FakePala, PREFIX, TOKEN
import usb_sync


DEVICE = "0123456789ab"
TARGET = {"id": "test-list", "title": "General"}
CONFIG = {"device_tokens": {DEVICE: TOKEN}, "processing_mode": "kubo",
          "google_routes": {"general": TARGET}}


class Recording(FakePala):
    """One queued recording on a synthetic paired WORK4 Note."""

    def __init__(self, number):
        super().__init__()
        self.number = number
        pcm = struct.pack("<I", number) * (512 + number % 128)
        self.audio = pack_wav(pcm)
        self.crc = zlib.crc32(pcm)
        self.digest = hashlib.sha256(pcm).hexdigest()
        self.transcript = f"Skúšobný záznam {number}"
        self.processing = False
        self.saved_text = b""
        self.plan = ""
        self.claim = ""
        self.done = False
        self.disconnect = None
        self.downloaded = 0

    def write(self, raw):
        self.assert_frame(raw)
        cmd, *args = raw[len(PREFIX):].decode().strip().split()
        if cmd == self.disconnect:
            self.disconnect = None
            raise ConnectionResetError(f"offline before {cmd}")

        number = str(self.number)
        if cmd == "WORK-PROTOCOL":
            self.reply("WORK4" if args == ["INTAKE", "OWNER"] else "WORK3")
        elif cmd == "WORK-PREFERRED":
            self.reply("EMPTY")
        elif cmd == "WORK-NEXT":
            kind = "TEXT" if self.saved_text else "AUDIO"
            self.reply(f"WORK {number} {kind}" if int(args[0]) < self.number and not self.done else "EMPTY")
        elif cmd == "SELECT":
            assert args == [number]
            state = "PROCESSING" if self.processing else "NEW"
            self.reply(f"INTAKE {number} 1 {self.crc} {state}")
        elif cmd == "PART":
            assert args == ["0"]
            self.reply(f"PART 0 {len(self.audio)} {self.crc}")
        elif cmd in ("PART-CACHED", "PART-ACCEPTED"):
            assert args == ["0", str(self.crc)]
            if cmd == "PART-ACCEPTED":
                self.processing = True
            self.reply("OK")
        elif cmd == "PIECE":
            self.expected_size, self.expected_hash = int(args[0]), args[1]
            self.reply("OK")
        elif cmd in ("PIECE-END", "COMMIT"):
            assert len(self.text) == self.expected_size
            assert hashlib.sha256(self.text).hexdigest() == self.expected_hash
            assert self.text.decode() == self.transcript
            if cmd == "COMMIT":
                assert not self.saved_text
                self.saved_text = bytes(self.text)
                self.reply(f"SAVED {number}")
            else:
                self.reply("OK")
            self.text.clear()
        elif cmd == "EXPORT":
            assert args == [number]
            self.reply(f"TRANSCRIPT {number} {len(self.saved_text)} {self.captured}")
        elif cmd == "WORK-PLAN":
            assert args[0] == number
            if len(args) == 2:
                assert not self.plan
                self.plan = args[1]
            self.reply(f"PLAN {self.plan or '-'}")
        elif cmd == "WORK-CLAIM":
            assert args[0] == number and len(args[1]) == 97
            self.claim = args[1]
            self.reply("CLAIMED")
        elif cmd == "WORK-DONE":
            assert args == [number, self.claim.split(".")[0]]
            self.done = True
            self.reply(f"DELIVERED {number}")
        else:
            if cmd == "READ":
                self.downloaded += int(args[1])
            return super().write(raw)
        return len(raw)


async def bluetooth(note, bridge):
    def exchange(frame):
        if frame == PREFIX + b"AUDIO\n":
            return PREFIX + b"AUDIO 480\n"
        if frame.startswith(b"\x03"):
            offset, size = struct.unpack("!IH", frame[1:])
            assert offset == note.downloaded
            block = peer.frames.seal(frame[1:5] + note.audio[offset:offset + size])
            note.downloaded += size
            for start in range(0, len(block), 243):
                peer.notify(None, b"\x02" + block[start:start + 243])
            return None
        assert not frame.startswith(PREFIX + b"READ ")
        note.write(frame)
        note.read_until()  # skip the fixture's debug log line
        return note.read_until()

    peer = GattPeer(TOKEN, bytes(range(16)), mtu=247, command=exchange)
    link = BleLink(peer, asyncio.get_running_loop())
    await link.initialize(TOKEN)
    await asyncio.to_thread(usb_sync.drain_bluetooth_backlog, link, TOKEN, bridge, DEVICE, threading.Event())


def usb(note, bridge):
    usb_sync._drain_link(note, TOKEN, bridge, threading.Event(), device=DEVICE)


def post(bridge, route, body):
    """Run an HTTP exchange through the real request parser and paired Handler in memory."""
    if isinstance(body, bytes):
        content_type = "multipart/form-data; boundary=rc20"
    else:
        body = json.dumps(body).encode()
        content_type = "application/json"
    request = (f"POST /pala/{route} HTTP/1.0\r\nAuthorization: Bearer {TOKEN}\r\n"
               f"Content-Type: {content_type}\r\nContent-Length: {len(body)}\r\n\r\n").encode()
    output = io.BytesIO()
    stream = SimpleNamespace(makefile=lambda *_: io.BytesIO(request + body),
                             sendall=output.write, settimeout=lambda _: None)
    Handler(stream, ("127.0.0.1", 0), SimpleNamespace(bridge=bridge))
    response = HTTPResponse(SimpleNamespace(makefile=lambda *_: io.BytesIO(output.getvalue())))
    response.begin()
    if response.status != 200:
        raise AssertionError((route, response.status))
    return json.loads(response.read())


def tasks_api(writes, *, outage=None):
    """Only replace the provider. Each execute creates a new task, even for duplicates."""
    api = Mock()

    def get_list(tasklist):
        if tasklist == "@default":
            return {"id": "test-account"}
        if outage == "before-insert":
            raise ConnectionError("offline during list verification")
        return TARGET

    def read(task):
        if outage == "readback":
            raise TimeoutError("known task ID, readback offline")
        return writes[int(task)][1]

    api.tasklists.return_value.get.side_effect = lambda tasklist: Mock(execute=lambda: get_list(tasklist))

    def insert(tasklist, body):
        def execute():
            task = {"id": str(len(writes)), **body}
            writes.append((tasklist, task))
            if outage == "lost-id":
                raise TimeoutError("provider committed but its response was lost")
            return task
        return SimpleNamespace(execute=execute)

    api.tasks.return_value.insert.side_effect = insert
    api.tasks.return_value.get.side_effect = lambda tasklist, task: Mock(execute=lambda: read(task))
    return api


class ProviderOutageTest(unittest.TestCase):
    def test_provider_recovery_after_bridge_restart_never_repeats_a_create(self):
        api = self.enterContext(patch("recorder_delivery._api"))
        self.enterContext(patch("bridge.codex", side_effect=AssertionError("Unexpected model request")))
        self.enterContext(patch.object(Handler, "log_request"))
        self.enterContext(redirect_stderr(io.StringIO()))
        for outage in ("before-insert", "readback", "lost-id"):
            with self.subTest(outage=outage), tempfile.TemporaryDirectory() as folder:
                state = Path(folder)
                writes = []
                queue = DeliveryQueue(state)
                bridge = Bridge(state, CONFIG)
                note = Recording(1073806100)
                doc = {"note": note.number, "text": note.transcript, "captured": note.captured,
                       "plan": "", "ownerProtocol": True, "reasonCodes": True}
                api.return_value.__enter__.return_value = tasks_api(writes)
                plan = post(bridge, "recorder-plan", doc)
                doc["plan"] = plan["plan"]
                apply = {**doc, **plan, "mode": "write"}

                # The Note already holds the plan and grant when connectivity fails.
                api.return_value.__enter__.return_value = tasks_api(writes, outage=outage)
                result = post(bridge, "recorder-apply", apply)
                self.assertFalse(result["confirmed"])
                self.assertEqual(result["reason"], "provider_unavailable" if outage == "before-insert"
                                 else "receipt_pending")
                self.assertEqual(len(writes), 0 if outage == "before-insert" else 1)
                with queue.database() as db:
                    self.assertEqual(db.execute("SELECT note FROM recorder_deliveries").fetchall(), [])

                # Only provider state and the Bridge's durable journals survive.
                api.return_value.__enter__.return_value = tasks_api(writes)
                bridge = Bridge(state, CONFIG)
                self.assertEqual(post(bridge, "recorder-plan", doc), plan)
                # The same owner may request write again. A missing provider ID must
                # stay pending, even if an identical task now exists at the provider.
                confirmed = outage != "lost-id"
                for mode in ("write", "reconcile", "write"):
                    result = post(bridge, "recorder-apply", {**apply, "mode": mode})
                    self.assertEqual(result["digest"], plan["digest"])
                    self.assertEqual(result["confirmed"], confirmed)
                    if not confirmed:
                        self.assertEqual(result["reason"], "receipt_pending")
                self.assertEqual(writes, [(TARGET["id"], {"id": "0", "title": note.transcript})])
                with queue.database() as db:
                    self.assertEqual(db.execute("SELECT device,note FROM recorder_deliveries").fetchall(),
                                     [(DEVICE, note.number)] if confirmed else [])


def intake_http(note, bridge, index=0, count=1):
    body = (b'--rc20\r\nContent-Disposition: form-data; name="pala_part"\r\n\r\n'
            + f"{note.number} {index} {count} {note.crc}\r\n".encode()
            + b'--rc20\r\nContent-Disposition: form-data; name="file"; filename="note.wav"\r\n'
            + b"Content-Type: audio/wav\r\n\r\n" + note.audio + b"\r\n--rc20--\r\n")
    return post(bridge, "recording-part-intake", body)


class TransportFixture(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.writes = []
        api = self.enterContext(patch("recorder_delivery._api"))
        api.return_value.__enter__.return_value = tasks_api(self.writes)
        self.enterContext(patch("bridge.codex", side_effect=AssertionError("Unexpected model request")))
        self.enterContext(patch.object(Handler, "log_request"))
        self.start_worker = self.enterContext(patch.object(Bridge, "_start_recording_worker"))
        self.enterContext(redirect_stdout(io.StringIO()))

    def apply_wifi(self, note, bridge):
        doc = {"note": note.number, "text": note.saved_text.decode(), "captured": note.captured,
               "plan": note.plan, "ownerProtocol": True, "reasonCodes": True}
        plan = post(bridge, "recorder-plan", doc)
        if note.claim:
            self.assertEqual(plan["plan"], note.plan)
            self.assertEqual(plan["digest"] + "." + plan["owner"], note.claim)
        else:
            note.plan = plan["plan"]
            note.claim = plan["digest"] + "." + plan["owner"]
        result = post(bridge, "recorder-apply", {**doc, **plan, "mode": "write"})
        self.assertEqual(result, {"confirmed": True, "digest": plan["digest"]})
        note.done = result["confirmed"]


class TransportStressTest(TransportFixture):
    def test_30_usb_30_ble_30_wifi_10_offline_retries(self):
        asyncio.run(self.exercise(self.state, self.writes))

    async def exercise(self, state, writes):
        notes = [Recording(1073806000 + i) for i in range(100)]
        serial, ble, wifi, offline = notes[:30], notes[30:60], notes[60:90], notes[90:]
        bridge = Bridge(state, CONFIG)
        for note in serial:
            usb(note, bridge)
        for note in ble:
            await bluetooth(note, bridge)
        for note in wifi:
            self.assertEqual(intake_http(note, bridge),
                             {"pending": True, "part": 0, "count": 1, "crc": note.crc})
        for note in offline:
            # First reconnect fails before any audio can reach the Bridge.
            note.disconnect = "READ"
            with self.assertRaisesRegex(ConnectionResetError, "before READ"):
                usb(note, bridge)
            self.assertIsNone(bridge.segment_status(DEVICE, note.number, 0, 1, note.crc))
            self.assertEqual(note.downloaded, 0)
            # On retry the audio arrives, but the receipt does not.
            note.disconnect = "PART-ACCEPTED"
            with self.assertRaisesRegex(ConnectionResetError, "PART-ACCEPTED"):
                usb(note, bridge)
            self.assertFalse(note.processing)

        # Re-open the durable backlog before ASR. Lost receipts must not trigger new downloads.
        bridge = Bridge(state, CONFIG)
        for note in offline:
            await bluetooth(note, bridge)
            self.assertTrue(note.processing)
        self.assertEqual(writes, [])
        store = bridge.recording_parts
        with closing(sqlite3.connect(store.intake)) as db:
            self.assertCountEqual(
                db.execute("SELECT device,note,crc,digest,audio FROM pending"),
                [(DEVICE, n.number, n.crc, n.digest, n.audio) for n in notes])

        # Replace ASR with a deterministic lookup keyed by the entire WAV, never by order.
        remaining = {n.audio: n.transcript for n in notes}
        while store.process_next(lambda audio: {"text": remaining.pop(audio)}):
            pass
        self.assertFalse(remaining)
        self.assertFalse(store.has_pending())
        with closing(sqlite3.connect(store.database)) as db:
            self.assertCountEqual(
                db.execute("SELECT device,note,crc,digest,text FROM parts"),
                [(DEVICE, n.number, n.crc, n.digest, n.transcript) for n in notes])

        bridge = Bridge(state, CONFIG)
        for note in serial:
            usb(note, bridge)
        for note in ble:
            await bluetooth(note, bridge)
        for note in wifi:
            receipt = post(bridge, "recording-part-status", {
                "note": note.number, "crc": note.crc, "part": 0, "count": 1, "deferred": True})
            self.assertEqual((receipt["crc"], receipt["piece"], receipt["text"]),
                             (note.crc, note.transcript, note.transcript))
            note.saved_text = receipt["text"].encode()
            self.apply_wifi(note, bridge)
        for note in offline:
            # Lose the final receipt after the provider write. Reconnect over a different link.
            note.disconnect = "WORK-DONE"
            with self.assertRaisesRegex(ConnectionResetError, "WORK-DONE"):
                usb(note, bridge)
            self.assertFalse(note.done)
            self.assertTrue(note.claim)
        self.assertEqual(len(writes), 100)
        bridge = Bridge(state, CONFIG)
        for note in offline:
            self.apply_wifi(note, bridge)
        for note in serial + ble + offline:
            self.assertEqual(note.downloaded, len(note.audio), note.number)
        for note in notes:
            self.assertTrue(note.done, note.number)
            self.assertEqual(note.saved_text.decode(), note.transcript)
        self.assertCountEqual([(target, row["title"]) for target, row in writes],
                              [(TARGET["id"], n.transcript) for n in notes])
        with closing(sqlite3.connect(state / "purchase-receipts.sqlite")) as db:
            self.assertCountEqual(db.execute("SELECT device,note,digest,owner FROM recorder_attempts"),
                                  [(DEVICE, n.number, *n.claim.split(".")) for n in notes])
        with closing(sqlite3.connect(state / "google-delivery.sqlite")) as db:
            self.assertCountEqual(db.execute("SELECT device,note FROM recorder_deliveries"),
                                  [(DEVICE, n.number) for n in notes])


if __name__ == "__main__":
    unittest.main()
