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
    """Sanitized failure. A failed check alone does not establish a rejected grant."""


class GoogleSignInRequired(GoogleSignInError):
    """The saved grant is missing, invalid or denied."""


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


def verify_workspace_read(raw, binding, *, saved_revision=None):
    from google.auth.transport.requests import AuthorizedSession
    from provider_task_views import AccessRevoked, ProviderOffline
    from workspace_tasks_mcp import GoogleTasksMcp, InvalidWorkspaceGrantScope, McpReadError, parse_read_grant

    try:
        credentials = parse_read_grant(raw, "primary")
    except InvalidWorkspaceGrantScope:
        raise GoogleSignInRequired("Saved items and Agenda require a dedicated read-only sign-in.") from None
    except (McpReadError, ValueError, TypeError):
        raise GoogleSignInRequired(_WORKSPACE_UNAVAILABLE) from None
    _, saved_list, zone, _ = binding
    reader = None
    try:
        with AuthorizedSession(credentials) as session:
            reader = GoogleTasksMcp(session)
            found_list = reader.check_view_access(saved_list, zone)
    except AccessRevoked:
        if saved_revision is not None and getattr(reader, "refresh_rejected", False) is True:
            from google_store import workspace_reconnect
            workspace_reconnect(STATE / "workspace-read-token.json", saved_revision)
        raise GoogleSignInRequired("Saved items and Agenda access was refused. Sign in again.") from None
    except ProviderOffline:
        raise GoogleSignInError(_WORKSPACE_UNAVAILABLE) from None
    if not found_list:
        raise GoogleSignInError("The selected Saved items list is unavailable. Check the Google account and list.")
    if workspace_binding() != binding:
        raise GoogleSignInError("The paired Note or list changed. Check the current selection and try again.")


def workspace_sign_in(*, enroll):
    from workspace_tasks_mcp import authorize_read_grant
    from workspace_calendar_feed import _read_grant_file
    from google_store import workspace_reconnect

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
                        workspace_reconnect(path, None)
                        break
                    except PermissionError as error:
                        # Windows readers may briefly open the old file without delete sharing.
                        if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                            raise
                        sleep(0.02 * 2 ** attempt)
        else:
            if not path.is_file():
                raise GoogleSignInRequired("Saved items and Agenda sign-in required.")
            raw, revision = _read_grant_file(path)
            verify_workspace_read(raw, binding, saved_revision=revision)
            if path.read_bytes() != raw:
                raise GoogleSignInError("Saved items and Agenda sign-in changed. Check again.")
        return _WORKSPACE_VERIFIED
    except GoogleSignInError:
        raise
    except Exception:
        message = ("Saved items and Agenda sign-in was not completed. Try again."
                   if enroll else _WORKSPACE_UNAVAILABLE)
        raise GoogleSignInError(message) from None


def _missing_calendar_consent(scopes):
    from google_store import CALENDAR_EVENTS_SCOPE, CALENDAR_LIST_READ_SCOPE, missing_google_scopes

    return missing_google_scopes(scopes, (CALENDAR_EVENTS_SCOPE, CALENDAR_LIST_READ_SCOPE))


_CALENDAR_CONSENT = ("Sign in to Google Calendar again and allow both permissions to view your calendar "
                     "list and manage events on calendars you own.")


def sign_in_to_google(provider):
    from google_store import IncompleteGoogleConsent, google_credentials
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
        credentials = google_credentials(STATE, interactive=True, scopes=scopes, token_name=token_name, reauthorize=True)
    except Exception as error:
        # OAuthlib reports a changed scope set on the exception. Never inspect
        # or forward its free-form message, which can include private details.
        if provider == "calendar":
            if isinstance(error, IncompleteGoogleConsent) or _missing_calendar_consent(getattr(error, "new_scope", None)):
                raise GoogleSignInError(_CALENDAR_CONSENT) from None
            if getattr(error, "error", None) == "access_denied":
                raise GoogleSignInError("Google Calendar access was denied. " + _CALENDAR_CONSENT) from None
        raise GoogleSignInError(f"{name} sign-in was not completed. Try again.") from None
    if provider == "calendar" and _missing_calendar_consent(getattr(credentials, "granted_scopes", None)):
        raise GoogleSignInError(_CALENDAR_CONSENT)
    return {"processing": processing_preferences(STATE)}


