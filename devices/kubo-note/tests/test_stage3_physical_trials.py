"""PC-only qualification harness checks. Uses temporary synthetic media."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import json
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import stage3_archive_trial as archive
import stage3_card_fixture as fixture
import stage3_capture_trial as capture


def trace_rows(case, pcm, edge=100):
    vals = [
        ["pcm", [edge, (edge + 350) & 0xffffffff, (edge + 355) & 0xffffffff]],
        ["archive", [edge, 1073796179]],
        ["counts", [edge, len(pcm) // 2, len(pcm) // 2, 0, 1]],
        ["microphone", [edge, 1]],
        ["crc", [edge, zlib.crc32(pcm)]],
    ]
    if case == "interrupt":
        vals += [["speech-start", [(edge - 100) & 0xffffffff]], ["speech-end", [(edge + 25) & 0xffffffff, 1, 0]]]
    else:
        vals += [["lock", [edge, edge + 5400, edge + 6200, 1 if case == "long" else 2]]]
    return vals


class CaptureTests(unittest.TestCase):
    def test_diagnostic_target_matches_current_candidate_and_rejects_regular_firmware(self):
        import re
        import stage3_diagnostics as diagnostics

        header = (Path(__file__).resolve().parents[1] / "pala_note/config.h").read_text(encoding="utf-8")
        versions = re.findall(r'#define PALA_NOTE_VERSION "([^"]+)"', header)
        candidate, = (value for value in versions if re.fullmatch(r"2\.0\.0(?:-stage3(?:-rc[0-9]+)?)?", value))
        diagnostic, = (value for value in versions if re.fullmatch(r".+-stage3-trial[0-9]+-diag[0-9]+", value))
        self.assertEqual(diagnostic, diagnostics.BUILD)
        for serial, build in ((diagnostics.bench.DEV, candidate), ("123456789abc", diagnostics.BUILD)):
            with self.assertRaises(ValueError):
                diagnostics.bench.check_target(["BENCH", serial, build], diagnostics.BUILD)

    def test_synthetic_take_requires_the_injected_edge_signal_and_duration(self):
        pattern = struct.pack("<32h", *(i * 256 - 3968 for i in range(32)))
        short = trace_rows("fixture", pattern * 840)
        short = [row for row in short if row[0] != "lock"]
        self.assertEqual(capture.fixture_timing(short, 100, "test-clip")["frames"], 26880)
        with self.assertRaisesRegex(ValueError, "edge"):
            capture.fixture_timing(short, 101, "test-clip")
        with self.assertRaisesRegex(ValueError, "duration"):
            capture.fixture_timing(short, 100, "test-long")
        with self.assertRaisesRegex(ValueError, "signal"):
            capture.fixture_timing(trace_rows("fixture", bytes(53760)), 100, "test-clip")
        long = trace_rows("fixture", pattern * 155000)
        long = [row for row in long if row[0] != "lock"]
        self.assertEqual(capture.fixture_timing(long, 100, "test-long")["frames"], 4960000)
        with self.assertRaisesRegex(ValueError, "duration"):
            capture.fixture_timing(long, 100, "test-clip")

    def test_recovery_snapshot_keeps_previous_diagnostic_protocol(self):
        import stage3_diagnostics as diagnostics

        old = "BENCH DIAG1 screen=home ms=250 state=0 panel=1 usb=1 usbAuth=1 bleAuth=0 wifiMode=0 wifiStatus=254 http=0 hotspot=0 sync=0 working=0 queueReady=1 processing=0 reset=3 manual=0".split()
        self.assertEqual(3, diagnostics.snapshot(old)["reset"])
        extra = ["recovery=1", "monitor=1", "internalFree=129024", "dmaBlock=43008"]
        self.assertEqual(1, diagnostics.snapshot(old + extra)["recovery"])
        for invalid in (extra[:3], extra + ["monitor=0"], ["unknown=1"]):
            with self.assertRaises(ValueError):
                diagnostics.snapshot(old + invalid)

    def test_archive_rec_fixture_seals_only_the_disposable_members(self):
        import stage3_archive_rec_fixture as overlap

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            card = Path(tmp) / "card"
            (card / "recordings").mkdir(parents=True)
            protected = card / "recordings" / "202611"
            protected.mkdir()
            (protected / "existing.txt").write_text("keep this", encoding="utf8")
            evidence = Path(tmp) / "evidence"
            overlap.stage(card, evidence)
            journal = (card / overlap.JOURNAL).read_bytes()
            self.assertEqual(struct.unpack_from("<IIII", journal), (0x31414C50, 208807, 0, overlap.FILE_COUNT))
            self.assertEqual(len(journal), 24 + 88 * overlap.FILE_COUNT)
            self.assertEqual((protected / "existing.txt").read_text(encoding="utf8"), "keep this")
            self.assertEqual((card / overlap.MARKER).read_bytes(), b"DEV-ARCHIVE-REC-208807\n")
            with self.assertRaisesRegex(ValueError, "active archive job"):
                overlap.stage(card, Path(tmp) / "second-evidence")

    def test_ask_fixture_uses_real_question_frames_without_calling_a_provider(self):
        from stage3_ask_fixture import ANSWER, ASK, QUESTION, SPEECH, TRANSCRIBE, FixtureBridge

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            fixture_bridge = FixtureBridge(Path(tmp), {}, b"prepared PCM")
            boundary = b"stage3"
            question = (b'--stage3\r\nContent-Disposition: form-data; name="file"; filename="note.wav"\r\n'
                        b"Content-Type: audio/wav\r\n\r\n")
            end = b"\r\n--" + boundary + b"--\r\n"
            mime = "multipart/form-data; boundary=stage3"
            dev = capture.bench.DEV
            with self.assertRaises(PermissionError):
                fixture_bridge.dispatch(TRANSCRIBE, question, mime, device="other")
            with self.assertRaisesRegex(ValueError, "question WAV"):
                fixture_bridge.dispatch(TRANSCRIBE, question + capture.pack_wav(bytes(16)) + end, mime, device=dev)
            self.assertEqual(fixture_bridge.dispatch(
                TRANSCRIBE, question + capture.pack_wav(bytes(16000)) + end, mime, device=dev), {"text": QUESTION})
            self.assertEqual(fixture_bridge.dispatch(ASK, json.dumps({"question": QUESTION}).encode(),
                                                     "application/json", device=dev), {"answer": ANSWER})
            speech = json.dumps({"input": ANSWER, "response_format": "pcm"}).encode()
            self.assertEqual(fixture_bridge.dispatch(SPEECH, speech, "application/json", device=dev), b"prepared PCM")

    def test_startup_preloads_power_rails_before_gpio_output_enable(self):
        source = Path(__file__).resolve().parents[1] / "pala_note/src/power/board_power_bsp.cpp"
        constructor = source.read_text(encoding="utf8").split("board_power_bsp_t::board_power_bsp_t(", 1)[1]
        constructor = constructor.split("board_power_bsp_t::~board_power_bsp_t", 1)[0]
        before_enable, enable_call, _ = constructor.partition("gpio_config(&gpio_conf)")
        self.assertTrue(enable_call, "Power GPIO output configuration was not found")
        for preload in ("VBAT_POWER_ON();", "POWEER_EPD_OFF();", "POWEER_Audio_OFF();"):
            with self.subTest(preload=preload):
                self.assertIn(preload, before_enable)

    def test_companion_does_not_restart_mdns_and_radio_shutdown_orders_cleanup(self):
        app = Path(__file__).resolve().parents[1] / "pala_note/src/app"
        bridge = (app / "bridge_client.cpp").read_text(encoding="utf8")
        companion = bridge.split("void startCompanionMdns() {", 1)[1].split("\n}\n", 1)[0]
        self.assertNotIn("stopNoteMdns()", companion)
        self.assertIn("mdns_hostname_set", companion)
        network = (app / "network.cpp").read_text(encoding="utf8")
        shutdown = network.split("void stopWifi() {", 1)[1].split("\n}\n", 1)[0]
        self.assertLess(shutdown.index("stopNoteMdns()"), shutdown.index("WiFi.disconnect(true)"))

    def test_device_lines_and_duplicate_speech(self):
        self.assertEqual(capture.parse("[S3] pcm edge=6 at=356 now=358"), ("pcm", [6, 356, 358]))
        self.assertEqual(capture.parse("[RecCRC] e=6 crc=1234abcd"), ("crc", [6, 0x1234abcd]))
        self.assertIsNone(capture.parse("PALA_CONFIG_V1 private reply"))
        rows = trace_rows("interrupt", bytes(32), 0xfffffffe)
        result = capture.timing(rows, "interrupt")
        self.assertEqual((result["edge_to_output_stop_ms"], result["output_stop_to_pcm_ms"]), (25, 325))
        for bad in (rows[:-1], rows + [rows[-2]], rows[:-1] + [["speech-end", [400, 1, 0]]]):
            with self.assertRaises(ValueError):
                capture.timing(bad, "interrupt")

    def test_interrupt_trace_distinguishes_the_question_from_the_new_recording(self):
        rows = trace_rows("interrupt", bytes(32), 200)
        question = [["counts", [50, 64000, 64000, 0, 1]], ["crc", [50, 123]]]
        self.assertEqual(capture.timing(question + rows, "interrupt"), capture.timing(rows, "interrupt"))
        incomplete = question + [row for row in rows if row[0] != "crc"]
        with self.assertRaisesRegex(ValueError, "crc"):
            capture.timing(incomplete, "interrupt")

    def test_simulated_interrupt_requires_both_holds_and_matches_the_recorded_edge(self):
        rows = trace_rows("interrupt", bytes(32), 3000)
        rows[-2] = ["speech-start", [2490]]
        buttons = [["dev-button", [100, 2]], ["dev-button", [1100, 0]],
                   ["dev-button", [2999, 1]], ["dev-button", [4999, 0]]]
        self.assertEqual(capture.timing(rows + buttons, "interrupt-simulated")["edge_to_pcm_ms"], 350)
        with self.assertRaisesRegex(ValueError, "button timestamps"):
            capture.timing(rows + buttons[:2] + [["dev-button", [2980, 1]], buttons[-1]], "interrupt-simulated")
        with self.assertRaisesRegex(ValueError, "simulated REC hold"):
            capture.timing(rows + buttons[:-1], "interrupt-simulated")

    def test_retained_pcm_must_match_the_simulated_archived_take(self):
        from unittest.mock import Mock, patch

        events = trace_rows("interrupt", bytes(32), 3000)
        events[-2] = ["speech-start", [2490]]
        events += [["dev-button", [100, 2]], ["dev-button", [1100, 0]],
                   ["dev-button", [2999, 1]], ["dev-button", [4999, 0]]]
        rows = [row for row in events if row[0] != "pcm"]
        summary = dict(edge=3000, note=1073796179, frames_in=16, frames_out=16,
                       crc=zlib.crc32(bytes(32)), overflow=0, saved=1, pcm=3350)
        with patch.object(capture.bench, "_read_trace_page", return_value=((1, 1), summary)):
            recovered = capture.retained_pcm(Mock(), Mock(), "test token", rows, 3000)
            self.assertEqual(recovered, ["retained-pcm", [3000, 3350]])
            self.assertEqual(capture.timing(rows + [recovered], "interrupt-simulated"),
                             capture.timing(events, "interrupt-simulated"))
            summary["note"] += 1
            with self.assertRaisesRegex(ValueError, "measurement did not match"):
                capture.retained_pcm(Mock(), Mock(), "test token", rows, 3000)

    def test_live_collectors_require_current_version_before_starting_the_trial(self):
        from contextlib import nullcontext
        from unittest.mock import patch
        import note_settings
        import serial.tools.list_ports
        import usb_sync

        firmware = Path(__file__).resolve().parents[1] / "pala_note/config.h"
        self.assertIn(f'#elif PALA_STAGE3_TRIAL\n#define PALA_NOTE_VERSION "{capture.BUILD}"',
                      firmware.read_text(encoding="utf8"))
        port = SimpleNamespace(device="fixture", serial_number=capture.bench.DEV, vid=0x303a, pid=0x1001)
        store = SimpleNamespace(devices=lambda: {capture.bench.DEV: {"id": "fixture", "token": "fixture"}})
        with tempfile.TemporaryDirectory() as tmp, patch.object(serial.tools.list_ports, "comports", return_value=[port]), \
             patch.object(note_settings, "EnrollmentStore", return_value=store), \
             patch.object(usb_sync, "_open_link", side_effect=lambda *_: nullcontext(object())), \
             patch.object(usb_sync, "_paired_session"), patch.object(usb_sync, "_expect_ok") as request, \
             patch.object(usb_sync, "_exchange", return_value=["BENCH", capture.bench.DEV, capture.LEGACY_BUILD]) as status:
            root = Path(tmp)
            for action in (capture.watch, archive.mount):
                with self.subTest(action=action.__name__), self.assertRaisesRegex(ValueError, "Qualification build"):
                    action(SimpleNamespace(trace=root / "trace", settings=root / "settings", state=root, case="short"))
            self.assertEqual([call.args[1] for call in status.call_args_list], ["BENCH status", "BENCH status"])
            request.assert_not_called()
            self.assertEqual(list(root.iterdir()), [])

    def test_watch_runs_cues_from_device_pcm_and_writes_a_replayable_trace(self):
        from builtins import print as write_line
        from contextlib import nullcontext
        from unittest.mock import patch
        import usb_sync
        import note_settings
        import serial.tools.list_ports
        timer = SimpleNamespace(ticks=0)
        timer.monotonic = lambda: timer.ticks / 10
        items = iter([(0.9, "[S3] pcm edge=100"),
                      (1.0, " at=450 now=650\n"),
                      (316, "[S3] lock edge=100 locked=5500 released=6500 stop=1\n"),
                      (316.1, "[S3] microphone edge=100 intact=1\n"),
                      (316.2, "[RecCheck] e=100 in=5040000 out=5040000 ov=0 ok=1\n"),
                      (316.3, "[RecCRC] e=100 crc=0000abcd\n"),
                      (316.4, "[S3] archive edge=100 note=1073796179\n")])
        upcoming = next(items)
        delivered_at = {}
        def receive(*_):
            nonlocal upcoming
            timer.ticks += 1
            if upcoming and timer.monotonic() >= upcoming[0]:
                line = upcoming[1].encode()
                upcoming = next(items, None)
                return line
            return b""
        def record_console(message, **kwargs):
            if "file" in kwargs:
                write_line(message, **kwargs)
            else:
                delivered_at[message] = timer.monotonic()
        port = SimpleNamespace(device="fixture", serial_number=capture.bench.DEV, vid=0x303a, pid=0x1001)
        store = SimpleNamespace(devices=lambda: {capture.bench.DEV: {"id": "fixture", "token": "fixture"}})
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
             patch.object(capture, "time", timer), patch.object(capture, "print", record_console, create=True), \
             patch.object(serial.tools.list_ports, "comports", return_value=[port]), \
             patch.object(note_settings, "EnrollmentStore", return_value=store), \
             patch.object(usb_sync, "_open_link", return_value=nullcontext(SimpleNamespace(read_until=receive))), \
             patch.object(usb_sync, "_paired_session"), patch.object(usb_sync, "_expect_ok"), \
             patch.object(usb_sync, "_exchange", return_value=["BENCH", capture.bench.DEV, capture.BUILD]):
            trace = Path(tmp)/"capture.jsonl"
            capture.watch(SimpleNamespace(trace=trace, state=Path(tmp), case="long"))
            rows = [json.loads(line) for line in trace.read_text().splitlines()]
            cues = [row for row in rows if row[0] == "cue"]
            self.assertEqual([row[1].split()[0] for row in cues], ["Sentence", "SPEAK:", "CONTINUE:", "STOP"])
            actual = [delivered_at[row[1]] for row in cues]
            for observed, expected in zip(actual, [290.8, 299.8, 301.3, 315.8]):
                self.assertGreaterEqual(observed, expected)
                self.assertLessEqual(observed - expected, .105)
            self.assertTrue(all(0 <= row[2] <= 105 for row in cues))
            self.assertEqual(rows[-1], ["finished", capture.timing(rows, "long")])

    def test_stop_buttons_and_microphone_fault(self):
        rows = trace_rows("short", bytes(1024))
        self.assertEqual(capture.timing(rows, "short")["stop_button"], 2)
        rows[-1][1][-1] = 1
        with self.assertRaises(ValueError):
            capture.timing(rows, "short")
        rows[-1][1][-1] = 2
        rows[3][1][-1] = 0
        with self.assertRaises(ValueError):
            capture.timing(rows, "short")

    def test_short_manifests_are_required_by_the_recorded_build(self):
        audio = bytes(range(32))
        data = struct.pack("<4I", 0, 32, zlib.crc32(audio), 0x50415254 ^ 32 ^ zlib.crc32(audio))
        seal = struct.pack("<4I", 1, 0, 0, 0x50415254 ^ 1)
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            folder = root / "recordings/202611"
            folder.mkdir(parents=True)
            wav = folder / "note_1073796179.wav"
            wav.write_bytes(capture.pack_wav(audio))
            wav.with_suffix(".txt").write_text(capture.INTERRUPT_PHRASE, encoding="utf8")
            manifest = wav.with_suffix(".wav.parts")
            trace = root / "trace.jsonl"
            args = SimpleNamespace(card=root, trace=trace)

            def trace_for(build, case):
                events = trace_rows(case, audio)
                rows = [["trial", case, capture.bench.DEV, build], *events,
                        ["finished", capture.timing(events, case)]]
                trace.write_text("\n".join(map(json.dumps, rows)), encoding="ascii")

            for case in ("short", "interrupt", "during-delete"):
                with self.subTest(case=case):
                    trace_for("2.0.0-stage3-trial1", case)
                    capture.verify(args)
                    trace_for("2.0.0-stage3-trial2", case)
                    with self.assertRaisesRegex(ValueError, "manifest"):
                        capture.verify(args)
                    manifest.write_bytes(data + seal)
                    capture.verify(args)
                    for invalid in (data, data + bytes(16), data + seal + b"!", bytes(16) + seal):
                        manifest.write_bytes(invalid)
                        with self.assertRaisesRegex(ValueError, "manifest"):
                            capture.verify(args)
                    manifest.unlink()
            trace_for(capture.DIAGNOSTIC_BUILD, "interrupt")
            manifest.write_bytes(data + seal)
            wav.with_suffix(".txt").unlink()
            args.transcript = root / "local-transcript.txt"
            args.transcript.write_text(capture.INTERRUPT_PHRASE, encoding="utf8")
            capture.verify(args)
            # Changing the live diagnostic target must not invalidate RC21 evidence.
            trace_for("2.0.0-stage3-trial2-diag14", "interrupt")
            capture.verify(args)
            trace_for("2.0.0-stage3-trial99", "short")
            with self.assertRaisesRegex(ValueError, "trace"):
                capture.verify(args)

    def test_long_download_transcript_and_part_integrity(self):
        head = b"\x01\x03" * 4800000
        tail = b"\x12\x34" * 240000
        note = 1073796179
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "recordings/202611"
            folder.mkdir(parents=True)
            wav = folder / f"note_{note}.wav"
            second = folder / (wav.name + ".p1")
            wav.write_bytes(capture.pack_wav(head))
            second.write_bytes(capture.pack_wav(tail))
            manifest = [(0, len(head), zlib.crc32(head)), (1, len(tail), zlib.crc32(tail)), (2, 0, 0)]
            (folder / (wav.name + ".parts")).write_bytes(b"".join(
                struct.pack("<IIII", i, n, crc, 0x50415254 ^ i ^ n ^ crc) for i, n, crc in manifest))
            wav.with_suffix(".txt").write_text(capture.PHRASE, encoding="utf8")
            download, listing, trace = root / "download.wav", root / "listing.html", root / "trace.jsonl"
            download.write_bytes(capture.pack_wav(head + tail))
            link = f"<a href='/wav?num={note}'>Download WAV</a>"
            listing.write_text(link)
            events = trace_rows("long", head + tail)
            rows = [["trial", "long", capture.bench.DEV, capture.BUILD], *events,
                    ["finished", capture.timing(events, "long")]]
            trace.write_text("\n".join(json.dumps(row) for row in rows))
            args = SimpleNamespace(card=root, trace=trace, download=download, listing=listing, boundary=None)
            with redirect_stdout(io.StringIO()):
                capture.verify(args)
            listing.write_text(link * 2)
            with self.assertRaisesRegex(ValueError, "one download link"):
                capture.verify(args)
            listing.write_text(link)
            second.write_bytes(capture.pack_wav(b"\0\0" + tail[2:]))
            with self.assertRaisesRegex(ValueError, "manifest"):
                capture.verify(args)


class ArchiveTests(unittest.TestCase):
    def test_full_month_pair_and_damage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixture"
            manifest = fixture.build(root)
            card = root / "card-root"
            disk = {"serial": "fixture", "total": 2000000000, "free": 1800000000}
            settings = dict(device=capture.bench.DEV, build=capture.BUILD, sdTotalMiB=1800,
                            sdUsedMiB=80, pendingAudio=2, pendingDelivery=1)
            html = ("<h1>Delete 2026-11?</h1><p>Pending audio: 2</p><p>Pending delivery: 1</p>"
                    "<input name='month' value='202611'><input name='legacy' value='0'>")
            def before():
                return archive.snapshot(manifest, card, "before", settings, disk, confirmation=html)
            unrelated = card / "recordings/202611/existing.wav"
            unrelated.write_bytes(b"keep")
            with self.assertRaisesRegex(ValueError, "Unrelated files"):
                before()
            unrelated.unlink()
            original = dict(settings, build="2.0.0-stage3-trial1")
            legacy = archive.snapshot(manifest, card, "before", original, disk, confirmation=html)
            slovak = html.replace("Delete ", "Odstrániť ").replace("Pending audio: ", "Čaká na prepis: ")
            slovak = slovak.replace("Pending delivery: ", "Čaká na doručenie: ")
            self.assertEqual(archive.snapshot(manifest, card, "before", settings, disk, confirmation=slovak)["phase"],
                             "before")
            base = before()
            for name in manifest["removed"]:
                (card / name).unlink()
            new = dict(settings, sdUsedMiB=76, pendingAudio=0, pendingDelivery=0)
            more_space = dict(disk, free=disk["free"] + 4546560)
            legacy_after = dict(new, build=original["build"])
            self.assertEqual(archive.snapshot(manifest, card, "after-delete", legacy_after, more_space, legacy)["phase"],
                             "after-delete")
            with self.assertRaisesRegex(ValueError, "build"):
                archive.snapshot(manifest, card, "after-delete", new, more_space, legacy)
            result = archive.snapshot(manifest, card, "after-delete", new, more_space, base)
            self.assertEqual(result["free_gain_bytes"], 4546560)
            self.assertEqual(result["logical_bytes"], 4544738)
            # A trial2 recording made during deletion must retain both its WAV and its sealed manifest.
            audio = bytes(range(32))
            survivor = {"note": 7, "frames": 16, "crc32": f"{zlib.crc32(audio):08x}"}
            wav = card / "recordings/202611/note_7.wav"
            wav.parent.mkdir(exist_ok=True)
            wav.write_bytes(capture.pack_wav(audio))
            job = card / ".pala-work/7.job"
            job.write_bytes(b"pending fixture")
            with self.assertRaisesRegex(ValueError, "manifest"):
                archive.snapshot(manifest, card, "after-delete", dict(new, pendingAudio=1),
                                 more_space, base, survivor=survivor)
            part = wav.with_suffix(".wav.parts")
            crc = zlib.crc32(audio)
            part.write_bytes(struct.pack("<8I", 0, 32, crc, 0x50415254 ^ 32 ^ crc, 1, 0, 0, 0x50415254 ^ 1))
            archive.snapshot(manifest, card, "after-delete", dict(new, pendingAudio=1),
                             more_space, base, survivor=survivor)
            for path in (part, wav, job):
                path.unlink()
            with self.assertRaisesRegex(ValueError, "volume identity"):
                archive.snapshot(manifest, card, "after-delete", new, dict(more_space, serial="other"), base)
            with self.assertRaisesRegex(ValueError, "free-space"):
                archive.snapshot(manifest, card, "after-delete", new, disk, base)
            retained = next((card / "recordings/202612").glob("*.wav"))
            retained.write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                archive.snapshot(manifest, card, "after-delete", new, more_space, base)


if __name__ == "__main__":
    unittest.main()
