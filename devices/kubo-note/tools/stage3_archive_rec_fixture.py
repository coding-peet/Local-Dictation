"""Stage and verify an isolated FAT32 delete/REC overlap trial on the dev Note."""

import argparse
from contextlib import suppress
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import time
import zlib

from stage3_archive_trial import volume
import stage2_bench as bench
from stage3_capture_trial import checked_recording, require
from stage3_diagnostics import BUILD

MONTH = "208807"
NEIGHBOR = "208808"
FILE_COUNT = 24
MARKER = ".pala-stage3-archive-rec-fixture-v1"
JOURNAL = ".pala-archive-delete-v1"
TRACE = ".pala-stage3-debug.log"
MASK = (1 << 64) - 1


def synced_write(path, data):
    with path.open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())


def checksum(path):
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def fnv(seed, data):
    for byte in data:
        seed = ((seed ^ byte) * 1099511628211) & MASK
    return seed


def fixture_paths(card):
    return card / "recordings" / MONTH, card / "recordings" / NEIGHBOR


def stage(card, evidence):
    target, neighbor = fixture_paths(card)
    journal, marker = card / JOURNAL, card / MARKER
    temp = journal.with_name(journal.name + ".tmp")
    require(not any(p.exists() for p in (target, neighbor, journal, temp, marker)),
            "An active archive job or occupied fixture path prevents this trial.")
    require(not evidence.exists(), "Choose a new evidence directory.")
    evidence.mkdir()
    target.mkdir()
    neighbor.mkdir()
    approved = []
    records = []
    stamp = (int(time.time()) // 2 - 20) * 2
    for index in range(FILE_COUNT):
        file = target / f"s3-archive-rec-{index:03}.bin"
        synced_write(file, f"Stage 3 REC overlap fixture {index}\n".encode("ascii"))
        os.utime(file, (stamp, stamp))
        stat = file.stat()
        approved.append(file.relative_to(card).as_posix())
        records.append(struct.pack("<QQi64sI", stat.st_size, int(stat.st_mtime), 0,
                                   file.name.encode("ascii"), 0))
    protected_files = [target / "added-after-approval.bin", neighbor / "adjacent-month.bin"]
    for file in protected_files:
        synced_write(file, ("Protected Stage 3 fixture: " + file.name).encode("ascii"))
    digest = fnv(14695981039346656037, struct.pack("<II", int(MONTH), 0))
    for record in records:
        digest = fnv(digest, record)
    header = struct.pack("<IIIIQ", 0x31414C50, int(MONTH), 0, len(records), digest)
    synced_write(temp, header + b"".join(records))
    temp.rename(journal)
    manifest = {"approved": approved,
                "protected": {p.relative_to(card).as_posix(): checksum(p) for p in protected_files}}
    synced_write(evidence / "fixture.json", json.dumps(manifest, indent=2).encode("utf8"))
    synced_write(marker, b"DEV-ARCHIVE-REC-208807\n")
    print(f"Staged {FILE_COUNT} journal members on the isolated dev fixture.")


def verify(card, evidence, clean):
    manifest = json.loads((evidence / "fixture.json").read_text(encoding="utf8"))
    metrics = json.loads((evidence / "rec-metrics.json").read_text(encoding="utf8"))
    summary, release = metrics["summary"], metrics["release"]
    rows = (card / TRACE).read_text(encoding="utf8").splitlines()
    require(rows and rows[0] in ("2.0.0-stage3-trial2-diag7", BUILD),
            "Unexpected build in on-card trace.")
    events = [(int(at), name, int(detail)) for at, name, detail in
              (row.split() for row in rows[2:] if "archive-bench-" in row)]
    unlinks = [(at, step) for at, name, step in events if name == "archive-bench-unlink"]
    armed = [(at, edge) for at, name, edge in events if name == "archive-bench-rec"]
    done = [(at, count) for at, name, count in events if name == "archive-bench-complete"]
    require([step for _, step in unlinks] == list(range(1, FILE_COUNT + 1)),
            "The on-card trace must account for every unlink.")
    require(len(armed) == len(done) == 1 and done[0][1] == FILE_COUNT,
            "Expected exactly one test REC and a completed deletion.")
    edge, pcm, mic_stop, note = summary["edge"], summary["pcm"], release["mic_stop"], summary["note"]
    require(armed[0][1] == edge and unlinks[0][0] <= edge <= pcm < mic_stop <= unlinks[-1][0] <= done[0][0],
            "Recording did not overlap the active deletion.")
    require(all(not pcm < at < mic_stop for at, _ in unlinks), "Deletion advanced while the microphone owned REC.")
    require(summary["saved"] and not summary["overflow"] and summary["frames_in"] == summary["frames_out"] > 0,
            "Incomplete capture in retained metrics.")

    def only_wav():
        wavs = list((card / "recordings").glob(f"*/note_{note}.wav"))
        require(len(wavs) == 1 and wavs[0].parent.name != MONTH, "The trial recording must survive once.")
        return wavs[0]

    audio = checked_recording(only_wav(), rows[0], "during-delete")
    require(len(audio) == summary["frames_in"] * 2 and zlib.crc32(audio) == summary["crc"],
            "The surviving WAV did not match the microphone.")
    require((card / ".pala-work" / f"{note}.job").is_file(), "The new recording's pending item is missing.")
    require(not any((card / path).exists() for path in (*manifest["approved"], JOURNAL, MARKER)),
            "An approved file, journal or one-use marker remains.")
    require(all(checksum(card / path) == digest for path, digest in manifest["protected"].items()),
            "A protected file changed.")
    report = {"note": note, "edge_to_pcm_ms": pcm - edge, "held_pcm_ms": mic_stop - pcm,
              "first_unlink": unlinks[0][0], "rec_edge": edge, "first_pcm": pcm,
              "mic_stop": mic_stop, "last_unlink": unlinks[-1][0], "delete_complete": done[0][0],
              "unlinks": len(unlinks), "frames": summary["frames_in"], "crc32": f'{summary["crc"]:08x}'}
    synced_write(evidence / "on-card-diagnostic.log", "\n".join(rows).encode("utf8"))
    synced_write(evidence / "overlap-verified.json", json.dumps(report, indent=2).encode("utf8"))
    print(json.dumps(report), flush=True)
    if clean:
        for path in manifest["protected"]:
            (card / path).unlink()
        target, neighbor = fixture_paths(card)
        for path in (target, neighbor):
            path.rmdir()


def collect(state, evidence):
    from note_settings import EnrollmentStore
    from serial.tools.list_ports import comports
    import usb_sync as usb

    require((evidence / "fixture.json").is_file(), "Stage the fixture before collecting metrics.")
    record = EnrollmentStore(state, {}).devices().get(bench.DEV)
    require(record, "The development Note's USB pairing is required.")
    for _ in range(10):
        ports = [p.device for p in comports() if (p.vid, p.pid) == (0x303A, 0x1001)
                 and usb.usb_identity(p.serial_number) == bench.DEV]
        if len(ports) == 1:
            try:
                with usb._open_link(ports[0], record["id"]) as link:
                    with suppress(usb.UsbSyncError):
                        usb._expect_ok(link, "CLOSE")
                    usb._paired_session(link, (record["token"],))
                    try:
                        bench.check_target(usb._exchange(link, "BENCH status"), BUILD)
                        stamp, summary = bench._read_trace_page(link, usb, "summary", bench.TRACE_FIELDS["summary"])
                        released, release = bench._read_trace_page(link, usb, "release", bench.RELEASE_FIELDS)
                        if stamp != released or not (summary["saved"] and summary["note"] > 0
                                                    and summary["pcm"] and release["mic_stop"]):
                            raise OSError("The archive REC is still in progress.")
                        metrics = dict(boot=stamp[0], revision=stamp[1], summary=summary, release=release)
                        path = evidence / "rec-metrics.json"
                        if path.exists():
                            require(json.loads(path.read_text(encoding="utf8")) == metrics,
                                    "The saved REC metrics refer to a different recording.")
                        with suppress(usb.UsbReplyTimeout):
                            usb._expect_ok(link, "BENCH usb-storage")
                        if not path.exists():
                            synced_write(path, json.dumps(metrics, indent=2).encode("utf8"))
                        print("Retained metrics verified and SD mount requested.", flush=True)
                        return
                    finally:
                        with suppress(OSError, usb.UsbSyncError):
                            usb._expect_ok(link, "CLOSE")
            except (OSError, usb.UsbSyncError) as error:
                print(f"Waiting for the dev Note ({type(error).__name__}).", flush=True)
        time.sleep(3)
    raise OSError("The development Note did not return completed REC metrics.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("stage", "collect", "verify"))
    parser.add_argument("target", type=Path, help="FAT32 volume for stage/verify or paired USB state for collect")
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--clean", action="store_true", help="remove protected fixture files after verification")
    args = parser.parse_args()
    if args.mode == "collect":
        collect(args.target, args.evidence)
        return
    disk = volume(args.target)
    require(disk["serial"].upper() == "CE57D728", "The approved development card is required.")
    if args.mode == "stage":
        stage(args.target, args.evidence)
    else:
        verify(args.target, args.evidence, args.clean)


if __name__ == "__main__":
    main()
