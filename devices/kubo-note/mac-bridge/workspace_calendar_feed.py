"""Read-only Workspace views for a single opted-in paired Note."""
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from os import fstat
from pathlib import Path
import re
from threading import Event, Lock, Thread
from time import monotonic
from zoneinfo import ZoneInfo

from provider_task_views import AccessRevoked, TaskViews, TaskViewSnapshot, ViewSelection


_REFRESH_SECONDS = 120
WORKSPACE_REFRESH_SECONDS = 6
WORKSPACE_REFRESH_HEADER = "X-Pala-Workspace-Refresh"
_CALENDAR_DAYS = 14
_MAX_ROWS = 32
_NOTE_SERIAL = re.compile(r"(?:[0-9a-fA-F]{12}|(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})")


def matches_workspace_note(selected_id, paired_id):
    if not isinstance(selected_id, str) or not selected_id or not isinstance(paired_id, str):
        return False
    if selected_id == paired_id:
        return True
    return bool(_NOTE_SERIAL.fullmatch(selected_id) and _NOTE_SERIAL.fullmatch(paired_id) and
                selected_id.replace(":", "").lower() == paired_id.replace(":", "").lower())


def _display_text(text):
    printable = "".join(ch if ch.isprintable() else " " for ch in text)
    return " ".join(printable.split())[:100]


def calendar_payload(snapshot, *, include_saved=False):
    if snapshot.status == "unavailable":
        return {"status": "unavailable"}
    rows = []
    for item in snapshot.calendar:
        start = item.scheduled
        row = {
            "kind": item.kind,
            "title": _display_text(item.title),
            "start": start.isoformat(timespec="minutes")[:16] if isinstance(start, datetime) else start.isoformat(),
        }
        if item.ends:
            row["end"] = (item.ends.isoformat(timespec="minutes")[:16]
                          if isinstance(item.ends, datetime) else item.ends.isoformat())
        rows.append(row)
    payload = {
        "status": snapshot.status,
        "updated": int(snapshot.updated_at.timestamp()),
        "truncated": snapshot.calendar_truncated,
        "rows": rows,
    }
    if include_saved and snapshot.saved_items is not None:
        open_items = [item for item in snapshot.saved_items if not item.completed]
        payload["saved"] = {
            "title": _display_text(snapshot.saved_list_title),
            "truncated": snapshot.saved_items_truncated or len(open_items) > _MAX_ROWS,
            "rows": [{"title": _display_text(item.title), "completed": False}
                     for item in open_items[:_MAX_ROWS]],
        }
    return payload


def _read_grant_file(path):
    # Bind the reader to the bytes from this open file, even if the path is
    # replaced while credentials are being constructed.
    with path.open("rb") as grant:
        raw = grant.read()
        stat = fstat(grant.fileno())
    return raw, (stat.st_dev, stat.st_ino, stat.st_mtime_ns, sha256(raw).digest())


