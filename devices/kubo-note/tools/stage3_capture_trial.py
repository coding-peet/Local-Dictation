"""Collect and verify the Stage 3 dev Note trials. The watch command only observes."""
import argparse
from contextlib import suppress
import json
from pathlib import Path
import re
import struct
import sys
import time
import wave
import zlib

import stage2_bench as bench
from stage3_diagnostics import BUILD as DIAGNOSTIC_BUILD
from stage3_quiet_voice import words
from recording_parts import PART_BYTES, pack_wav

BUILD = "2.0.0-stage3-trial2"
LEGACY_BUILD = "2.0.0-stage3-trial1"
EVIDENCE_BUILDS = (BUILD, LEGACY_BUILD)
INTERRUPT_CASES = ("interrupt", "interrupt-simulated")
INTERRUPT_BUILDS = (*EVIDENCE_BUILDS, "2.0.0-stage3-trial2-diag5",
                    "2.0.0-stage3-trial2-diag6", "2.0.0-stage3-trial2-diag7",
                    "2.0.0-stage3-trial2-diag9", "2.0.0-stage3-trial2-diag10",
                    "2.0.0-stage3-trial2-diag14", DIAGNOSTIC_BUILD)
PHRASE = "Na námestí stojí modrý bicykel."
INTERRUPT_PHRASE = "Modrý bicykel stojí pri bráne."
PATTERNS = {
    "pcm": r"\[S3\] pcm edge=(\d+) at=(\d+) now=(\d+)",
    "microphone": r"\[S3\] microphone edge=(\d+) intact=(\d+)",
    "lock": r"\[S3\] lock edge=(\d+) locked=(\d+) released=(\d+) stop=(\d+)",
    "archive": r"\[S3\] archive edge=(\d+) note=(\d+)",
    "counts": r"\[RecCheck\] e=(\d+) in=(\d+) out=(\d+) ov=(\d+) ok=(\d+)",
    "crc": r"\[RecCRC\] e=(\d+) crc=([0-9a-fA-F]{8})",
    "speech-start": r"\[S3\] speech-start at=(\d+)",
    "speech-end": r"\[S3\] speech-end at=(\d+) cancelled=(\d+) failed=(\d+)",
    "dev-button": r"\[S3\] dev-button at=(\d+) level=(\d+)",
}


def parse(line):
    for kind, pattern in PATTERNS.items():
        match = re.fullmatch(pattern, line)
        if match:
            return kind, [int(v, 16 if kind == "crc" and i == 1 else 10) for i, v in enumerate(match.groups())]
    return None


def elapsed(start, end):
    return (end - start) & 0xffffffff


def require(value, explanation):
    if not value:
        raise ValueError(explanation)


def one(events, kind):
    values = {tuple(row[1]) for row in events if row[0] == kind}
    require(len(values) == 1, f"Expected one distinct {kind} event, got {len(values)}.")
    return values.pop()


