"""Measure a paired Note's read-only archive protocol without saving any media."""
import argparse
import asyncio
import base64
import contextlib
from concurrent.futures import ThreadPoolExecutor
import getpass
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
from note_settings import EnrollmentStore
from note_web import read_object
from pair import STATE
from usb_sync import _expect_ok, _open_link, _paired_session, config_exchange, paired_config, usb_identity


def note_password(window):
    if not window:
        return getpass.getpass("Note password: ")
    from tkinter import Tk, simpledialog
    root = Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        password = simpledialog.askstring("Kubo Note · BLE",
                                      "Meranie archívu cez Bluetooth. Zadaj heslo Note:",
                                      show="*", parent=root)
        if password is None:
            raise SystemExit("BLE measurement cancelled.")
        return password
    finally:
        root.destroy()


def bench(link, token, wireless, args, password=None):
    started = time.perf_counter()
    _paired_session(link, (token,), settings=True)
    session = {}

    def request(op, **fields):
        reply = config_exchange(link, {"op": op, **session, **fields})
        if not reply["ok"]:
            raise RuntimeError(f"{op}: {reply.get('errorCode', 'device unavailable')}")
        return reply

    try:
        if wireless:
            state = config_exchange(link, {"op": "get", "pagedHealth": True})
            if state.get("access") == "locked":
                if not password:
                    raise RuntimeError("The BLE archive needs the Note password.")
                session["session"] = request("auth.login", password=password)["session"]
            elif not state["ok"]:
                raise RuntimeError("The Note is unavailable for settings.")
        password = None
        authorized_ms = round((time.perf_counter() - started) * 1000, 1)
        list_times = []
        month_times = []
        recording_times = []

        def pages(month):
            cursor = 0
            seen = set()
            while cursor is not None:
                if type(cursor) is not int or cursor < 0 or cursor in seen:
                    raise RuntimeError("Invalid archive cursor.")
                seen.add(cursor)
                start = time.perf_counter()
                page = request("archive.list", month=month, legacy=args.legacy, cursor=cursor)
                elapsed_ms = (time.perf_counter() - start) * 1000
                list_times.append(elapsed_ms)
                (recording_times if month else month_times).append(elapsed_ms)
                yield from page["items"]
                cursor = page["next"]

        months = sorted(pages(""), reverse=True)
        for month in months:
            match = next((row for row in pages(month) if row["text"] and
                          (args.note is None or row["id"] == args.note)), None)
            if match:
                break
        else:
            raise RuntimeError("No matching recording with a transcript in the requested archive.")

        report = {"transport": "BLE" if wireless else "USB", "serial": args.serial,
                  "note": match["id"], "month": month, "legacy": args.legacy, "authorization_ms": authorized_ms,
                  "month_list_ms": round(sum(month_times), 1),
                  "recording_list_first_ms": round(recording_times[0], 1),
                  "list_first_ms": round(list_times[0], 1),
                  "list_median_ms": round(statistics.median(list_times), 1),
                  "list_pages": len(list_times)}
        for kind in ("txt", "wav"):
            start = time.perf_counter()
            size = request("archive.stat", id=match["id"], kind=kind)["size"]
            if type(size) is not int or size < 0 or (kind == "wav" and size < 44):
                raise ValueError("Invalid archive file size.")
            wanted = min(size, args.wav_limit) if kind == "wav" and args.wav_limit else size
            block = 300 if wireless else 2304
            digest = hashlib.sha256()
            # Also compare a fixed prefix across transports if BLE uses a sample.
            prefix = hashlib.sha256()
            first = None
            offset = 0
            while offset < wanted:
                count = min(wanted - offset, block)
                try:
                    reply = request("archive.read", id=match["id"], kind=kind,
                                    offset=offset, length=count)
                except (OSError, RuntimeError) as error:
                    raise RuntimeError(f"{kind} read failed at byte {offset} of {size}") from error
                chunk = base64.b64decode(reply["data"], validate=True)
                if len(chunk) != count:
                    raise ValueError("Short archive read.")
                if first is None:
                    first = time.perf_counter()
                    if kind == "wav":
                        if chunk[:4] != b"RIFF" or chunk[8:12] != b"WAVE":
                            raise ValueError("Invalid WAV header.")
                        byte_rate = int.from_bytes(chunk[28:32], "little")
                        if byte_rate:
                            report["wav_required_KiB_per_s"] = round(byte_rate / 1024, 2)
                            report["recording_seconds"] = round((size - 44) / byte_rate, 3)
                prefix.update(chunk[:max(0, 32768 - offset)])
                digest.update(chunk)
                offset += len(chunk)
            elapsed = time.perf_counter() - start
            report[kind] = {"total_bytes": size, "read_bytes": offset, "seconds": round(elapsed, 4),
                            "first_ms": round((first - start) * 1000, 1) if first else None,
                            "KiB_per_s": round(offset / 1024 / elapsed, 2),
                            "sha256": digest.hexdigest(), "prefix_bytes": min(32768, offset),
                            "prefix_sha256": prefix.hexdigest()}
        return report
    finally:
        with contextlib.suppress(OSError, RuntimeError):
            _expect_ok(link, "CLOSE")


