import asyncio
import hashlib
import sys
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from bluetooth_sync import BleLink
from bridge import Bridge
from pala_google import DestinationUnavailable
from recording_parts import pack_wav
from test_bluetooth_sync import GattPeer
from test_usb_sync import FakePala, PREFIX, TOKEN
import usb_sync


class IntakeNote(FakePala):
    read_chunk = 768

    def __init__(self):
        super().__init__()
        self.parts = [pack_wav(b"\x01\x02" * 32000), pack_wav(b"\x03\x04" * 64)]
        self.crcs = [zlib.crc32(part[44:]) for part in self.parts]
        self.processing = False
        self.disconnect_once = True
        self.downloads = [0, 0]
        self.pieces = []
        self.commits = 0

    def write(self, raw):
        cmd, *args = raw[len(PREFIX):].decode().strip().split()
        if cmd == "WORK-PROTOCOL":
            self.reply("WORK3" if args == ["INTAKE"] else "WORK2")
        elif cmd == "WORK-NEXT":
            self.reply("WORK 42 AUDIO" if int(args[0]) < 42 else "EMPTY RECHECK")
        elif cmd == "WORK-PLAN":
            self.reply("PLAN -")
        elif cmd == "SELECT":
            self.index = -1
            self.pieces = []
            state = "PROCESSING" if self.processing else "NEW"
            self.reply(f"INTAKE 42 2 {self.crcs[-1]} {state}")
        elif cmd == "PART":
            self.index += 1
            assert args == [str(self.index)]
            self.audio = self.parts[self.index]
            self.reply(f"PART {self.index} {len(self.audio)} {self.crcs[self.index]}")
        elif cmd in ("PART-CACHED", "PART-ACCEPTED"):
            assert args == [str(self.index), str(self.crcs[self.index])]
            if cmd == "PART-ACCEPTED":
                if self.index == 0 and self.disconnect_once:
                    self.disconnect_once = False
                    raise OSError("first part durable, receipt lost")
                self.processing = self.index + 1 == len(self.parts)
            self.reply("OK")
        elif cmd == "NO-SPEECH":
            assert args == [str(len(self.parts) - 1), str(self.crcs[-1])]
            self.processing = False
            self.reply("OK")
        elif cmd == "AUDIO":
            self.reply("ERROR COMMAND")
        elif cmd == "PIECE":
            self.text.clear()
            self.expected_hash = args[1]
            self.reply("OK")
        elif cmd == "PIECE-END":
            assert hashlib.sha256(self.text).hexdigest() == self.expected_hash
            self.pieces.append(bytes(self.text).decode())
            self.text.clear()
            self.reply("OK")
        else:
            if cmd == "READ":
                self.downloads[self.index] += int(args[1])
            if cmd == "COMMIT":
                self.commits += 1
                self.saved_text = bytes(self.text)
            return super().write(raw)
        return len(raw)


