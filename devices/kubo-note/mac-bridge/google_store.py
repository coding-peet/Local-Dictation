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


def google_credentials(state, interactive=False, *, scopes=None,
                       token_name="google-token.json", client_path=None):
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    if scopes is None:
        scopes = ["https://www.googleapis.com/auth/calendar.events.owned"]
    path = state / token_name

    def load():
        try:
            return Credentials.from_authorized_user_file(str(path), scopes)
        except FileNotFoundError:
            return None

    creds = load()
    if creds and creds.valid:
        return creds
    if creds is None and not interactive:
        raise RuntimeError("Spusť bridge.py --google-login.")

    # A Bridge, watcher and Web Companion can all use the same rotating refresh token.
    # SQLite releases the per-token lock automatically if its owner exits.
    with closing(sqlite3.connect(path.with_name(path.name + ".lock.sqlite"), timeout=30)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        creds = load()
        if creds and creds.valid:
            return creds
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as error:
                revoked = any(isinstance(arg, dict) and arg.get("error") == "invalid_grant"
                              for arg in error.args)
                if not interactive or not revoked or error.retryable:
                    raise
                creds = None
        if not creds or not creds.valid:
            if not interactive:
                raise RuntimeError("Spusť bridge.py --google-login.")
            config = client_path if client_path is not None else state / "google-client.json"
            flow = InstalledAppFlow.from_client_secrets_file(str(config), scopes)
            creds = flow.run_local_server(port=0)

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


def apply_google(config, state, action, key, *, write=True, credentials=None):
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
            if err.resp.status != 409:
                raise
    saved = events.get(calendarId=config["calendar"], eventId=body["id"]).execute()
    if (saved.get("id") != body["id"] or saved.get("summary") != action["title"] or
            saved.get("status") == "cancelled"):
        raise RuntimeError("Google Calendar did not confirm the saved event.")
    for field, key in (("start", "due"), ("end", "end")):
        value = datetime.fromisoformat(saved[field]["dateTime"])
        if value.tzinfo is None or value.astimezone(zone).replace(tzinfo=None) != datetime.fromisoformat(action[key]):
            raise RuntimeError("Google Calendar did not confirm the selected interval.")
    if "reminders" in body:
        reminders = saved.get("reminders") or {}
        if reminders.get("useDefault") is not False or body["reminders"]["overrides"][0] not in reminders.get("overrides", []):
            raise RuntimeError("Google Calendar did not confirm the requested reminder.")
