"""RC22 recovery using synthetic audio and in-process USB, BLE and HTTP peers."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest
from unittest.mock import patch
import zlib

from test_rc20_transport_stress import (
    Bridge, CONFIG, DEVICE, Recording, TARGET, TransportFixture, bluetooth, intake_http,
    pack_wav, post, usb,
)


class RecordingRecoveryTest(TransportFixture):
    def test_ten_asr_outages_cross_transport_replay_and_post_commit_restart(self):
        asyncio.run(self.exercise_outages())

    async def exercise_outages(self):
        clock = self.enterContext(patch("recording_parts.time"))
        clock.time.return_value = 1000
        notes = [Recording(1073822000 + i) for i in range(10)]
        bridge = Bridge(self.state, CONFIG)
        for i, note in enumerate(notes):
            if i % 2:
                await bluetooth(note, bridge)
            else:
                usb(note, bridge)
            self.assertTrue(note.processing)

        # A retry over HTTP during backoff must neither lose PCM nor reset the timer.
        store = bridge.recording_parts
        for note in notes:
            def unavailable(audio):
                self.assertEqual(audio, note.audio)
                raise TimeoutError("ASR offline")

            with self.assertRaisesRegex(TimeoutError, "ASR offline"):
                store.process_next(unavailable)
            self.assertEqual(intake_http(note, bridge),
                             {"pending": True, "part": 0, "count": 1, "crc": note.crc})
        with self.assertRaisesRegex(ValueError, "changed"):
            bridge.intake_segment(DEVICE, notes[0].number, 0, 1, notes[1].crc, notes[1].audio)
        clock.time.return_value += 29
        self.start_worker.reset_mock()
        bridge = Bridge(self.state, CONFIG)
        self.start_worker.assert_called_once()
        store = bridge.recording_parts
        self.assertFalse(store.process_next(self.fail))
        self.assertEqual(self.writes, [])

        # A fresh recording still progresses while the earlier notes await retry.
        fresh = Recording(1073822010)
        self.assertTrue(intake_http(fresh, bridge)["pending"])
        remaining = {n.audio: n.transcript for n in [*notes, fresh]}

        def recognize(audio, **kwargs):
            return {"text": remaining.pop(audio)}

        self.assertTrue(store.process_next(recognize))
        fresh.saved_text = intake_http(fresh, bridge)["text"].encode()
        self.assertEqual(fresh.saved_text, fresh.transcript.encode())
        clock.time.return_value += 1

        # Interrupt between the two SQLite commits. The saved receipt must prevent
        # a second recognition even though the intake row survived the interruption.
        receive = store.receive

        def interrupted(*args):
            receive(*args)
            raise SystemExit("restart after ASR commit")

        with patch.object(store, "receive", interrupted), self.assertRaisesRegex(SystemExit, "ASR commit"):
            store.process_next(recognize)
        self.assertEqual(len(remaining), len(notes) - 1)
        self.assertTrue(store.has_pending())
        bridge = Bridge(self.state, CONFIG)
        with patch.object(bridge, "_recognize_upload", recognize), \
                patch.object(bridge._recording_wake, "wait", side_effect=self.fail):
            bridge._run_recording_worker()
        self.assertFalse(remaining)
        self.assertFalse(bridge.recording_parts.has_pending())
        self.assertEqual(self.writes, [])

        for i, note in enumerate(notes):
            if i % 2:
                usb(note, bridge)
            else:
                await bluetooth(note, bridge)
            self.assertTrue(note.done)
            self.assertEqual(note.saved_text, note.transcript.encode())
            self.assertEqual(note.downloaded, len(note.audio))
        # Replay every completed delivery after another restart with its original claim.
        bridge = Bridge(self.state, CONFIG)
        for note in [*notes, fresh]:
            self.apply_wifi(note, bridge)
        with self.assertRaisesRegex(ValueError, "changed"):
            bridge.intake_segment(DEVICE, notes[0].number, 0, 1, notes[1].crc, notes[1].audio)
        self.assertCountEqual([(target, row["title"]) for target, row in self.writes],
                              [(TARGET["id"], n.transcript) for n in [*notes, fresh]])

    def test_multipart_asr_retry_preserves_full_archive_and_single_delivery(self):
        clock = self.enterContext(patch("recording_parts.time"))
        clock.time.return_value = 1000
        self.enterContext(patch("recording_parts.PART_BYTES", 96000))
        title = self.enterContext(patch("recorder_delivery.note_title", return_value="Full recording"))
        note = Recording(1073822020)
        bridge = Bridge(self.state, CONFIG)
        chunks = [b"\x11\x12" * 48000, b"\x21\x22" * 48000]
        phrases = ["prvý diel " * 1600 + "koniec.", "druhý diel " * 1600 + "hotovo."]
        full = " ".join(phrases)
        self.assertGreater(len(full.encode()), 32000)
        for index, chunk in enumerate(chunks):
            note.audio, note.crc = pack_wav(chunk), zlib.crc32(chunk)
            self.assertTrue(intake_http(note, bridge, index, 2)["pending"])

        # Keep the first receipt and the PCM carried across the segment boundary.
        windows = []

        def recognize(audio):
            windows.append(audio[44:])
            return {"text": phrases[len(windows) - 1]}

        store = bridge.recording_parts
        self.assertTrue(store.process_next(recognize))
        with self.assertRaisesRegex(ValueError, "Invalid segment recognition"):
            store.process_next(lambda _: {"text": "invalid\x00"})
        bridge = Bridge(self.state, CONFIG)
        self.assertTrue(intake_http(note, bridge, 1, 2)["pending"])
        self.assertFalse(bridge.recording_parts.process_next(self.fail))
        clock.time.return_value += 30
        self.assertTrue(bridge.recording_parts.process_next(recognize))
        self.assertEqual(b"".join(windows), b"".join(chunks))
        self.assertFalse(bridge.recording_parts.has_pending())
        receipt = post(bridge, "recording-part-status", {
            "note": note.number, "crc": note.crc, "part": 1, "count": 2, "deferred": True})
        self.assertEqual(receipt["piece"], phrases[1])
        self.assertEqual(receipt, intake_http(note, bridge, 1, 2))
        note.saved_text = receipt["text"].encode()
        self.assertLess(len(note.saved_text), 32000)
        self.assertIn(b"Full transcript", note.saved_text)
        archive, = (self.state / "recording-transcripts").glob("*.txt")
        self.assertEqual(archive.read_bytes(), full.encode())
        self.apply_wifi(note, bridge)
        title.assert_called_with(full)
        self.apply_wifi(note, Bridge(self.state, CONFIG))
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(archive.read_bytes(), full.encode())

    def test_four_concurrent_copies_of_ten_recordings_write_once_each(self):
        bridge = Bridge(self.state, CONFIG)
        notes = [Recording(1073822200 + i) for i in range(10)]
        copies = 4

        def concurrent(operation, *args):
            barrier = Barrier(copies, timeout=10)

            def submit():
                barrier.wait()
                return operation(*args)

            requests = [pool.submit(submit) for _ in range(copies)]
            return [request.result(timeout=30) for request in requests]

        with ThreadPoolExecutor(max_workers=copies) as pool:
            for note in notes:
                pending = {"pending": True, "part": 0, "count": 1, "crc": note.crc}
                self.assertEqual(concurrent(intake_http, note, bridge), [pending] * copies)
                store = bridge.recording_parts
                self.assertTrue(store.process_next(lambda audio: {"text": note.transcript}))
                self.assertFalse(store.has_pending())
                receipt = intake_http(note, bridge)
                self.assertEqual(receipt["text"], note.transcript)
                doc = {"note": note.number, "text": receipt["text"], "captured": note.captured,
                       "plan": "", "ownerProtocol": True, "reasonCodes": True}
                plans = concurrent(post, bridge, "recorder-plan", doc)
                plan = plans[0]
                self.assertEqual(plans, [plan] * copies)
                request = {**doc, **plan, "mode": "write"}
                replies = concurrent(post, bridge, "recorder-apply", request)
                confirmed = {"confirmed": True, "digest": plan["digest"]}
                self.assertEqual(replies, [confirmed] * copies)
        self.assertCountEqual([(target, row["title"]) for target, row in self.writes],
                              [(TARGET["id"], n.transcript) for n in notes])


if __name__ == "__main__":
    unittest.main()
