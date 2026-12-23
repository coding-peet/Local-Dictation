"""Read the paired development Note's diagnostic state or observe live events."""

import argparse
from contextlib import suppress
import json
from pathlib import Path
import re
import time

import stage2_bench as bench


BUILD = "2.0.0-stage3-trial2-diag15"
EVENT = re.compile(rb"\[S3DBG\] ([0-9]{1,10}) ([a-z-]{2,32}) ([0-9]{1,10})\r?\n")
COUNTERS = (
    "ms", "state", "panel", "usb", "usbAuth", "bleAuth", "wifiMode", "wifiStatus",
    "http", "hotspot", "sync", "working", "queueReady", "processing", "reset", "manual",
)
RECOVERY_COUNTERS = ("recovery", "monitor", "internalFree", "dmaBlock")
SCREENS = {"boot", "home", "sync", "rec", "companion-connecting", "companion", "calendar", "saved-items"}


def snapshot(reply):
    counters = COUNTERS if len(reply) == len(COUNTERS) + 3 else COUNTERS + RECOVERY_COUNTERS
    if reply[:2] != ["BENCH", "DIAG1"] or len(reply) != len(counters) + 3:
        raise ValueError("Unexpected diagnostic response.")
    fields = {}
    for item in reply[2:]:
        key, sep, value = item.partition("=")
        if not sep or key in fields:
            raise ValueError("Invalid diagnostic field.")
        if key == "screen" and value in SCREENS:
            fields[key] = value
        elif key in counters and re.fullmatch(r"[0-9]{1,10}", value):
            fields[key] = int(value)
        else:
            raise ValueError("Unexpected diagnostic field.")
    return fields


def main():
    from serial.tools.list_ports import comports
    from note_settings import EnrollmentStore
    import usb_sync as usb

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path, help="the existing paired development Bridge profile")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", type=int, metavar="SECONDS", default=0, help="print live events after the snapshot")
    mode.add_argument("--card", action="store_true", help="save the trace and enter USB card service")
    parser.add_argument("--press", choices=("upper", "lower", "triple", "companion", "ask-rec", "recover", "watchdog", "test-clip", "test-long"), help="queue a diagnostic gesture")
    args = parser.parse_args()
    if args.card and args.press:
        parser.error("--card and --press cannot be combined")
    if not 0 <= args.watch <= 900:
        parser.error("--watch must be between 0 and 900 seconds")
    peer = EnrollmentStore(args.state, {}).devices().get(bench.DEV)
    ports = [p.device for p in comports() if (p.vid, p.pid) == (0x303A, 0x1001)
             and usb.usb_identity(p.serial_number) == bench.DEV]
    if peer is None or len(ports) != 1:
        parser.error("The paired development Note was not found.")
    with usb._open_link(ports[0], peer["id"]) as link:
        usb._paired_session(link, (peer["token"],))
        try:
            bench.check_target(usb._exchange(link, "BENCH status"), BUILD)
            print(json.dumps(snapshot(usb._exchange(link, "BENCH diagnostic"))), flush=True)
            if args.press:
                usb._expect_ok(link, f"BENCH input {args.press}")
            if args.card:
                try:
                    usb._expect_ok(link, "BENCH usb-storage")
                except usb.UsbReplyTimeout:
                    print("USB detached before acknowledgement. Verify the development card when it appears.")
                return
        finally:
            with suppress(OSError, usb.UsbSyncError):
                usb._expect_ok(link, "CLOSE")
        deadline = time.monotonic() + args.watch
        pending = b""
        while time.monotonic() < deadline:
            pending += link.read_until(b"\n", 384 - len(pending))
            if pending.endswith(b"\n"):
                if event := EVENT.fullmatch(pending):
                    print(event[0].decode("ascii").rstrip(), flush=True)
                pending = b""
            elif len(pending) >= 384:
                # Ignore unrelated serial output without printing its content.
                pending = b""


if __name__ == "__main__":
    main()
