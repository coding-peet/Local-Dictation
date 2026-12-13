"""Stage the Windows Bridge runtime and shared settings page into an empty directory."""

import argparse
import hashlib
from pathlib import Path
import shutil


SOURCE = Path(__file__).resolve().parents[1]
PAGE = "pala_note/src/app/note_settings_page.inc"
# Only shipped runtime inputs. A developer checkout can contain private pairing
# headers, local profiles, virtual environments and captures beside these files.
MODULES = """
appointment_dates ask_kubo bluetooth_sync bridge bridge_activity bridge_discovery bridge_preferences
codex_usage google_docs google_store google_tasks holidays microsoft_store
note_archive note_bluetooth_pair note_settings note_transport note_web pair pala_google
pala_task_pilot provider_task_views recorder_delivery recording_parts speech_piper
usb_sync weather workspace_calendar_feed workspace_sync workspace_tasks_delivery workspace_tasks_mcp
""".split()


def stage(destination):
    files = [f"mac-bridge/{module}.py" for module in MODULES]
    files += ["mac-bridge/requirements.txt", "mac-bridge/speech.ps1", "mac-bridge/note_archive.html", PAGE]
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError("Choose a new or empty directory for the candidate.")
    lines = []
    for name in sorted(files):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCE / name, target)
        lines.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {name}")
    (destination / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    stage(parser.parse_args().destination)