def check_google_sign_in(provider=None):
    from google.auth.exceptions import GoogleAuthError, RefreshError
    from googleapiclient.errors import HttpError
    from httplib2 import HttpLib2Error

    from google_store import CALENDAR_EVENTS_SCOPE
    from google_tasks import TASKS_SCOPE
    from pala_google import DestinationUnavailable, _api

    def grant_failure(error):
        # The provider wrapper uses account_unavailable for both rejected
        # refreshes and transient failures while opening a saved grant.
        if isinstance(error, RefreshError):
            if not error.retryable and any(isinstance(arg, dict) and arg.get("error") == "invalid_grant"
                                           for arg in error.args):
                return False
            return None
        return False if error is None or isinstance(error, (FileNotFoundError, ValueError)) else None

    def check(name, service, version, scope, token, request):
        if not (STATE / token).is_file():
            return f"{name} sign-in required.", False
        try:
            with _api(STATE, service, version, scope, token) as api:
                request(api).execute()
        except DestinationUnavailable as error:
            if error.reason_code == "account_unavailable":
                return f"{name} could not use the saved sign-in.", grant_failure(error.__cause__)
        except HttpError as error:
            if error.resp.status in (401, 403):
                details = getattr(error, "error_details", ())
                limited = isinstance(details, list) and any(
                    isinstance(item, dict) and item.get("reason") in
                    ("rateLimitExceeded", "userRateLimitExceeded", "dailyLimitExceeded", "quotaExceeded")
                    for item in details)
                return f"{name} access was refused.", None if limited else False
        except RefreshError as error:
            return f"{name} sign-in could not be verified.", grant_failure(error)
        except (GoogleAuthError, HttpLib2Error, OSError):
            pass
        else:
            return f"{name} sign-in verified.", True
        return f"{name} sign-in could not be verified.", None

    if provider not in (None, "tasks", "calendar"):
        raise ValueError(SettingsMessage.ErrUnknownOperation)
    statuses = []
    if provider in (None, "tasks"):
        statuses.append(check("Google Tasks", "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json",
                              lambda api: api.tasklists().get(tasklist="@default", fields="id")))
    if provider in (None, "calendar"):
        statuses.append(check("Google Calendar", "calendar", "v3", CALENDAR_EVENTS_SCOPE, "google-token.json",
                              lambda api: api.events().list(calendarId="primary", maxResults=1, fields="kind")))
    messages, results = zip(*statuses)
    verified = False if False in results else None if None in results else True
    return {"status": " ".join(messages), "verified": verified}


def check_codex_sign_in():
    from subprocess import TimeoutExpired

    from bridge import codex_command, codex_login_status

    unknown = {"status": "Could not verify Codex sign-in. Check the Codex CLI and try again.", "verified": None}
    try:
        result = codex_login_status(codex_command())
    except (OSError, RuntimeError, TimeoutExpired):
        return unknown

    # Codex can send status to either stream alongside diagnostics or a masked
    # API key. Match explicit status lines and keep both streams private.
    lines = {line.strip().lower() for stream in (result.stdout, result.stderr) for line in stream.splitlines()}
    chatgpt = b"logged in using chatgpt" in lines
    signed_out = bool(lines & {b"not logged in", b"signed out", b"logged out"})
    api_key = any(line == b"logged in using an api key" or line.startswith(b"logged in using an api key -")
                  for line in lines)
    if chatgpt and not (signed_out or api_key) and result.returncode == 0:
        return {"status": "Codex CLI is signed in with ChatGPT.", "verified": True}
    if not chatgpt and (signed_out or api_key):
        return {"status": "Run codex login and sign in with ChatGPT, then check again.", "verified": False}
    return unknown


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
            return {"status": str(error), "verified": False if isinstance(error, GoogleSignInRequired) else None}
        return {"status": status, "verified": True}
    if op == "bridge.processing.google.check":
        return check_google_sign_in(request.get("provider"))
    if op == "bridge.processing.codex.check":
        return check_codex_sign_in()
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