class AsyncIntakeTest(unittest.IsolatedAsyncioTestCase):
    async def test_paired_usb_interruption_ble_handoff_and_later_piece_retrieval(self):
        note = IntakeNote()
        stop = threading.Event()
        with tempfile.TemporaryDirectory() as folder, patch.object(Bridge, "_start_recording_worker"), \
                patch("recording_parts.PART_BYTES", 64000), \
                patch("recorder_delivery.prepare_delivery", side_effect=DestinationUnavailable()):
            def bridge():
                server = Bridge(Path(folder), {"processing_mode": "transcribe"})
                server.local_transcription_ready = lambda: False
                return server

            def usb():
                return usb_sync._drain_link(note, TOKEN, bridge(), stop, device="test-note")

            async def ble():
                def exchange(frame):
                    note.write(frame)
                    note.read_until()
                    return note.read_until()
                peer = GattPeer(TOKEN, bytes(range(16)), mtu=247, command=exchange)
                link = BleLink(peer, asyncio.get_running_loop())
                await link.initialize(TOKEN)
                return await asyncio.to_thread(usb_sync.drain_bluetooth_backlog, link, TOKEN, bridge(), "test-note", stop)

            with self.assertRaises(OSError):
                await asyncio.to_thread(usb)
            self.assertFalse(note.processing)
            self.assertEqual(note.downloads, [len(note.parts[0]), 0])
            await ble()
            self.assertTrue(note.processing)
            counts = [len(part) for part in note.parts]
            self.assertEqual(note.downloads, counts)
            await asyncio.to_thread(usb)
            self.assertEqual((note.downloads, note.commits, note.pieces), (counts, 0, []))
            self.assertIsNone(bridge().segment_status("different-note", 42, 0, 2, note.crcs[0]))
            words = iter(["prvá", "druhá"])
            store = bridge().recording_parts
            while store.process_next(lambda _: {"text": next(words)}):
                pass
            await ble()
            self.assertEqual(note.downloads, counts)
            self.assertEqual(note.pieces, ["prvá", "druhá"])
            self.assertEqual(note.saved_text.decode(), "prvá druhá")
            self.assertEqual(note.commits, 1)

    async def test_accepted_by_another_bridge_avoids_usb_and_ble_audio_reads(self):
        note = IntakeNote()
        note.processing = True
        with tempfile.TemporaryDirectory() as folder, patch.object(Bridge, "_start_recording_worker"):
            other = Bridge(Path(folder), {})
            before = note.downloads.copy()
            await asyncio.to_thread(usb_sync._drain_link, note, TOKEN, other, threading.Event(), device="test-note")

            def exchange(frame):
                note.write(frame)
                note.read_until()
                return note.read_until()

            peer = GattPeer(TOKEN, bytes(range(16)), command=exchange)
            link = BleLink(peer, asyncio.get_running_loop())
            await link.initialize(TOKEN)
            await asyncio.to_thread(usb_sync.drain_bluetooth_backlog, link, TOKEN, other, "test-note", threading.Event())
            self.assertEqual(note.downloads, before)
            self.assertTrue(note.processing)
            self.assertEqual(note.commits, 0)

    async def test_empty_final_receipt_ends_processing_without_committing_or_dispatching(self):
        note = IntakeNote()
        note.processing = True
        note.disconnect_once = False
        with tempfile.TemporaryDirectory() as folder, patch("recording_parts.PART_BYTES", 64000), \
                patch("recorder_delivery.prepare_delivery") as delivery:
            bridge = Bridge(Path(folder), {})
            bridge.local_transcription_ready = lambda: False
            for index, audio in enumerate(note.parts):
                bridge.recording_parts.receive("test-note", 42, index, 2, note.crcs[index], audio,
                                               lambda _: {"text": ""})
            await asyncio.to_thread(usb_sync._drain_link, note, TOKEN, bridge, threading.Event(), device="test-note")
            self.assertFalse(note.processing)
            self.assertEqual(note.commits, 0)
            self.assertEqual(note.downloads, [0, 0])
            delivery.assert_not_called()

    def test_ble_recording_survives_short_usb_lock_contention(self):
        import json

        stop = threading.Event()
        link = FakePala()

        def run_ble(_tokens, _stop, drain, _error, *, pairing_lock, **_options):
            # USB owns the shared transport lock when the paired BLE link is ready.
            pairing_lock.acquire()
            release = threading.Timer(0.08, pairing_lock.release)
            release.start()
            try:
                drain(link, "fixture-note", TOKEN, False)
            finally:
                release.join()
            self.assertFalse(pairing_lock.locked())

        def drain_once(*_args):
            stop.set()

        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "config.json").write_text(json.dumps({"device_tokens": {"fixture-note": TOKEN}}))
            with (patch("pair.STATE", Path(folder)),
                  patch("bridge.managed_stop_event", return_value=stop),
                  patch.object(Bridge, "_start_recording_worker"),
                  patch.object(usb_sync, "drain_bluetooth_backlog", side_effect=drain_once) as drain,
                  patch("bluetooth_sync.start_bluetooth_watcher", side_effect=run_ble),
                  patch.object(usb_sync, "watch_paired"),
                  patch.object(sys, "platform", "win32"),
                  patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                  patch.dict("os.environ", PALA_NOTE_SETTINGS_OWNER="")):
                usb_sync.main()
            drain.assert_called_once()
            self.assertIs(drain.call_args.args[0], link)

    def test_managed_usb_watcher_accepts_recording_while_recognizer_is_busy(self):
        from contextlib import nullcontext
        from unittest.mock import Mock

        note = IntakeNote()
        note.disconnect_once = False
        stop = threading.Event()
        identity = "70041dd816a8"
        enrollments = Mock()
        enrollments.tokens.return_value = {identity: TOKEN}
        enrollments.devices.return_value = {identity: {"id": "test-bridge", "token": TOKEN}}

        def watch(_ports, tokens, ready, synchronize, *_args, **_options):
            self.assertTrue(ready())
            self.assertEqual(tokens(), {identity: TOKEN})
            self.assertTrue(synchronize("COM-test", TOKEN))
            stop.set()

        with (tempfile.TemporaryDirectory() as folder,
                patch("pair.STATE", Path(folder)),
                patch("note_settings.EnrollmentStore", return_value=enrollments),
                patch("bridge.managed_stop_event", return_value=stop),
                patch.object(Bridge, "local_transcription_ready", return_value=False),
                patch.object(Bridge, "_start_recording_worker"),
                patch("bluetooth_sync.start_bluetooth_watcher"),
                patch.object(usb_sync, "watch_paired", side_effect=watch),
                patch.object(usb_sync, "_open_link", return_value=nullcontext(note)),
                patch("recording_parts.PART_BYTES", 64000),
                patch.object(sys, "argv", ["usb_sync.py", "--watch", "--managed"]),
                patch.dict("os.environ", PALA_NOTE_SETTINGS_OWNER=""),
        ):
            usb_sync.main()
        self.assertTrue(note.processing)
        self.assertEqual(note.downloads, [len(part) for part in note.parts])
        self.assertEqual(note.commits, 0)
