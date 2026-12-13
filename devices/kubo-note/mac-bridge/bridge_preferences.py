"""Bounded local command for the desktop Bridge settings."""
from contextlib import closing
import json
import sqlite3
import sys
from time import sleep
from zoneinfo import ZoneInfo

from note_web import (SettingsMessage, atomic_write, bridge_preferences, patch_bridge_preferences,
                      processing_preferences, read_object, save_bridge_name, save_processing_preferences)
from pair import STATE


class GoogleSignInError(ValueError):
    pass


_WORKSPACE_VERIFIED = "Saved items and Agenda access verified."
_WORKSPACE_UNAVAILABLE = "Saved items and Agenda access could not be verified. Try again."


def workspace_binding():
    from workspace_calendar_feed import matches_workspace_note

    config = read_object(STATE / "config.json")
    selection = config.get("workspace_calendar") or {}
    pairs = config.get("device_tokens") or {}
    if isinstance(selection, dict) and isinstance(pairs, dict):
        note = selection.get("note_id")
        saved_list = selection.get("saved_list_id")
        matched = [token for device, token in pairs.items()
                   if isinstance(token, str) and token and matches_workspace_note(note, device)]
        if len(matched) == 1 and isinstance(saved_list, str) and saved_list.strip():
            return note, saved_list, ZoneInfo(selection.get("zone", "Europe/Bratislava")), matched[0]
    raise GoogleSignInError("Configure the paired Note and its Saved items list in the Bridge profile first.")


def verify_workspace_read(raw, binding):
    from google.auth.transport.requests import AuthorizedSession
    from provider_task_views import AccessRevoked, ProviderOffline
    from workspace_tasks_mcp import GoogleTasksMcp, InvalidWorkspaceGrantScope, parse_read_grant

    try:
        credentials = parse_read_grant(raw, "primary")
    except InvalidWorkspaceGrantScope:
        raise GoogleSignInError("Saved items and Agenda require a dedicated read-only sign-in.") from None
    _, saved_list, zone, _ = binding
    try:
        with AuthorizedSession(credentials) as session:
            found_list = GoogleTasksMcp(session).check_view_access(saved_list, zone)
    except AccessRevoked:
        raise GoogleSignInError("Saved items and Agenda access was refused. Sign in again.") from None
    except ProviderOffline:
        raise GoogleSignInError(_WORKSPACE_UNAVAILABLE) from None
    if not found_list:
        raise GoogleSignInError("The selected Saved items list is unavailable. Check the Google account and list.")
    if workspace_binding() != binding:
        raise GoogleSignInError("The paired Note or list changed. Check the current selection and try again.")


def workspace_sign_in(*, enroll):
    from workspace_tasks_mcp import authorize_read_grant

    path = STATE / "workspace-read-token.json"
    try:
        binding = workspace_binding()
        if enroll:
            if binding[1] == "~default":
                raise GoogleSignInError("Select an account-specific Saved items list before signing in.")
            client = STATE / "workspace-tasks-client.json"
            if not client.is_file():
                raise GoogleSignInError("The dedicated Workspace OAuth client is missing from the Bridge profile.")
            # Other sign-in windows cannot install an earlier consent over this one.
            # Normal readers continue using the previous grant during browser consent.
            with closing(sqlite3.connect(path.with_suffix(".login.sqlite"), timeout=0)) as lock:
                lock.execute("BEGIN IMMEDIATE")
                credentials = authorize_read_grant(client, "primary", renewable=True)
                if not credentials.refresh_token:
                    raise GoogleSignInError("Google did not grant offline access for Saved items and Agenda.")
                raw = credentials.to_json(strip=("token", "expiry")).encode("utf-8")
                verify_workspace_read(raw, binding)
                saved = json.loads(raw)
                for attempt in range(6):
                    try:
                        atomic_write(path, saved)
                        break
                    except PermissionError as error:
                        # Windows readers may briefly open the old file without delete sharing.
                        if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                            raise
                        sleep(0.02 * 2 ** attempt)
        else:
            if not path.is_file():
                raise GoogleSignInError("Saved items and Agenda sign-in required.")
            raw = path.read_bytes()
            verify_workspace_read(raw, binding)
            if path.read_bytes() != raw:
                raise GoogleSignInError("Saved items and Agenda sign-in changed. Check again.")
        return _WORKSPACE_VERIFIED
    except GoogleSignInError:
        raise
    except Exception:
        message = ("Saved items and Agenda sign-in was not completed. Try again."
                   if enroll else _WORKSPACE_UNAVAILABLE)
        raise GoogleSignInError(message) from None


