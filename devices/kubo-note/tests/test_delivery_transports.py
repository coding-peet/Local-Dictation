"""Regression cases for recorder delivery across USB, BLE and Wi-Fi."""
import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
import recording_parts
import usb_sync
from bridge import Handler


class DeliveryTransportTests(unittest.TestCase):
    def test_result_readiness_tracks_durable_audio_for_only_the_paired_note(self):
        import zlib
        from test_long_recording import wav
        handler = Handler.__new__(Handler)
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            store = recording_parts.SegmentedTranscription(state)
            bridge = Mock(state=state, recording_parts=store, config={
                "token": "main", "device_tokens": {"note": "first", "other": "second"},
            })
            handler.server = SimpleNamespace(bridge=bridge)
            handler.path = "/pala/ready"
            handler.send_json = Mock()
            def poll(token="first"):
                handler.headers = {"Authorization": "Bearer " + token, "X-Pala-Result": "42",
                                   "X-Pala-Intake": "1"}
                handler.do_GET()
                return handler.send_json.call_args.args[0]
            pcm = b"xx" * 512
            self.assertEqual(poll(), 404)
            self.assertFalse(store.database.exists())
            self.assertFalse(store.intake.exists())
            store.enqueue("note", 42, 0, 1, zlib.crc32(pcm), wav(pcm))
            self.assertEqual(poll("second"), 404)
            self.assertEqual(poll(), 200)
            self.assertTrue(store.process_next(lambda _: {"text": "fixture"}))
            self.assertEqual(poll(), 200)
            bridge.local_transcription_status.assert_not_called()

    def test_delivery_readiness_does_not_depend_on_asr(self):
        handler = Handler.__new__(Handler)
        with tempfile.TemporaryDirectory() as folder:
            handler.server = Mock(bridge=Mock(state=Path(folder), config={
                "token": "dummy-main", "device_tokens": {"note": "dummy-peer"},
            }))
            handler.path = "/pala/ready"
            handler.headers = {"Authorization": "Bearer dummy-peer", "X-Pala-Delivery": "1"}
            handler.send_json = Mock()
            handler.server.bridge.local_transcription_status.return_value = 503
            with patch("bridge.processing_config", return_value={"processing_mode": "kubo"}):
                handler.do_GET()
            handler.server.bridge.local_transcription_status.assert_not_called()
            self.assertEqual(handler.send_json.call_args.args[0], 200)

    def test_workspace_readiness_requires_matching_paired_device_and_recording(self):
        handler = Handler.__new__(Handler)
        binding = dict(note_id="chosen", first_note=50, list_id="g", title="General",
                       account_list_id="a", account_list_title="Account")
        config = {"token": "shared", "device_tokens": {"chosen": "first", "other": "second"}}
        with tempfile.TemporaryDirectory() as folder, patch(
                "bridge.processing_config", return_value={"processing_mode": "kubo", "workspace_tasks_delivery": binding}):
            handler.server = Mock(bridge=Mock(state=Path(folder), config=config))
            handler.path = "/pala/ready"
            for token, note, expected in (("second", "50", False), ("first", "49", False), ("first", "50", True)):
                with self.subTest(token=token, note=note):
                    handler.send_json = Mock()
                    handler.headers = {"Authorization": "Bearer " + token, "X-Pala-Delivery": "1", "X-Pala-Note": note}
                    handler.do_GET()
                    status, payload = handler.send_json.call_args.args
                    self.assertEqual(status, 200 if expected else 409)
                    self.assertEqual(payload["ready"], expected)
            handler.server.bridge.local_transcription_status.assert_not_called()

    def test_bad_recording_does_not_starve_next_item(self):
        polls = []

        def exchange(_, cmd, **kwargs):
            if cmd.startswith("WORK-NEXT "):
                cursor = int(cmd.split()[1])
                polls.append(cursor)
                return {0: ["WORK","101","AUDIO"], 101: ["WORK","102","TEXT"], 102: ["EMPTY"]}[cursor]
            if cmd == "SELECT 101":
                raise usb_sync.UsbSyncError("bad fixture", diagnostic=usb_sync.UsbFailure(
                    "firmware", Command="SELECT", FirmwareCode="NOTE"))
            raise AssertionError(cmd)

        from pala_google import DestinationUnavailable
        bridge = Mock(config={})
        with patch.object(usb_sync, "_exchange", side_effect=exchange), \
             patch.object(usb_sync, "_export_transcript", return_value=(b"later", None)) as exported, \
             patch("recorder_delivery.prepare_delivery", side_effect=DestinationUnavailable("fixture")):
            link = SimpleNamespace()
            usb_sync._drain_recorder_work(link, "token", bridge, "unit", threading.Event(), None)
        self.assertEqual(polls, [0, 101, 102])
        self.assertEqual(exported.call_args.args[1], 102)

    def test_usb_reads_corrupt_wav_then_proceeds_to_next_transcript(self):
        from pala_google import DestinationUnavailable
        from test_usb_sync import FakePala, PREFIX, TOKEN

        class Peer(FakePala):
            def write(self, raw):
                command, *args = raw[len(PREFIX):].decode().strip().split()
                if command == "WORK-NEXT":
                    self.reply({"0": "WORK 41 AUDIO", "41": "WORK 42 TEXT", "42": "EMPTY"}[args[0]])
                elif command == "SELECT":
                    self.reply("NOTE 41 100")
                else:
                    return super().write(raw)
                return len(raw)

        peer = Peer()
        peer.audio = b"x" * 100
        bridge = Mock(config={})
        with patch("recorder_delivery.prepare_delivery", side_effect=DestinationUnavailable("fixture")) as prepare:
            usb_sync._drain_recorder_work(peer, TOKEN, bridge, "unit", threading.Event(), None)
        self.assertEqual(sum(int(args[1]) for cmd, args in peer.calls if cmd == "READ"), 100)
        self.assertEqual(prepare.call_args.args[3], 42)
        bridge.replay_transcription.assert_not_called()

    def test_http_and_segment_intake_classify_bad_wav_as_invalid_input(self):
        from bridge import Bridge

        with tempfile.TemporaryDirectory() as folder:
            bridge = Bridge(Path(folder), {})
            for audio in (b"x" * 100, b"RIFF"):
                with self.subTest(audio=audio[:4]):
                    with self.assertRaises(ValueError):
                        bridge.intake_segment("fixture", 101, 0, 1, 1, audio)
                    body = b'--p\r\nfilename="note.wav"\r\n\r\n' + audio + b'\r\n--p--\r\n'
                    with self.assertRaises(ValueError):
                        bridge.transcribe(body, "multipart/form-data; boundary=p")

    def test_transient_database_error_keeps_watcher_running(self):
        port = SimpleNamespace(vid=0x303a, pid=0x1001, device="fixture", serial_number="unit")
        stop = Mock()
        stop.is_set.side_effect = lambda: drain.call_count == 2
        drain = Mock(side_effect=[sqlite3.OperationalError("database is locked"), True])
        errors = Mock()
        usb_sync.watch_paired(lambda: [port], {"unit": "token"}, lambda: True, drain, stop, errors)
        self.assertEqual(drain.call_count, 2)
        errors.assert_called_once()

    def test_legacy_long_receipt_is_resolved_without_losing_final_action(self):
        device, note = "unit", 123
        name = f"{hashlib.sha256(device.encode()).hexdigest()[:16]}-{note}.txt"
        text = "Introduction. " * 550 + "IMPORTANT FINAL ACTION"
        compact = text[:1400].rstrip() + (
            f"\n\n[Full transcript: Web Companion, recording #{note}. Bridge: recording-transcripts/{name}]")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / "recording-transcripts"
            directory.mkdir()
            path = directory / name
            path.write_text(text, encoding="utf-8")
            self.assertEqual(recording_parts.delivery_text(root, device, note, compact), text)
            path.write_text("different", encoding="utf-8")
            with self.assertRaises(ValueError):
                recording_parts.delivery_text(root, device, note, compact)
            path.write_text(text + "x" * 32000, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exceeds"):
                recording_parts.delivery_text(root, device, note, compact)
            path.unlink()
            with self.assertRaises(ValueError):
                recording_parts.delivery_text(root, device, note, compact)


if __name__ == "__main__":
    unittest.main()