def run_ble_measurement(measurement):
    # Tk can leave the Windows UI thread in a single-threaded COM apartment.
    # WinRT needs a thread that can dispatch callbacks after the dialog closes.
    with ThreadPoolExecutor(max_workers=1) as worker:
        return worker.submit(asyncio.run, measurement).result()


async def bench_ble(tag, token, args, password):
    from bleak import BleakClient, BleakScanner
    from bluetooth_sync import BleLink, SERVICE, require_note_gatt

    start = time.perf_counter()
    target = await BleakScanner.find_device_by_filter(
        lambda _, adv: adv.service_data.get(SERVICE) == b"P" + tag, timeout=30)
    if target is None:
        raise RuntimeError("The selected Note did not advertise its Bluetooth settings window.")
    async with BleakClient(target, services=[SERVICE], timeout=18,
                           winrt={"use_cached_services": False}) as client:
        require_note_gatt(client)
        link = BleLink(client, asyncio.get_running_loop())
        await asyncio.wait_for(link.initialize(token), 10)
        connect_ms = round((time.perf_counter() - start) * 1000, 1)
        result = await asyncio.to_thread(bench, link, token, True, args, password)
        return dict(result, discovery_and_connection_ms=connect_ms, mtu=client.mtu_size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Paired Note USB serial number.")
    parser.add_argument("--transport", required=True, choices=["USB", "BLE"])
    parser.add_argument("--legacy", action="store_true", help="Read the earlier recordings root.")
    parser.add_argument("--note", type=int, help="Use the same recording for a repeat.")
    parser.add_argument("--wav-limit", type=int, default=0, help="Read only this WAV prefix (0 reads all).")
    parser.add_argument("--open-ble", action="store_true", help="Open the settings window over paired USB.")
    parser.add_argument("--password-window", action="store_true", help="Use a local masked BLE password dialog.")
    parser.add_argument("--output", type=Path, help="Write timings and checksums, excluding media contents.")
    args = parser.parse_args()
    args.serial = usb_identity(args.serial)
    if args.wav_limit < 0 or 0 < args.wav_limit < 44 or not args.serial:
        parser.error("Provide a valid Note serial and a WAV limit of zero or at least 44 bytes.")
    store = EnrollmentStore(STATE, read_object(STATE / "config.json"))
    matches = [t for key, t in store.tokens().items() if usb_identity(key) == args.serial]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one pairing for this serial.")
    token = matches[0]
    enrolled = store.devices().get(args.serial, {})
    password = note_password(args.password_window) if args.transport == "BLE" else None
    if args.transport == "USB" or args.open_ble:
        from serial.tools.list_ports import comports
        deadline = time.monotonic() + 30
        while True:
            ports = [p.device for p in comports() if (p.vid, p.pid) == (0x303a, 0x1001)
                     and usb_identity(p.serial_number) == args.serial]
            if len(ports) == 1:
                break
            if len(ports) > 1 or time.monotonic() >= deadline:
                raise RuntimeError("Connect the selected Note by USB and wake it with the lower button.")
            time.sleep(.4)
        with _open_link(ports[0], enrolled.get("id")) as link:
            if args.transport == "USB":
                result = bench(link, token, False, args)
            elif not paired_config(link, token, {"op": "pair.enableBle"})["ok"]:
                raise RuntimeError("The Note could not open its Bluetooth window.")
    if args.transport == "BLE":
        from bluetooth_sync import identity
        tag = bytes.fromhex(enrolled["advertiser"]) if enrolled else identity(token)
        result = run_ble_measurement(bench_ble(tag, token, args, password))
    payload = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)


if __name__ == "__main__":
    main()
