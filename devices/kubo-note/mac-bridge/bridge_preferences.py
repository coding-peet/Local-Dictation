"""Bounded local command for the desktop Bridge-name control."""
import json
import sys

from note_web import SettingsMessage, save_bridge_name
from pair import STATE


def legacy_settings():
    from bridge import local_dictation_settings
    return local_dictation_settings()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        raw = sys.stdin.buffer.read(2049)
        if len(raw) > 2048:
            raise ValueError("The Bridge name request is too large.")
        request = json.loads(raw)
        if not isinstance(request, dict):
            raise ValueError("Provide a Bridge name.")
        saved = save_bridge_name(STATE, request.get("name"), legacy_settings())
        reply = {"ok": True, "bridge": saved}
    except ValueError as error:
        cause = error.args[0] if error.args else None
        message = cause.value if isinstance(cause, SettingsMessage) else "Provide a valid Bridge name."
        reply = {"ok": False, "error": message}
    except OSError:
        reply = {"ok": False, "error": "The Bridge name could not be saved. Try again."}
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == "__main__":
    main()