def timing(events, case):
    if case == "interrupt-simulated" and not any(row[0] == "pcm" for row in events):
        edge, pcm = one(events, "retained-pcm")
    else:
        edge, pcm, _ = one(events, "pcm")
    capture, note = one(events, "archive")
    if case in INTERRUPT_CASES:
        # The Ask Kubo question has its own microphone counts and checksum.
        events = [row for row in events if row[0] not in ("counts", "crc") or row[1][0] == edge]
    counted, frames, written, overflow, ok = one(events, "counts")
    hashed, crc = one(events, "crc")
    require(one(events, "microphone") == (edge, 1), "Microphone DMA or read integrity failed.")
    require(edge == capture == counted == hashed and note > 0, "Capture IDs or button edges differ.")
    require(frames == written and frames > 0 and not overflow and ok, "Incomplete capture.")
    result = dict(note=note, frames=frames, crc32=f"{crc:08x}", edge_to_pcm_ms=elapsed(edge, pcm))
    require(result["edge_to_pcm_ms"] < 30000, "Invalid REC and microphone chronology.")
    if case in INTERRUPT_CASES:
        starts = [r for r in events if r[0] == "speech-start"]
        ends = [r for r in events if r[0] == "speech-end"]
        require(len(starts) == len(ends) == 1, "Missing, repeated or restarted speech.")
        start, = one(events, "speech-start")
        end, cancelled, failed = one(events, "speech-end")
        require(cancelled and not failed and elapsed(start, end) < 600000 and
                elapsed(start, edge) <= elapsed(start, end) and elapsed(edge, end) <= elapsed(edge, pcm),
                "The REC edge must interrupt active speech and PCM must follow playback shutdown.")
        result.update(edge_to_output_stop_ms=elapsed(edge, end), output_stop_to_pcm_ms=elapsed(end, pcm))
        if case == "interrupt-simulated":
            buttons = [row[1] for row in events if row[0] == "dev-button"]
            require([level for _, level in buttons] == [2, 0, 1, 0],
                    "Expected one simulated question hold and one simulated REC hold.")
            (question_down, _), (question_up, _), (rec_down, _), (rec_up, _) = buttons
            require(1000 <= elapsed(question_down, question_up) < 1500
                    and elapsed(question_up, start) < 120000
                    and 500 <= elapsed(start, rec_down) < 1500
                    and elapsed(rec_down, edge) <= 10
                    and 2000 <= elapsed(rec_down, rec_up) < 2500
                    and elapsed(edge, pcm) < elapsed(edge, rec_up),
                    "Simulated button timestamps do not match the recorded handoff.")
    elif case in ("long", "short"):
        locked_edge, locked, released, stop = one(events, "lock")
        require(locked_edge == edge and locked and released and 5000 <= elapsed(edge, locked) < 60000
                and elapsed(locked, released) < 60000, "LOCK and release of both buttons not observed.")
        require(stop == (2 if case == "short" else 1), "Unexpected STOP button.")
        if case == "long":
            require(305 * 16000 <= frames <= 330 * 16000, "Long take outside 5:05 to 5:30.")
        result.update(locked_ms=elapsed(edge, locked), released_ms=elapsed(edge, released), stop_button=stop)
    return result