def sign_in_to_google(provider):
    from google_store import google_credentials
    from google_tasks import TASKS_SCOPE

    if provider == "workspace":
        processing = processing_preferences(STATE)
        status = workspace_sign_in(enroll=True)
        return {"processing": {**processing, "workspaceLoginConfigured": True}, "workspaceStatus": status}
    if provider == "tasks":
        name, scopes, token_name = "Google Tasks", [TASKS_SCOPE], "google-tasks-token.json"
    elif provider == "calendar":
        name, scopes, token_name = "Google Calendar", None, "google-token.json"
    else:
        raise ValueError(SettingsMessage.ErrUnknownOperation)
    try:
        google_credentials(STATE, interactive=True, scopes=scopes, token_name=token_name, reauthorize=True)
    except Exception as error:
        raise GoogleSignInError(f"{name} sign-in was not completed. Try again.") from error
    return {"processing": processing_preferences(STATE)}


def check_google_sign_in(provider=None):
    from google.auth.exceptions import GoogleAuthError
    from googleapiclient.errors import HttpError
    from httplib2 import HttpLib2Error

    from google_store import CALENDAR_EVENTS_SCOPE
    from google_tasks import TASKS_SCOPE
    from pala_google import DestinationUnavailable, _api

    def check(name, service, version, scope, token, request):
        if not (STATE / token).is_file():
            return f"{name} sign-in required."
        try:
            with _api(STATE, service, version, scope, token) as api:
                request(api).execute()
        except DestinationUnavailable as error:
            if error.reason_code == "account_unavailable":
                return f"{name} could not use the saved sign-in."
        except HttpError as error:
            if error.resp.status in (401, 403):
                return f"{name} access was refused."
        except (GoogleAuthError, HttpLib2Error, OSError):
            pass
        else:
            return f"{name} sign-in verified."
        return f"{name} sign-in could not be verified."

    if provider not in (None, "tasks", "calendar"):
        raise ValueError(SettingsMessage.ErrUnknownOperation)
    statuses = []
    if provider in (None, "tasks"):
        statuses.append(check("Google Tasks", "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json",
                              lambda api: api.tasklists().get(tasklist="@default", fields="id")))
    if provider in (None, "calendar"):
        statuses.append(check("Google Calendar", "calendar", "v3", CALENDAR_EVENTS_SCOPE, "google-token.json",
                              lambda api: api.events().list(calendarId="primary", maxResults=1, fields="kind")))
    return {"status": " ".join(statuses)}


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
    if op == "bridge.processing.google.login":
        return sign_in_to_google(request.get("provider"))
    if op == "bridge.workspace.check":
        try:
            status = workspace_sign_in(enroll=False)
        except GoogleSignInError as error:
            status = str(error)
        return {"status": status}
    if op == "bridge.processing.google.check":
        return check_google_sign_in(request.get("provider"))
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
    except GoogleSignInError as error:
        reply = {"ok": False, "error": str(error)}
    except ValueError as error:
        cause = error.args[0] if error.args else None
        message = cause.value if isinstance(cause, SettingsMessage) else "Check the Bridge settings and try again."
        reply = {"ok": False, "error": message}
    except OSError:
        reply = {"ok": False, "error": "The Bridge settings could not be accessed. Try again."}
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == "__main__":
    main()