class WorkspaceCalendarFeed:
    def __init__(self, note_id, saved_list_id, reader, zone, *, grant_path=None, grant_revision=None):
        self.note_id = note_id
        self._saved_list_id = saved_list_id
        self._reader = reader
        self._grant_path = grant_path
        self._grant_revision = grant_revision
        if grant_path is not None and grant_revision is None:
            self._grant_revision = _read_grant_file(grant_path)[1]
        self._zone = ZoneInfo(zone)
        self._views = TaskViews()
        self._current = TaskViewSnapshot("unavailable")
        self._lock = Lock()
        self._next = 0
        self._reading = None
        self._day = None

    def _schedule(self, day, *, force=False):
        if self._reading is not None or (not force and day == self._day and monotonic() < self._next):
            return None
        if day != self._day:
            self._current = TaskViewSnapshot("unavailable")
        self._day = day
        done = self._reading = Event()
        try:
            Thread(target=self._refresh, args=(day, done), name="workspace-calendar", daemon=True).start()
        except RuntimeError:
            self._reading = None
            raise
        return done

    def _refresh(self, day, done):
        snapshot = TaskViewSnapshot("unavailable")
        try:
            from workspace_tasks_mcp import McpReadError

            try:
                selection = ViewSelection(self._reader.account_id(), self._saved_list_id, self._zone, day,
                                          day + timedelta(days=_CALENDAR_DAYS - 1), "primary")
                snapshot = self._reader.refresh(self._views, selection)
                if snapshot.saved_items is None:
                    self._views.select(None)
                    snapshot = TaskViewSnapshot("unavailable", denied=snapshot.denied or snapshot.status == "online")
            except AccessRevoked:
                self._views.select(None)
                snapshot = TaskViewSnapshot("unavailable", denied=True)
            except (McpReadError, OSError, TypeError, ValueError):
                self._views.select(None)
        finally:
            if self._grant_path is not None and getattr(self._reader, "refresh_rejected", False) is True:
                from google_store import workspace_reconnect
                workspace_reconnect(self._grant_path, self._grant_revision)
            with self._lock:
                grant = self.grant_status()
                if grant:
                    self._views.select(None)
                    snapshot = TaskViewSnapshot("unavailable", denied=grant == "denied")
                self._current = snapshot
                self._next = monotonic() + _REFRESH_SECONDS
                self._reading = None
                done.set()

    def _wait_for_refresh(self, timeout):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            with self._lock:
                day = datetime.now(self._zone).date()
                reading = self._reading or self._schedule(day, force=True)
                reading_day = self._day
            if not reading.wait(max(0, deadline - monotonic())):
                return False
            if reading_day == datetime.now(self._zone).date():
                return True
            # A read for yesterday must finish before this reader uses its
            # authorization session for today's date range.
        return False

    def grant_status(self):
        if self._grant_path is None:
            return None
        try:
            return "denied" if _read_grant_file(self._grant_path)[1] != self._grant_revision else None
        except FileNotFoundError:
            return "denied"
        except OSError:
            return "unavailable"

    def payload_for(self, note_id, *, include_saved=False, refresh_timeout=0):
        if not matches_workspace_note(self.note_id, note_id):
            return None
        denied = {"status": "denied" if refresh_timeout else "unavailable"}
        grant = self.grant_status()
        if grant:
            return denied if grant == "denied" else {"status": "unavailable"}
        if refresh_timeout:
            completed = self._wait_for_refresh(refresh_timeout)
            grant = self.grant_status()
            if grant or not completed:
                return denied if grant == "denied" else {"status": "unavailable"}
        now = datetime.now(self._zone)
        with self._lock:
            if not refresh_timeout:
                self._schedule(now.date())
            snapshot = self._current
            if snapshot.denied:
                return denied
            if snapshot.updated_at is None or self._day != now.date():
                return {"status": "unavailable"}
            age = now - snapshot.updated_at
            if not timedelta(0) <= age < timedelta(hours=24):
                return {"status": "unavailable"}
            if age >= timedelta(seconds=2 * _REFRESH_SECONDS):
                snapshot = replace(snapshot, status="offline")
            return calendar_payload(snapshot, include_saved=include_saved)


def configured_calendar_feed(state: Path, config):
    """Load the opt-in Stage 3 profile. The refresh grant stays on the Bridge."""
    from google.auth.transport.requests import AuthorizedSession
    from workspace_tasks_mcp import GoogleTasksMcp, InvalidWorkspaceGrantScope, parse_read_grant

    selection = config["workspace_calendar"]
    note_id = selection["note_id"]
    list_id = selection["saved_list_id"]
    if not isinstance(note_id, str) or not note_id or not isinstance(list_id, str) or not list_id:
        raise ValueError("The Workspace Calendar profile requires a paired Note and a Saved items list.")
    grant_path = state / "workspace-read-token.json"
    try:
        raw, revision = _read_grant_file(grant_path)
        credentials = parse_read_grant(raw, "primary")
    except (FileNotFoundError, InvalidWorkspaceGrantScope) as error:
        raise AccessRevoked("The Workspace read grant was removed or lacks the required scope.") from error
    return WorkspaceCalendarFeed(note_id, list_id, GoogleTasksMcp(AuthorizedSession(credentials)),
                                 selection.get("zone", "Europe/Bratislava"), grant_path=grant_path,
                                 grant_revision=revision)
