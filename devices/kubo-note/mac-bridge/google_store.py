"""Personal appointments in the paired user's Google Calendar."""
from contextlib import closing
from datetime import datetime
import hashlib
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo


CALENDAR_EVENTS_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
CALENDAR_LIST_READ_SCOPE = "https://www.googleapis.com/auth/calendar.calendarlist.readonly"


def update_reconnect_marker(path, required):
    """Report a rejected grant without storing account data or blocking delivery."""
    service = {"google-token.json": "calendar", "google-tasks-token.json": "tasks",
               "workspace-read-token.json": "workspace"}.get(path.name)
    if service is None:
        return
    marker = path.with_name(f"google-{service}-reconnect.required")
    try:
        if required:
            marker.touch(exist_ok=False)
        else:
            marker.unlink(missing_ok=True)
    except OSError:
        pass  # The sign-in result takes precedence over the optional local indicator.


def workspace_reconnect(path, rejected_revision):
    """Do not let a late response from an old reader invalidate a new login."""
    from workspace_calendar_feed import _read_grant_file

    if rejected_revision is None:
        update_reconnect_marker(path, False)
        return
    try:
        # Serialize with the final replacement in interactive Workspace login.
        with closing(sqlite3.connect(path.with_suffix(".login.sqlite"), timeout=0)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            if _read_grant_file(path)[1] == rejected_revision:
                update_reconnect_marker(path, True)
    except (OSError, sqlite3.Error):
        pass


def missing_google_scopes(granted, requested):
    if isinstance(granted, str):
        granted = granted.split()
    if not isinstance(granted, (tuple, list, set, frozenset)) or not all(isinstance(s, str) for s in granted):
        return False  # Some Google clients omit granted_scopes when all requested scopes were issued.
    return not set(requested).issubset(granted)


class IncompleteGoogleConsent(RuntimeError):
    """No changes were made to the previous sign-in."""


def google_credentials(state, interactive=False, *, scopes=None,
                       token_name="google-token.json", client_path=None, reauthorize=False):
    if reauthorize and not interactive:
        raise ValueError("Reauthorization requires an interactive sign-in.")
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    login_scopes = [CALENDAR_EVENTS_SCOPE, CALENDAR_LIST_READ_SCOPE] if scopes is None else scopes
    path = state / token_name

    def load():
        try:
            # Calendar health checks also open this file. Keep the scopes the user
            # actually granted across refreshes and request metadata only at consent.
            saved_scopes = None if token_name == "google-token.json" else scopes
            return Credentials.from_authorized_user_file(str(path), saved_scopes)
        except FileNotFoundError:
            return None

    def sign_in():
        config = client_path if client_path is not None else state / "google-client.json"
        flow = InstalledAppFlow.from_client_secrets_file(str(config), login_scopes)
        if reauthorize:
            credentials = flow.run_local_server(port=0, authorization_prompt_message=None,
                                                timeout_seconds=240, prompt="consent select_account")
        else:
            credentials = flow.run_local_server(port=0)
        # Some clients return a partial grant instead of raising a scope warning.
        # Reject it before taking the write lock or replacing a working grant.
        if missing_google_scopes(getattr(credentials, "granted_scopes", None), login_scopes):
            raise IncompleteGoogleConsent("Some requested permissions were not granted.")
        return credentials

    # Keep the existing grant available while the user is in the browser.
    new_grant = sign_in() if reauthorize else None
    if reauthorize and (not new_grant.valid or not new_grant.refresh_token):
        raise RuntimeError("Google did not grant offline access.")

    creds = None if reauthorize else load()
    if creds and creds.valid:
        return creds
    if creds is None and not interactive:
        raise RuntimeError("Spusť bridge.py --google-login.")

    # A Bridge, watcher and Web Companion can all use the same rotating refresh token.
    # SQLite releases the per-token lock automatically if its owner exits.
    with closing(sqlite3.connect(path.with_name(path.name + ".lock.sqlite"), timeout=30)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        creds = new_grant if reauthorize else load()
        if not reauthorize and creds and creds.valid:
            return creds
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as error:
                revoked = any(isinstance(arg, dict) and arg.get("error") == "invalid_grant"
                              for arg in error.args)
                if revoked and not error.retryable:
                    update_reconnect_marker(path, True)
                if not interactive or not revoked or error.retryable:
                    raise
                creds = None
        if not reauthorize and (not creds or not creds.valid):
            if not interactive:
                raise RuntimeError("Spusť bridge.py --google-login.")
            creds = sign_in()

        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=path.name + ".", suffix=".tmp", delete=False) as output:
                temp = Path(output.name)
                output.write(creds.to_json())
                output.flush()
                os.fsync(output.fileno())
            for attempt in range(6):
                try:
                    os.replace(temp, path)
                    update_reconnect_marker(path, False)
                    break
                except PermissionError as error:
                    # Windows readers may briefly hold the old file without delete sharing.
                    if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                        raise
                    time.sleep(0.02 * 2 ** attempt)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return creds


def verified_calendar(credentials, selected):
    """Resolve the signed-in account's primary calendar and the owned destination."""
    from googleapiclient.discovery import build

    with closing(build("calendar", "v3", credentials=credentials, cache_discovery=False)) as api:
        if CALENDAR_LIST_READ_SCOPE in (credentials.scopes or ()):
            def lookup(calendar):
                return api.calendarList().get(calendarId=calendar, fields="id,primary,accessRole").execute()

            primary = lookup("primary")
            if primary.get("primary") is not True or primary.get("accessRole") != "owner":
                raise ValueError("The primary calendar could not be verified.")
            account = primary.get("id")
            target = primary if selected in ("primary", account) else lookup(selected)
            if target.get("accessRole") != "owner" or (selected != "primary" and target.get("id") != selected):
                raise ValueError("The selected owned calendar could not be verified.")
            calendar = target.get("id")
        else:
            # Early events-only grants cannot read CalendarList. Google marks the
            # organizer as self when it is the calendar on which the event appears.
            events = api.events()
            page = events.list(calendarId="primary", maxResults=100,
                               fields="accessRole,items(organizer(self,email))").execute()
            organizers = {item["organizer"].get("email") for item in page.get("items", [])
                          if (item.get("organizer") or {}).get("self") is True}
            if page.get("accessRole") != "owner" or len(organizers) != 1:
                raise ValueError("Sign in to Calendar again to verify the primary calendar.")
            account, = organizers
            calendar = account if selected == "primary" else selected
            if calendar != account and events.list(calendarId=calendar, maxResults=1,
                                                    fields="accessRole").execute().get("accessRole") != "owner":
                raise ValueError("The selected owned calendar could not be verified.")
        if not all(isinstance(value, str) and value.strip() == value and value and value != "primary"
                   for value in (account, calendar)):
            raise ValueError("Google did not identify a concrete calendar.")
        return account, calendar


class CalendarInsertDenied(RuntimeError):
    """Google refused the insert itself, before there could be an event to read."""


def apply_google(config, state, action, key, *, write=True, credentials=None, expected_creator=None):
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError

    if credentials is None:
        credentials = google_credentials(state)
    events = build("calendar", "v3", credentials=credentials, cache_discovery=False).events()
    zone = ZoneInfo(config.get("timezone", "Europe/Bratislava"))
    body = {"id": hashlib.sha256(key.encode()).hexdigest(), "summary": action["title"],
            "start": {"dateTime": action["due"] + ":00", "timeZone": zone.key},
            "end": {"dateTime": action["end"] + ":00", "timeZone": zone.key}}
    if action["minutes"] >= 0:
        body["reminders"] = {"useDefault": False, "overrides": [
            {"method": "popup", "minutes": min(40320, action["minutes"])}]}
    if write:
        try:
            events.insert(calendarId=config["calendar"], body=body).execute()
        except HttpError as err:
            if err.resp.status in (401, 403, 429):
                raise CalendarInsertDenied("Google refused the Calendar insert.") from err
            if err.resp.status != 409:
                raise
    saved = events.get(calendarId=config["calendar"], eventId=body["id"]).execute()
    if (saved.get("id") != body["id"] or saved.get("summary") != action["title"] or
            saved.get("status") == "cancelled"):
        raise RuntimeError("Google Calendar did not confirm the saved event.")
    if expected_creator is not None:
        creator = saved.get("creator") or {}
        organizer = saved.get("organizer") or {}
        if (creator.get("email") != expected_creator or organizer.get("self") is not True
                or organizer.get("email") != config["calendar"]):
            raise RuntimeError("The original Calendar creator and destination could not be verified.")
    for field, key in (("start", "due"), ("end", "end")):
        value = datetime.fromisoformat(saved[field]["dateTime"])
        if value.tzinfo is None or value.astimezone(zone).replace(tzinfo=None) != datetime.fromisoformat(action[key]):
            raise RuntimeError("Google Calendar did not confirm the selected interval.")
    if "reminders" in body:
        reminders = saved.get("reminders") or {}
        if reminders.get("useDefault") is not False or body["reminders"]["overrides"][0] not in reminders.get("overrides", []):
            raise RuntimeError("Google Calendar did not confirm the requested reminder.")
