"""Serve the same opt-in paired Workspace snapshot over Wi-Fi, USB and BLE."""

import json
from threading import Lock

from provider_task_views import AccessRevoked
from workspace_calendar_feed import WORKSPACE_REFRESH_SECONDS, configured_calendar_feed, matches_workspace_note


MAX_WORKSPACE_BYTES = 32768
UNAVAILABLE_SNAPSHOT = b'{"status":"unavailable"}'
UNSUPPORTED_SNAPSHOT = b'{"status":"unsupported"}'


class PairedWorkspaceSnapshot:
    def __init__(self, state, config):
        self._state = state
        self._config = config
        self._feed = None
        self._discard_previous = False
        self._lock = Lock()
        selection = config.get("workspace_calendar")
        self.note_id = selection.get("note_id") if isinstance(selection, dict) else None

    def payload_for(self, note_id, *, include_saved=False, refresh_timeout=0):
        if not matches_workspace_note(self.note_id, note_id):
            return None
        try:
            with self._lock:
                if self._feed is not None and self._feed.grant_status() == "denied":
                    self._feed = None
                    self._discard_previous = True
                if self._feed is None:
                    self._feed = configured_calendar_feed(self._state, self._config)
                feed = self._feed
            payload = feed.payload_for(self.note_id, include_saved=include_saved, refresh_timeout=refresh_timeout)
            with self._lock:
                if feed is not self._feed:
                    return self._missing()
                grant = feed.grant_status()
                if grant == "denied":
                    self._feed = None
                    self._discard_previous = True
                if grant or payload["status"] == "unavailable":
                    return self._missing()
                if refresh_timeout and payload["status"] in ("online", "offline"):
                    self._discard_previous = False
                return payload
        except AccessRevoked:
            with self._lock:
                return self._missing(revoked=bool(refresh_timeout))
        except (OSError, RuntimeError, TypeError, KeyError, ValueError):
            with self._lock:
                return self._missing()

    def _missing(self, *, revoked=False):
        # The Note keeps its old rows on unavailable and erases them on denied.
        return {"status": "denied" if revoked or self._discard_previous else "unavailable"}

    def read(self, note_id):
        payload = self.payload_for(note_id, include_saved=True, refresh_timeout=WORKSPACE_REFRESH_SECONDS)
        if payload is None:
            return UNSUPPORTED_SNAPSHOT
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")).encode("utf-8")
        except (TypeError, ValueError):
            return UNAVAILABLE_SNAPSHOT
        return encoded if len(encoded) <= MAX_WORKSPACE_BYTES else UNAVAILABLE_SNAPSHOT
