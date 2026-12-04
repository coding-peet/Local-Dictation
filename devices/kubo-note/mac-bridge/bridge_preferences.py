"""Bounded local command for the desktop Bridge settings."""
import json
import sys

from note_web import (SettingsMessage, bridge_preferences, patch_bridge_preferences,
                      processing_preferences, save_bridge_name, save_processing_preferences)
from pair import STATE


def legacy_settings():
    from bridge import local_dictation_settings
    return local_dictation_settings()


def dispatch(request):
    op = request.get("op")
    if op == "get":
        return {"bridge": bridge_preferences(STATE, legacy_settings()),
                "processing": processing_preferences(STATE)}
    if op == "bridge.save":
        return {"bridge": patch_bridge_preferences(STATE, request.get("changes"), legacy_settings())}
    if op == "bridge.processing.save":
        return {"processing": save_processing_preferences(
            STATE, request.get("mode"), request.get("taskList"), request.get("calendarId"))}
    if op == "bridge.processing.check":
        from bridge import codex_command, require_chatgpt_login
        from subprocess import TimeoutExpired

        try:
            require_chatgpt_login(codex_command())
        except (OSError, RuntimeError, TimeoutExpired) as error:
            raise ValueError(SettingsMessage.ErrCodexLoginRequired) from error
        return {}
    if op is None:  # Older Local Dictation builds send a name-only request.
        return {"bridge": save_bridge_name(STATE, request.get("name"), legacy_settings())}
    raise ValueError(SettingsMessage.ErrUnknownOperation)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        max_request_bytes = 4096
        raw = sys.stdin.buffer.read(max_request_bytes + 1)
        if len(raw) > max_request_bytes:
            raise ValueError("The Bridge settings request is too large.")
        request = json.loads(raw)
        if not isinstance(request, dict):
            raise ValueError("Provide Bridge settings.")
        reply = {"ok": True, **dispatch(request)}
    except ValueError as error:
        cause = error.args[0] if error.args else None
        message = cause.value if isinstance(cause, SettingsMessage) else "Check the Bridge settings and try again."
        reply = {"ok": False, "error": message}
    except OSError:
        reply = {"ok": False, "error": "The Bridge settings could not be accessed. Try again."}
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == "__main__":
    main()
