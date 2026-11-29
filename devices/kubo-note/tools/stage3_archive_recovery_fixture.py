"""Stage and verify archive recovery on the paired development Note's FAT32 card."""

import argparse
import json
import os
from pathlib import Path
import struct
import time

from stage3_archive_rec_fixture import JOURNAL, TRACE, checksum, fnv, synced_write
from stage3_archive_trial import volume
from stage3_capture_trial import require
from stage3_diagnostics import BUILD

MONTH = "208809"
NEIGHBOR = "208810"
MARKER = ".pala-stage3-archive-recovery-fixture-v1"


def stage(card, evidence, mode):
    target, neighbor = (card / "recordings" / month for month in (MONTH, NEIGHBOR))
    journal, marker = card / JOURNAL, card / MARKER
    pending = journal.with_name(journal.name + ".tmp")
    require(not any(path.exists() for path in (target, neighbor, journal, pending, marker, evidence)),
            "The recovery fixture, evidence folder or an archive job already exists.")
    evidence.mkdir()
    target.mkdir()
    neighbor.mkdir()

    stamp = int(time.time()) // 2 * 2 - 20
    files = [target / f"DELETE{i}.BIN" for i in range(8)]
    replacement = target / "REPLACE.BIN"
    records = []
    for file in [*files, replacement]:
        synced_write(file, ("Approved trial member: " + file.name + "\n").encode("ascii"))
        os.utime(file, (stamp, stamp))
        info = file.stat()
        records.append(struct.pack("<QQi64sI", info.st_size, int(info.st_mtime), 0,
                                   file.name.encode("ascii"), 0))

    size = replacement.stat().st_size
    with replacement.open("r+b") as output:
        output.write(b"x" * size)
        output.flush()
        os.fsync(output.fileno())
    os.utime(replacement, (stamp + 4, stamp + 4))
    require(replacement.stat().st_size == size and int(replacement.stat().st_mtime) != stamp,
            "The replacement must differ from the approved file in its timestamp.")
    added, adjacent = target / "ADDED.BIN", neighbor / "ADJACENT.BIN"
    for path in (added, adjacent):
        synced_write(path, b"Protected archive recovery fixture.\n")

    body = b"".join(records)
    digest = fnv(fnv(14695981039346656037, struct.pack("<II", int(MONTH), 0)), body)
    header = struct.pack("<IIIIQ", 0x31414C50, int(MONTH), 0, len(records), digest)
    manifest = {
        "mode": mode,
        "approved": [file.relative_to(card).as_posix() for file in files],
        "protected": {path.relative_to(card).as_posix(): checksum(path)
                      for path in (replacement, added, adjacent)},
    }
    synced_write(evidence / "fixture.json", json.dumps(manifest, indent=2).encode("utf8"))
    synced_write(pending, header + body)
    pending.rename(journal)
    synced_write(marker, f"DEV-ARCHIVE-{mode.upper()}-{MONTH}\n".encode("ascii"))
    print(f"Staged {len(files)} removable files and {len(manifest['protected'])} controls.", flush=True)


def verify(card, evidence, clean=False):
    manifest = json.loads((evidence / "fixture.json").read_text(encoding="utf8"))
    trace = (card / TRACE).read_text(encoding="utf8")
    rows = trace.splitlines()
    require(len(rows) > 2 and rows[0] == BUILD and "screen=home" in rows[1], "Unexpected recovery build or screen.")
    checkpoint = json.loads((evidence / "checkpoint.json").read_text(encoding="utf8"))
    mode = manifest["mode"]
    reboot = 3 if mode == "restart" else 1
    require(checkpoint["event"] == "archive-bench-cut-ready" and checkpoint["detail"] == int(mode == "restart"),
            "Missing matching pre-reset checkpoint.")
    if mode == "power":
        observed = json.loads((evidence / "power-cut-observation.json").read_text(encoding="utf8"))
        require(observed["passed"] and observed["last_unlink_seen"] == 1 and
                not observed["delete_completed_before_cut"] and
                0 < observed["unplug_after_cue_ms"] < 120_000,
                "No physical interruption was observed while deletion was paused.")
    require(any(row.endswith(f" boot-reset {reboot}") for row in rows[2:]), "Wrong reset reason.")
    require(mode != "restart" or any(row.endswith(" boot-rtc 0") for row in rows[2:]),
            "The automated restart did not exercise boot without the RTC anchor.")
    require(not any((card / path).exists() for path in (*manifest["approved"], JOURNAL, MARKER, JOURNAL + ".tmp")),
            "An approved archive member, journal or one-use marker remains.")
    require(all((card / path).is_file() and checksum(card / path) == digest
                for path, digest in manifest["protected"].items()), "An out-of-scope archive file changed.")
    result = {"mode": mode, "reset": reboot, "removed": len(manifest["approved"]),
              "protected": len(manifest["protected"]), "journal_cleared": True}
    synced_write(evidence / "recovered-trace.txt", trace.encode("utf8"))
    synced_write(evidence / "verified.json", json.dumps(result, indent=2).encode("utf8"))
    print(json.dumps(result), flush=True)
    if clean:
        expected = {card / path for path in manifest["protected"]}
        folders = {path.parent for path in expected}
        require(folders == {card / "recordings" / month for month in (MONTH, NEIGHBOR)} and
                {path for folder in folders for path in folder.iterdir()} == expected,
                "Unexpected entries prevent fixture cleanup.")
        for path in expected:
            path.unlink()
        for folder in folders:
            folder.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("restart", "power", "verify"))
    parser.add_argument("card", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--clean", action="store_true", help="remove only verified synthetic controls")
    args = parser.parse_args()
    card = args.card.resolve()
    disk = volume(card)
    require(disk["serial"].upper() == "CE57D728", "Unexpected test volume serial.")
    if args.action == "verify":
        verify(card, args.evidence, clean=args.clean)
    else:
        stage(card, args.evidence, args.action)


if __name__ == "__main__":
    main()
