"""Exercise the served page in a separate process with only staged Bridge source."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.request import urlopen


NOTE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NOTE / "tools"))
from prepare_stage3_bridge import PAGE, stage


def check(candidate):
    candidate = candidate.resolve()
    bridge_dir = candidate / "mac-bridge"
    sys.path.insert(0, str(bridge_dir))
    import bridge
    import bluetooth_sync
    import note_archive
    import note_web
    import usb_sync

    for module in (bridge, bluetooth_sync, note_archive, note_web, usb_sync):
        if Path(module.__file__).resolve().parent != bridge_dir:
            raise AssertionError(f"{module.__name__} was loaded outside the candidate.")
    if note_web.PAGE != candidate / PAGE:
        raise AssertionError("Settings are not read from the candidate page.")
    manifest = (candidate / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    present = {path.relative_to(candidate).as_posix()
               for path in candidate.rglob("*") if path.is_file()}
    expected = {"SHA256SUMS"}
    for row in manifest:
        digest, filename = row.split("  ", 1)
        if filename in expected or filename not in present:
            raise AssertionError(f"Invalid manifest entry: {filename}")
        expected.add(filename)
        for root in (candidate, NOTE):
            if hashlib.sha256((root / filename).read_bytes()).hexdigest() != digest:
                raise AssertionError(f"Manifest digest differs from {root / filename}")
    if present != expected:
        raise AssertionError("Unexpected files in the package.")

    device = {"name": "Kubo", "language": "sk"}
    saved = []

    def route(data):
        if data["op"] == "get":
            return {"ok": True, "transport": "USB", "_selectedDevice": "fixture-note",
                    "device": device.copy(), "wifi": [], "peers": [], "capabilities": {}}
        if data["op"] == "settings.save" and data.get("_target") == "fixture-note":
            device["language"] = data["language"]
            saved.append(device["language"])
            return {"ok": True}
        raise AssertionError(data["op"])

    def unexpected_archive_session(*args):
        raise AssertionError("Opening the archive page must not start a USB transfer.")

    archive = note_archive.UsbArchive(unexpected_archive_session)
    with note_web.SettingsHTTPServer(route, note_web.settings_page(), archive=archive) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with urlopen(server.origin + "/archive", timeout=5) as response:
                if response.read() != (bridge_dir / "note_archive.html").read_bytes():
                    raise AssertionError("The package did not serve its own archive page.")
            subprocess.run(["node", "--test", "--test-isolation=none",
                            "--test-name-pattern=packaged Bridge serves", str(NOTE / "tests/test_note_trash_web.js")],
                           env={**os.environ, "PALA_TEST_PACKAGED_ORIGIN": server.origin},
                           check=True, timeout=30)
        finally:
            server.shutdown()
            worker.join()
    if saved != ["en", "sk"]:
        raise AssertionError(f"Unexpected settings writes: {saved}")


class PackagedBridgeTests(unittest.TestCase):
    def test_staged_runtime_serves_both_languages(self):
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "bridge"
            stage(candidate)
            subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), str(candidate)],
                           check=True, timeout=60, cwd=tmp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    check(parser.parse_args().candidate)