def fixture_timing(events, injected_edge, scenario):
    """Check recorder telemetry against the diagnostic signal before selecting a Note ID."""
    result = timing(events, "fixture")
    require(injected_edge and one(events, "pcm")[0] == injected_edge, "Unexpected fixture edge.")
    frames = result["frames"]
    require((scenario == "test-clip" and 8000 <= frames <= 48000) or
            (scenario == "test-long" and 305 * 16000 <= frames <= 315 * 16000),
            "Unexpected fixture duration.")
    # Match the 32-frame mono ramp in record.cpp, including a partial final period.
    period = struct.pack("<32h", *(i * 256 - 3968 for i in range(32)))
    pcm = (period * ((frames + 31) // 32))[:frames * 2]
    require(result["crc32"] == f"{zlib.crc32(pcm):08x}", "Unexpected fixture signal.")
    return result


def retained_pcm(link, usb, token, events, edge):
    """Recover the first sample timestamp if a USB telemetry line was lost."""
    archive = [row for row in events if row[0] == "archive"]
    _, note = one(archive, "archive")
    take = [row for row in events if row[0] in ("counts", "crc") and row[1][0] == edge]
    _, frames, written, overflow, saved = one(take, "counts")
    _, crc = one(take, "crc")
    usb._paired_session(link, (token,))
    try:
        _, summary = bench._read_trace_page(link, usb, "summary", bench.TRACE_FIELDS["summary"])
    finally:
        with suppress(OSError, usb.UsbSyncError):
            usb._expect_ok(link, "CLOSE")
    fields = ("edge", "note", "frames_in", "frames_out", "crc", "overflow", "saved")
    require(tuple(summary[key] for key in fields) == (edge, note, frames, written, crc, overflow, saved)
            and summary["pcm"], "Retained measurement did not match the archived take.")
    return ["retained-pcm", [edge, summary["pcm"]]]


def watch(args):
    from serial.tools.list_ports import comports
    import usb_sync as usb
    from note_settings import EnrollmentStore
    devices = [p.device for p in comports() if (p.vid, p.pid) == (0x303a, 0x1001)
               and usb.usb_identity(p.serial_number) == bench.DEV]
    require(len(devices) == 1, "Expected the development Note recorder USB identity.")
    peer = EnrollmentStore(args.state, {}).devices().get(bench.DEV)
    require(peer, "Pairing for the dev Note is missing.")
    build = DIAGNOSTIC_BUILD if args.case in INTERRUPT_CASES else BUILD
    require(not args.trace.exists(), "Choose a new evidence file.")
    with usb._open_link(devices[0], peer["id"]) as link:
        usb._paired_session(link, (peer["token"],))
        bench.check_target(usb._exchange(link, "BENCH status"), build)
        if args.case == "interrupt-simulated":
            usb._expect_ok(link, "BENCH input ask-rec")
        usb._expect_ok(link, "CLOSE")
        with args.trace.open("x", encoding="ascii", buffering=1) as log:
            def emit(row):
                print(json.dumps(row), file=log, flush=True)
            emit(["trial", args.case, bench.DEV, build])
            cue = {
                "interrupt-simulated": "The Note will inject both button holds.",
                "interrupt": "Ask Kubo for a long spoken answer with a lower hold.",
                "during-delete": "Start one short REC during deletion.",
            }.get(args.case, "Hold upper REC. At LOCK press lower; release both at ZAMKNUTE.")
            print("USB READY. " + cue, flush=True)
            pending = b""
            scheduled = []
            events = []
            captured = None
            archived = None
            finish_at = None
            deadline = time.monotonic() + (470 if args.case == "long" else 160)
            while time.monotonic() < deadline:
                chunk = link.read_until(b"\n", 4096)
                pending += chunk
                require(len(pending) < 8192, "Overlong USB line.")
                now = time.monotonic()
                if pending.endswith(b"\n"):
                    line = pending.strip().decode("ascii", errors="replace")
                    pending = b""
                    require(not line.startswith(("=== Kubo Note", "=== Pala Note", "ESP-ROM:")), "Note restarted during collection.")
                    event = parse(line)
                    if event:
                        emit(event)
                        events.append(event)
                        kind, vals = event
                        if kind == "archive":
                            archived = vals[0]
                        if kind == "speech-start" and args.case == "interrupt":
                            print("REC NOW during the spoken answer. Say: " + INTERRUPT_PHRASE + " Then release.", flush=True)
                        if kind == "pcm":
                            require(captured is None, "More than one take in the same trace.")
                            captured = vals[0]
                            origin = now - elapsed(vals[1], vals[2]) / 1000
                            if args.case == "long":
                                scheduled = [(origin + 290, "Sentence in nine seconds. Use the next two cues."),
                                             (origin + 299, "SPEAK: Na námestí"),
                                             (origin + 300.5, "CONTINUE: stojí modrý bicykel."),
                                             (origin + 315, "STOP now with a fresh upper press.")]
                            elif args.case == "short":
                                scheduled = [(origin + 12, "STOP with a fresh lower press after releasing both.")]
                while scheduled and scheduled[0][0] <= now:
                    due, cue = scheduled.pop(0)
                    emit(["cue", cue, round((now - due) * 1000)])
                    print(cue, flush=True)
                finish_edge = captured if captured is not None else (
                    archived if args.case == "interrupt-simulated" else None)
                finished = {kind for kind, data in events
                            if kind in ("archive", "counts", "crc") and data[0] == finish_edge}
                if {"archive", "counts", "crc"} <= finished:
                    if finish_at is None:
                        finish_at = now + (8 if args.case in INTERRUPT_CASES else 2)
                    if now >= finish_at:
                        if captured is None:
                            event = retained_pcm(link, usb, peer["token"], events, finish_edge)
                            emit(event)
                            events.append(event)
                        result = timing(events, args.case)
                        emit(["finished", result])
                        print(json.dumps(result), flush=True)
                        return
            raise ValueError("Timed out. Partial trace retained.")


def pcm_bytes(path):
    with wave.open(str(path)) as f:
        require((f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getcomptype()) ==
                (1, 2, 16000, "NONE"), "Unexpected WAV format.")
        pcm = f.readframes(f.getnframes())
        require(len(pcm) == f.getnframes() * 2 and path.stat().st_size == 44 + len(pcm), "Truncated or padded WAV.")
        return pcm


def read_trace(path):
    rows = [json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
    require(rows and isinstance(rows[0], list) and len(rows[0]) == 4, "Missing trial trace header.")
    tag, case, device, build = rows[0]
    builds = INTERRUPT_BUILDS if case in INTERRUPT_CASES else EVIDENCE_BUILDS
    require(tag == "trial" and case in ("long", "short", "during-delete", *INTERRUPT_CASES) and
            device == bench.DEV and build in builds, "Wrong trace.")
    result = timing(rows, case)
    require(rows[-1] == ["finished", result], "Trace did not finish.")
    return case, build, result


def checked_recording(wav, build, case):
    first = pcm_bytes(wav)
    base = wav.name
    manifest = wav.with_name(base + ".parts")
    extras = sorted(p.name for p in wav.parent.glob(base + ".p*") if p != manifest)
    if case == "long":
        require(len(first) == PART_BYTES and extras == [base + ".p1"], "Expected exactly two five-minute-format parts.")
        parts = (first, pcm_bytes(wav.with_name(base + ".p1")))
    else:
        require(not extras and 0 < len(first) <= PART_BYTES, "Expected exactly one short WAV.")
        if build == LEGACY_BUILD:
            require(not manifest.exists(), "Unexpected part manifest on the trial1 short recording.")
            return first
        parts = (first,)

    rows = [(i, len(part), zlib.crc32(part)) for i, part in enumerate(parts)]
    rows.append((len(parts), 0, 0))
    expected = b"".join(struct.pack("<4I", i, size, crc, 0x50415254 ^ i ^ size ^ crc)
                        for i, size, crc in rows)
    require(manifest.is_file() and manifest.stat().st_size == len(expected) and manifest.read_bytes() == expected,
            "Missing or different sealed part manifest.")
    return b"".join(parts)


def verify(args):
    case, build, result = read_trace(args.trace)
    base = f"note_{result['note']}.wav"
    paths = list((args.card / "recordings").glob("*/" + base))
    require(len(paths) == 1, "Expected one archived base WAV for this note.")
    wav = paths[0]
    pcm = checked_recording(wav, build, case)
    require(len(pcm) == result["frames"] * 2 and f"{zlib.crc32(pcm):08x}" == result["crc32"],
            "Card PCM differs from microphone.")
    if case == "long":
        require(args.download is not None, "Supply the WAV actually downloaded from Web Companion.")
        require(pcm_bytes(args.download) == pcm, "Web Companion WAV differs from the two card parts.")
        require(args.listing is not None, "Supply the Web Companion month listing containing this take.")
        hrefs = re.findall(r"""href=['"]/wav\?num=(\d+)['"]""", args.listing.read_text(encoding="utf8"))
        require(hrefs.count(str(result["note"])) == 1, "Expected one download link for this note on its archive page.")
        transcript = wav.with_suffix(".txt").read_text(encoding="utf8")
        require(words(transcript) == words(PHRASE), "Missing, added or reordered words in the saved transcript.")
        if getattr(args, "model_root", None):
            import os
            os.environ.update(LOCAL_DICTATION_MODEL_ROOT=str(args.model_root), HF_HUB_OFFLINE="1",
                              TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
            from model_engine import WhisperEngine, FAST_MODEL_ID
            engine = WhisperEngine(threads=3)
            halves = [pcm[PART_BYTES-96000:PART_BYTES], pcm[PART_BYTES:PART_BYTES+96000]]
            heard = [engine.transcribe(pack_wav(half), "", FAST_MODEL_ID, "sk")["text"] for half in halves]
            result["boundary_asr"] = heard
            require([words(text) for text in heard] == [words("Na námestí"), words("stojí modrý bicykel")],
                    "The two independently transcribed sides did not confirm the split: " + repr(heard))
        if args.boundary:
            require(not args.boundary.resolve().is_relative_to(args.card.resolve()), "Save the excerpt on the PC.")
            with args.boundary.open("xb") as output:
                output.write(pack_wav(pcm[PART_BYTES-96000:PART_BYTES+96000]))
    if case == "interrupt":
        transcript = getattr(args, "transcript", None) or wav.with_suffix(".txt")
        text = transcript.read_text(encoding="utf8")
        require(words(text) == words(INTERRUPT_PHRASE), "Interrupted REC transcript differs, including first word.")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    capture = subs.add_parser("watch")
    capture.add_argument("case", choices=("long", "short", "during-delete", *INTERRUPT_CASES))
    capture.add_argument("state", type=Path, help="paired dev Bridge state")
    capture.add_argument("trace", type=Path, help="new JSONL evidence file")
    check = subs.add_parser("verify")
    check.add_argument("trace", type=Path)
    check.add_argument("card", type=Path)
    check.add_argument("--download", type=Path)
    check.add_argument("--listing", type=Path)
    check.add_argument("--transcript", type=Path, help="local transcription of the archived interrupt WAV")
    check.add_argument("--model-root", type=Path, help="independently transcribe three seconds on each side of the rollover")
    check.add_argument("--boundary", type=Path, help="write a new six-second excerpt for listening")
    args = parser.parse_args()
    (watch if args.command == "watch" else verify)(args)


if __name__ == "__main__":
    main()
