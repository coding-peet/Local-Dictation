"""Route one already transcribed Kubo Note recording to approved Google targets."""
import argparse
import contextlib
from collections import Counter
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
import unicodedata
from typing import Callable
from zoneinfo import ZoneInfo

from appointment_dates import recording_time
from bridge_activity import BridgeActivity
from google_tasks import TASKS_SCOPE, items


SLOVAK_FOLD = str.maketrans(
    "áäčďéíĺľňóôŕšťúýžÁÄČĎÉÍĹĽŇÓÔŔŠŤÚÝŽ",
    "aacdeillnoorstuyzAACDEILLNOORSTUYZ",
)
WORK = re.compile(
    r"\b(?:do\s+(?:onenot(?:e|u)|(?:microsoft\s+)?planner(?:a|u)?|pracovneho\s+kalendara)"
    r"|pracovn[ua]\s+(?:ulohu|uloha|poznamku|poznamka)|pracovn[ye]\s+termin)\b",
    re.IGNORECASE,
)
# The list word can lose voicing in a recording. Only accept these forms
# in explicit shopping prefixes, never in the free-form note body.
SPOKEN_COURTESY = r"(?:[\s,]+(?:mi|to|prosim)){0,3}"
SHOPPING_LIST_WORD = r"[sz][ou][zs]n[ao]m"
SHOPPING_LIST_TARGET = (
    rf"(?:na\s+nakupny\s+{SHOPPING_LIST_WORD}|do\s+nakupneho\s+{SHOPPING_LIST_WORD}u"
    rf"|do\s*{SHOPPING_LIST_WORD}u?\s+nakup)"
)
SHOPPING_VERB = r"(?:pridaj|daj|zapis|vloz)"
SHOPPING = re.compile(
    rf"^(?:prosim[\s,:]+)?(?:{SHOPPING_VERB}{SPOKEN_COURTESY}[\s,]+"
    rf"(?:{SHOPPING_LIST_TARGET}|na\s+nakup)|nakup(?:ny\s+{SHOPPING_LIST_WORD})?)"
    r"(?:\s*[:,–-]\s*|\s+)(.+)$", re.IGNORECASE | re.DOTALL,
)
SHOPPING_SUFFIX = re.compile(
    rf"^(?:prosim[\s,:]+)?{SHOPPING_VERB}{SPOKEN_COURTESY}[\s,]+"
    rf"([^.!?;\n]+?)\s+{SHOPPING_LIST_TARGET}(?:\s*,?\s+prosim)?\s*[.!?]*$",
    re.IGNORECASE,
)
TASK = re.compile(
    r"^(?:uloha|pridaj(?:\s+mi)?\s+(?:osobnu\s+)?ulohu)"
    r"(?:\s*[:,–-]\s*|\s+)(.+)$", re.IGNORECASE | re.DOTALL,
)
DOC = re.compile(
    r"^(?:uloz|zapis)(?:\s+mi)?\s+do\s+google\s+docs"
    r"(?:\s*[:,–-]\s*|\s+)(.+)$", re.IGNORECASE | re.DOTALL,
)
CALENDAR_VERB = r"(?:daj|pridaj|zapis|uloz|napis|vloz|zaznamenaj|naplanuj|vytvor)"
# Keep date words in the route, and let the calendar handler interpret the time
# using the capture date. The destination tolerates a known ASR vowel error.
CALENDAR_DAY = (
    r"(?:(?:na\s+)?(?:dnes|zajtra|pozajtra)"
    r"|(?:na|v|vo)\s+(?:pondelok|utorok|stredu|stvrtok|piatok|sobotu|nedelu))"
)
CALENDAR_COMMAND = rf"{CALENDAR_VERB}{SPOKEN_COURTESY}(?:[\s,]+{CALENDAR_DAY})?[\s,]+"
CALENDAR_TARGET = r"do\s+(?:google\s+)?kal[ea]ndara\b"
CALENDAR = re.compile(
    r"^(?:prosim[\s,:]+)?(?:termin\s*[:,]"
    rf"|(?:pridaj|naplanuj|zapis|vytvor|napis|vloz){SPOKEN_COURTESY}[\s,]+"
    r"(?:osobny\s+)?(?:termin|udalost)\b"
    rf"|(?:(?:{CALENDAR_COMMAND})|(?:(?:udalost|termin|pripomienka)\s+))?{CALENDAR_TARGET})",
    re.IGNORECASE,
)
CALENDAR_SUFFIX = re.compile(
    rf"\b{CALENDAR_COMMAND}{CALENDAR_TARGET}(?:\s*,?\s*prosim)?[.!?]*$",
    re.IGNORECASE,
)
NAMED_TARGET = re.compile(
    r"^(?:(?:daj|pridaj|zapis|uloz)(?:\s+mi)?\s+)?do\s+(zoznamu|dokumentu)\b\s*(.*)$",
    re.IGNORECASE | re.DOTALL,
)
QUOTED_TARGET = re.compile(r'^(?:"([^"]+)"|„([^“]+)“)\s*(?:[:,–-]\s*)?(.+)$', re.DOTALL)
ANOTHER_COMMAND = re.compile(
    r"(?:[.!?;]\s+|\ba\s+(?:aj\s+)?)(?:pridaj|uloz|zapis)\s",
    re.IGNORECASE,
)

class DestinationUnavailable(RuntimeError):
    """The authorized target has not been resolved or a write has not started."""

    def __init__(self, message="", *, reason_code="destination_unavailable"):
        super().__init__(message)
        self.reason_code = reason_code


def canonical(text):
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


def _spoken_title(text):
    return " ".join(canonical(text).translate(SLOVAK_FOLD).casefold().split())


def _named_destination(text, match):
    suffix = text[match.start(2):].strip()
    quoted = QUOTED_TARGET.fullmatch(suffix)
    if quoted:
        name, body = quoted[1] or quoted[2], quoted[3]
    else:
        parts = re.split(r"[:,]", suffix, maxsplit=1)
        name, body = parts if len(parts) == 2 else ("", "")
    alias = _spoken_title(name)
    if not alias or not body.strip() or name.startswith(('"', '„')):
        return "needs-target", [text]
    provider = "list" if match[1].lower() == "zoznamu" else "document"
    return f"{provider}:{alias}", [body.strip()]


def classify_transcript(text):
    text = canonical(text)
    command_text = text.translate(SLOVAK_FOLD)
    if WORK.search(command_text):
        return "work", [text]
    if CALENDAR.match(command_text) or CALENDAR_SUFFIX.search(command_text):
        return "calendar", [text]
    if ANOTHER_COMMAND.search(command_text):
        return "sorting", [text]
    named = NAMED_TARGET.fullmatch(command_text)
    if named:
        route, entries = _named_destination(text, named)
        if route != "needs-target" or not SHOPPING.fullmatch(command_text):
            return route, entries

    for pattern, kind in ((SHOPPING, "shopping"), (SHOPPING_SUFFIX, "shopping"),
                          (TASK, "tasks"), (DOC, "docs")):
        match = pattern.fullmatch(command_text)
        if not match:
            continue
        # The command spelling may be accentless; the original payload is kept.
        body = text[match.start(1):match.end(1)].strip()
        if kind == "shopping":
            products = [value.strip(" .!?") for value in re.split(r"\s*(?:,|;)\s*|\s+(?:a|aj)\s+", body)]
            products = list(dict.fromkeys(value for value in products if value))
            if products:
                return kind, products
        else:
            payload = body.rstrip(".!?").rstrip() if kind == "tasks" else body
            if payload:
                return kind, [payload]
    return "general", [text]


def _recording_identity(device_id, note, text):
    if not isinstance(device_id, str) or not device_id.strip() or type(note) is not int or note <= 0:
        raise ValueError("Kubo Note device and note identity are required.")
    text = canonical(text)
    if not text or len(text.encode("utf-8")) > 32000 or "\x00" in text:
        raise ValueError("The saved transcript is empty or exceeds the Kubo Note text limit.")

    # Normalize the original text so a Companion export and a USB replay
    # from the same recording generate the same identity.
    ident = hashlib.sha256(json.dumps(
        [device_id.casefold(), note, text], ensure_ascii=False).encode("utf-8")).hexdigest()
    return ident, text


def _recording_actions(device_id, note, text):
    digest, text = _recording_identity(device_id, note, text)
    kind, entries = classify_transcript(text)
    return kind, [(f"{digest}-{index}", body) for index, body in enumerate(entries)]


def _delivery_target(bindings, kind):
    target = bindings.get(kind)
    if target is None and kind == "sorting":
        target = bindings.get("general")
    return target


def _spoken_list_name(kind):
    if kind == "shopping":
        return "nakup"
    if kind.startswith("list:"):
        return kind.removeprefix("list:")
    return None


def can_stage_google_route(config, kind):
    return bool(config.get("google_routes") or
                (config.get("destination") == "google" and _spoken_list_name(kind)))


def general_fallback_kinds(config):
    routes = config.get("google_routes", {})
    if not config.get("personal_note_collection") or "general" not in routes:
        return frozenset()
    return frozenset(("work", "tasks", "sorting")) - routes.keys()


def confirmed_phone_shopping(state):
    path = Path(state) / "google-delivery.sqlite"
    if not path.is_file():
        return []
    with contextlib.closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='phone_shopping'").fetchone():
            return []
        return [{"id": key, "title": title} for key, title in
                db.execute("SELECT id,title FROM phone_shopping ORDER BY rowid")]


class DeliveryQueue:
    def __init__(self, directory):
        self.path = Path(directory) / "google-delivery.sqlite"
        with self.database() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS note_transcripts (
                id TEXT PRIMARY KEY, device TEXT NOT NULL, note INTEGER NOT NULL, captured TEXT,
                body TEXT NOT NULL, on_note INTEGER NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS bridge_decisions (
                seq INTEGER PRIMARY KEY, recording TEXT NOT NULL, time TEXT NOT NULL,
                stage TEXT NOT NULL, detail TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS bridge_decisions_recording ON bridge_decisions(recording, seq)")
            db.execute("""CREATE TABLE IF NOT EXISTS bridge_calendar_links (
                action TEXT PRIMARY KEY, recording TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS google_actions (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, captured TEXT, body TEXT NOT NULL,
                status TEXT NOT NULL, target_id TEXT, provider_id TEXT, device TEXT,
                confirmed_at REAL, recording_id TEXT
            )""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(google_actions)")}
            if "device" not in columns:
                db.execute("ALTER TABLE google_actions ADD COLUMN device TEXT")
            if "confirmed_at" not in columns:
                db.execute("ALTER TABLE google_actions ADD COLUMN confirmed_at REAL")
            if "recording_id" not in columns:
                db.execute("ALTER TABLE google_actions ADD COLUMN recording_id TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS google_actions_device ON google_actions(device)")
            db.execute("""CREATE TABLE IF NOT EXISTS recorder_deliveries (
                device TEXT NOT NULL, note INTEGER NOT NULL, confirmed_at REAL NOT NULL,
                PRIMARY KEY (device, note)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS phone_shopping (
                id TEXT PRIMARY KEY, title TEXT NOT NULL
            )""")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='transcript_receipts'").fetchone():
                db.execute("""CREATE TABLE transcript_receipts (
                    recording TEXT PRIMARY KEY, route INTEGER NOT NULL, captured TEXT)""")
                # Old Bridges already retained the exact text and any staged actions.
                db.execute("""INSERT INTO transcript_receipts
                    SELECT n.id, EXISTS(SELECT 1 FROM google_actions a
                        WHERE a.recording_id=n.id OR substr(a.id,1,64)=n.id),
                        replace(n.captured,'+00:00','Z') FROM note_transcripts n WHERE n.on_note=0""")

    @contextlib.contextmanager
    def database(self):
        with contextlib.closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            yield db

    def remember_transcript(self, device_id, note, captured, text, *, on_note):
        ident, _ = _recording_identity(device_id, note, text)
        capture = recording_time(captured, timezone.utc)
        with self.database() as db:
            db.execute("""INSERT INTO note_transcripts(id, device, note, captured, body, on_note)
                          VALUES(?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET
                          captured=COALESCE(note_transcripts.captured, excluded.captured),
                          on_note=MAX(note_transcripts.on_note, excluded.on_note)""",
                       (ident, device_id.casefold(), note, capture.isoformat() if capture else None, text, int(on_note)))
        return ident

    @staticmethod
    def _record_decision(db, recording, stage, detail):
        previous = db.execute("""SELECT stage, detail FROM bridge_decisions
                                 WHERE recording=? ORDER BY seq DESC LIMIT 1""", (recording,)).fetchone()
        if previous != (stage, detail):
            db.execute("INSERT INTO bridge_decisions(recording,time,stage,detail) VALUES(?,?,?,?)",
                       (recording, datetime.now(timezone.utc).isoformat(timespec="seconds"), stage, detail))

    def log_decision(self, recording, stage, detail):
        with self.database() as db:
            self._record_decision(db, recording, stage, detail)

    def log_calendar_proposals(self, recording, proposals, detail):
        with self.database() as db:
            for proposal in proposals:
                db.execute("INSERT OR IGNORE INTO bridge_calendar_links(action,recording) VALUES(?,?)",
                           (proposal["id"], recording))
            self._record_decision(db, recording, "Calendar", detail)

    def log_calendar_decision(self, action, detail):
        with self.database() as db:
            link = db.execute("SELECT recording FROM bridge_calendar_links WHERE action=?", (action,)).fetchone()
            if link:
                self._record_decision(db, link[0], "Calendar", detail)

    def note_transcripts(self, offset):
        if type(offset) is not int or offset < 0 or offset > 2_147_483_647:
            raise ValueError("Invalid Note transcript page.")
        size = 50
        with self.database() as db:
            rows = db.execute("""SELECT id, note, captured, body, on_note
                FROM (
                  SELECT id, note, captured, body, on_note FROM note_transcripts
                  UNION ALL
                  SELECT 'legacy:' || g.id,
                    NULLIF(CAST(substr(g.recording_id, 1, instr(g.recording_id, ':') - 1) AS INTEGER), 0),
                    g.captured, g.body, g.status != 'awaiting-usb'
                  FROM google_actions g
                  WHERE g.kind IN ('calendar', 'general', 'work', 'needs-target', 'sorting')
                    AND NOT EXISTS (SELECT 1 FROM note_transcripts n WHERE
                        n.id=substr(g.id, 1, instr(g.id, '-') - 1))
                ) ORDER BY captured IS NULL, julianday(captured) DESC, id LIMIT ? OFFSET ?""", (size + 1, offset)).fetchall()
            records = []
            for ident, num, stamp, text, saved in rows[:size]:
                log = db.execute("""SELECT time, stage, detail FROM bridge_decisions
                                    WHERE recording=? ORDER BY seq DESC LIMIT 24""", (ident,)).fetchall()
                capture = recording_time(stamp, timezone.utc)
                records.append({"note": num, "captured": capture.isoformat() if capture else None,
                                "text": text, "onNote": bool(saved),
                                "decisions": [f"{when}  {stage}: {detail}" for when, stage, detail in reversed(log)]})
        return {"records": records, "hasMore": len(rows) > size}

    def stage(self, device_id, note, captured, text, *, ready=True, archive=False, general_fallback=()):
        kind, actions = _recording_actions(device_id, note, text)
        classified = kind
        if archive or kind in general_fallback:
            kind, actions = "general", [(actions[0][0], canonical(text))]
        recorded = recording_time(captured, timezone.utc)
        recording_id = f"{note}:{recorded.isoformat()}" if recorded is not None else None
        status = {"work": "local", "calendar": "needs-confirmation",
                  "needs-target": "needs-target"}.get(kind, "pending")
        if not ready:
            status = "awaiting-usb"
        with self.database() as db:
            if ready:
                decision = kind if kind == classified else f"{classified} routed to {kind} by the profile"
                self._record_decision(db, actions[0][0].rsplit("-", 1)[0], "Routing", decision)
            for key, body in actions:
                db.execute("""INSERT OR IGNORE INTO google_actions
                    (id, kind, captured, body, status, device, recording_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (key, kind, captured, body, status, device_id.casefold(), recording_id))
                db.execute("UPDATE google_actions SET device=COALESCE(device, ?), "
                           "recording_id=COALESCE(recording_id, ?) "
                           "WHERE id=? AND (device IS NULL OR (recording_id IS NULL AND ? IS NOT NULL))",
                           (device_id.casefold(), recording_id, key, recording_id))
                if captured:
                    db.execute("UPDATE google_actions SET captured=? WHERE id=? AND captured IS NULL",
                               (captured, key))
                if ready:
                    db.execute("UPDATE google_actions SET status=? WHERE id=? AND status='awaiting-usb'",
                               (status, key))
        return [key for key, _ in actions]

    def next_unconfirmed_note(self, device):
        with self.database() as db:
            row = db.execute("""SELECT n.note FROM transcript_receipts r
                JOIN note_transcripts n ON n.id=r.recording WHERE n.device=? ORDER BY r.rowid LIMIT 1""",
                             (device.casefold(),)).fetchone()
            return row[0] if row else None

    def unconfirmed(self, device):
        with self.database() as db:
            return db.execute("""SELECT n.note, r.captured, n.body, r.route
                FROM transcript_receipts r JOIN note_transcripts n ON n.id=r.recording
                WHERE n.device=? ORDER BY r.rowid""", (device.casefold(),)).fetchall()

    def record_recorder_delivery(self, device, note, *, shopping=()):
        with self.database() as db:
            db.execute("INSERT OR IGNORE INTO recorder_deliveries VALUES(?,?,?)",
                       (device.casefold(), note, time.time()))
            db.executemany("INSERT OR IGNORE INTO phone_shopping(id,title) VALUES(?,?)", shopping)

    def home_counts(self, device, bindings, *, now=None, with_last=False):
        # The firmware clock uses the Central European time and DST rules.
        zone = ZoneInfo("Europe/Bratislava")
        today = (now or datetime.now(timezone.utc)).astimezone(zone).date()
        start = datetime.combine(today, datetime.min.time(), zone).timestamp()
        end = datetime.combine(today + timedelta(days=1), datetime.min.time(), zone).timestamp()
        waiting = set()
        confirmed = {}
        with self.database() as db:
            rows = db.execute("""SELECT COALESCE(recording_id, substr(id, 1, 64)) AS recording,
                    kind, MIN(status = 'done'), MAX(confirmed_at)
                FROM google_actions
                WHERE device=? AND status IN ('done', 'pending', 'sending', 'uncertain')
                GROUP BY recording, kind""", (device.casefold(),))
            for recording, kind, complete, confirmation in rows:
                if not complete and _delivery_target(bindings, kind) is not None:
                    waiting.add(recording)
                if complete and confirmation is not None:
                    confirmed[recording] = max(confirmed.get(recording, 0), confirmation)
            latest_recorder = db.execute("SELECT MAX(confirmed_at) FROM recorder_deliveries WHERE device=?",
                                         (device.casefold(),)).fetchone()[0] if with_last else None
        completed = [stamp for recording, stamp in confirmed.items() if recording not in waiting]
        delivered = sum(start <= stamp < end for stamp in completed)
        result = (today.isoformat(), delivered, len(waiting))
        if not with_last:
            return result
        if latest_recorder is not None:
            completed.append(latest_recorder)
        return (*result, max(completed, default=None))

    def pending(self):
        with self.database() as db:
            return [key for key, in db.execute(
                "SELECT id FROM google_actions WHERE status='pending' ORDER BY rowid")]

    def deliver(self, key, bindings, send, *, resolve_list=None):
        if resolve_list is not None:
            with self.database() as db:
                action = db.execute("SELECT kind, status FROM google_actions WHERE id=?", (key,)).fetchone()
            if action is not None:
                kind, status = action
                spoken = _spoken_list_name(kind)
                if status == "pending" and spoken and _delivery_target(bindings, kind) is None:
                    try:
                        bindings = {**bindings, kind: resolve_list(spoken)}
                    except DestinationUnavailable:
                        self.log_decision(key.rsplit("-", 1)[0], "Routing", f"{kind} has no unique available list")
                        return "pending"
        recording = key.rsplit("-", 1)[0]
        with self.database() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT kind, captured, body, status, target_id FROM google_actions WHERE id=?",
                (key,)).fetchone()
            if row is None:
                raise ValueError("Unknown Kubo Note delivery.")
            kind, captured, body, status, previous_target = row
            if status != "pending":
                return "uncertain" if status == "sending" else status
            target = _delivery_target(bindings, kind)
            if (not isinstance(target, dict) or not all(
                    isinstance(target.get(field), str) and target[field].strip()
                    for field in ("id", "title"))
                    or previous_target not in (None, target["id"])):
                self._record_decision(db, recording, "Routing", f"{kind} is waiting for its destination")
                return "pending"
            db.execute("UPDATE google_actions SET status='sending', target_id=? WHERE id=?",
                       (target["id"], key))
            self._record_decision(db, recording, "Google", f"attempted delivery to {target['title']}")

        try:
            provider_id = send(kind, target, captured, body, key)
            if not provider_id:
                raise RuntimeError("Google did not return a verified result.")
        except DestinationUnavailable:
            self._finish(key, "pending")
            self.log_decision(recording, "Google", "destination unavailable")
            raise
        except Exception as error:
            self._finish(key, "uncertain")
            self.log_decision(recording, "Google", f"delivery unconfirmed ({type(error).__name__})")
            raise
        self._finish(key, "done", provider_id)
        self.log_decision(recording, "Google", f"confirmed delivery to {target['title']}")
        return "done"

    def reconcile_task(self, key, bindings, read, *, resolve_list=None):
        with self.database() as db:
            row = db.execute("SELECT kind, status, target_id FROM google_actions WHERE id=?",
                             (key,)).fetchone()
        if row is None:
            raise ValueError("Unknown Kubo Note delivery.")
        kind, status, target_id = row
        if status not in ("sending", "uncertain"):
            return status
        target = _delivery_target(bindings, kind)
        spoken = _spoken_list_name(kind)
        if target is None and target_id and spoken and resolve_list is not None:
            try:
                target = resolve_list(spoken)
            except DestinationUnavailable:
                return "uncertain"
        task_kind = kind in ("tasks", "shopping", "sorting", "general") or kind.startswith("list:")
        if (not task_kind
                or not isinstance(target, dict) or target.get("provider") == "docs"
                or not target_id or target.get("id") != target_id):
            return "uncertain"
        provider_id = read(target, key)
        if not provider_id:
            return "uncertain"
        with self.database() as db:
            db.execute("UPDATE google_actions SET status='done', provider_id=?, confirmed_at=? "
                       "WHERE id=? AND target_id=? AND status IN ('sending', 'uncertain')",
                       (provider_id, time.time(), key, target_id))
        return "done"

    def _finish(self, key, status, provider_id=None):
        with self.database() as db:
            confirmed_at = time.time() if status == "done" else None
            db.execute("UPDATE google_actions SET status=?, provider_id=?, confirmed_at=? "
                       "WHERE id=? AND status='sending'", (status, provider_id, confirmed_at, key))


def home_delivery_payload(state, config, device, *, queue=None):
    if not device:
        today = datetime.now(ZoneInfo("Europe/Bratislava")).date().isoformat()
        return f"{today},0,0"
    if queue is None:
        path = Path(state) / "google-delivery.sqlite"
        if not path.is_file():
            today = datetime.now(ZoneInfo("Europe/Bratislava")).date().isoformat()
            return f"{today},0,0"
        queue = DeliveryQueue(state)
    from note_web import processing_config

    config = processing_config(state, config)
    bindings = config["google_routes"] if config["processing_mode"] == "kubo" else {}
    if not isinstance(bindings, dict):
        raise ValueError("Google destinations must be explicitly bound.")
    day, delivered, waiting = queue.home_counts(device, bindings)
    return f"{day},{delivered},{waiting}"


class GeneralTaskCount:
    """Keep device requests responsive while checking only the configured Google Tasks list."""

    def __init__(self):
        self.lock = threading.Lock()
        self.key = None
        self.count = None
        self.changed_at = 0
        self.last_receipt = None
        self.next_check = 0
        self.refreshing = False
        self.revision = 0

    def start_read(self, state, target, *, force=False):
        """Return a receipt only when this call actually starts a provider read."""
        key = (state, target["id"], target["title"])
        now = time.monotonic()
        with self.lock:
            if key != self.key:
                self.key = key
                self.count = None
                self.next_check = 0
                self.revision += 1
            if self.refreshing or (not force and now < self.next_check):
                return None
            self.refreshing = True
            self.next_check = now + 60
            read = Future()
            threading.Thread(target=self._refresh, args=(key, target, self.revision, read), daemon=True).start()
            return read

    def value(self, state, target, read=None, deadline=0):
        key = (state, target["id"], target["title"])
        with self.lock:
            if key != self.key:
                return -1, False
            now = time.monotonic()
            if read is not None and read.done():
                completed, revision, count = read.result()
                if (count is not None and revision == self.revision and completed <= deadline
                        and now - completed <= 300):
                    return count, True
            if self.count is not None and now - self.changed_at <= 300:
                return self.count, False
            return -1, False

    def get(self, state, target, *, force=False):
        self.start_read(state, target, force=force)
        return self.value(state, target)[0]

    def invalidate(self, state, target, *, confirmed_at=None):
        key = (state, target["id"], target["title"])
        with self.lock:
            if confirmed_at is not None:
                # USB/BLE workers can settle in another process sharing this database.
                if self.last_receipt and self.last_receipt[0] == key and self.last_receipt[1] >= confirmed_at:
                    return
                self.last_receipt = (key, confirmed_at)
            if self.key == key:
                self.count = None
                self.next_check = 0
                self.revision += 1

    def _refresh(self, key, target, revision, read):
        count = None
        try:
            count = count_open_general_tasks(key[0], target)
        except Exception:
            # Retain the last good count briefly when the account is offline.
            pass
        finally:
            with self.lock:
                completed = time.monotonic()
                if self.key == key and self.revision == revision and count is not None:
                    self.count = count
                    self.changed_at = completed
                read.set_result((completed, revision, count))
                self.refreshing = False


def count_open_general_tasks(state, target):
    with _api(state, "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json") as api:
        _verify_task_list(api, target)
        tasks = items(api.tasks(), tasklist=target["id"], maxResults=100, showCompleted=False,
                      showHidden=False, showDeleted=False, showAssigned=True,
                      fields="nextPageToken,items(status)")
        return sum(task.get("status") == "needsAction" for task in tasks)


general_task_count = GeneralTaskCount()


def _general_task_target(active):
    target = active["google_routes"].get("general")
    if not isinstance(target, dict):
        return None
    if target.get("provider", "tasks") != "tasks" or not target.get("id") or not target.get("title"):
        return None
    return target


def general_open_count(state, config):
    from note_web import processing_config

    target = _general_task_target(processing_config(state, config))
    return general_task_count.get(state, target) if target is not None else -1


def home_codex_usage(state, config):
    from codex_usage import codex_usage
    from note_web import processing_config

    if processing_config(state, config)["processing_mode"] == "kubo":
        return codex_usage.get()
    return None


def _dashboard_delivery(state, active, device, queue):
    target = _general_task_target(active) if device else None
    waiting, confirmed = 0, None
    if device and (queue is not None or (state / "google-delivery.sqlite").is_file()):
        queue = queue if queue is not None else DeliveryQueue(state)
        bindings = active["google_routes"] if active["processing_mode"] == "kubo" else {}
        _, _, waiting, confirmed = queue.home_counts(device, bindings, with_last=True)
    if target and confirmed is not None:
        general_task_count.invalidate(state, target, confirmed_at=confirmed)
    return target, waiting, confirmed, queue


@dataclass(frozen=True)
class ManualHomeResponse:
    dashboard: str
    outcome: str
    update: str


def manual_home_response(state, config, device, *, queue=None, version=4, wait_for_sources=4):
    """Read the requested providers once and build both manual Home response formats."""
    from codex_usage import codex_usage
    from note_web import processing_config

    deadline = time.monotonic() + wait_for_sources
    target, waiting, confirmed, queue = _dashboard_delivery(state, processing_config(state, config), device, queue)
    expect_usage = bool(device and version >= 3)
    count_read = usage_read = None
    while True:
        # A prior in-flight read may supply display data. Wait for the slot to start our own.
        if target and count_read is None:
            count_read = general_task_count.start_read(state, target, force=True)
        if expect_usage and usage_read is None:
            usage_read = codex_usage.start_read(force=True)
        count_pending = target and (count_read is None or not count_read.done())
        usage_pending = expect_usage and (usage_read is None or not usage_read.done())
        if not count_pending and not usage_pending:
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(.05, remaining))
        if time.monotonic() >= deadline:
            break

    count, count_verified = -1, False
    if device:
        # Another process can settle a delivery or rebind General while these reads run.
        current = processing_config(state, config)
        current_target, waiting, confirmed, _ = _dashboard_delivery(state, current, device, queue)
        if target and current_target == target:
            count, count_verified = general_task_count.value(state, target, count_read, deadline)
    usage, usage_verified = codex_usage.value(usage_read, deadline) if expect_usage else (None, False)
    verified = count_verified + usage_verified
    if verified == 0:
        outcome = "error"
    elif verified == bool(target) + expect_usage:
        outcome = "full"
    else:
        outcome = "partial"

    dashboard = _format_dashboard(count, waiting, confirmed, usage, version)
    update = _format_dashboard(count if count_verified else -1, waiting, confirmed,
                               usage if usage_verified else None, version)
    return ManualHomeResponse(dashboard, outcome, update)


def manual_home_dashboard(state, config, device, *, queue=None, version=4, wait_for_sources=4):
    """Return the legacy Home data and verification status."""
    response = manual_home_response(state, config, device, queue=queue, version=version,
                                    wait_for_sources=wait_for_sources)
    return response.dashboard, response.outcome


def home_dashboard_payload(state, config, device, *, queue=None, version=2, wait_for_sources=0, manual=False):
    from note_web import processing_config

    if manual:
        return manual_home_dashboard(state, config, device, queue=queue, version=version,
                                     wait_for_sources=wait_for_sources)[0]
    active = processing_config(state, config)
    deadline = time.monotonic() + wait_for_sources
    target, waiting, confirmed, _ = _dashboard_delivery(state, active, device, queue)
    include_usage = bool(device and version >= 3)
    expect_usage = include_usage and active["processing_mode"] == "kubo"
    count = general_open_count(state, config) if device else -1
    usage = home_codex_usage(state, config) if include_usage else None
    while (target and count < 0) or (expect_usage and usage is None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(.2, remaining))
        if target and count < 0:
            count = general_open_count(state, config)
        if expect_usage and usage is None:
            usage = home_codex_usage(state, config)
    return _format_dashboard(count, waiting, confirmed, usage, version)


def _format_dashboard(count, waiting, confirmed, usage, version):
    local_time = (datetime.fromtimestamp(confirmed, ZoneInfo("Europe/Bratislava")).strftime("%H:%M")
                  if confirmed is not None else "-")
    counts = f"{count},{waiting},{local_time}"
    if usage is not None:
        if version >= 4:
            short, short_reset = usage.five_hours or (-1, 0)
            week, week_reset = usage.weekly or (-1, 0)
            return f"h4,{counts},{usage.sample_expires},{short},{short_reset},{week},{week_reset}"
        remaining, expires = usage.legacy_window()
        return f"h3,{counts},{remaining},{expires}"
    return f"h2,{counts}"


def _api(state, service, version, scope, token):
    from googleapiclient.discovery import build
    from google_store import google_credentials

    try:
        credentials = google_credentials(state, scopes=[scope], token_name=token)
    except Exception as error:
        raise DestinationUnavailable(f"Google {service} credentials are unavailable.",
                                     reason_code="account_unavailable") from error
    try:
        return build(service, version, credentials=credentials, cache_discovery=False)
    except Exception as error:
        raise DestinationUnavailable(f"Google {service} is unavailable.", reason_code="provider_unavailable") from error


def bound_task_list(state, requested_title, *, spoken=False):
    normalize = _spoken_title if spoken else lambda title: title
    expected = normalize(requested_title)
    with _api(state, "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json") as api:
        matches = [row for row in items(api.tasklists(), maxResults=100)
                   if isinstance(row.get("title"), str) and normalize(row["title"]) == expected]
    if len(matches) != 1 or not matches[0].get("id"):
        raise DestinationUnavailable("The selected Google Tasks list is missing or ambiguous.")
    return {"id": matches[0]["id"], "title": matches[0]["title"]}


def _verify_task_list(api, target):
    try:
        current = api.tasklists().get(tasklist=target["id"]).execute()
    except Exception as error:
        status = getattr(getattr(error, "resp", None), "status", None)
        reason = ("account_unavailable" if status in (401, 403) else
                  "destination_unavailable" if status == 404 else "provider_unavailable")
        raise DestinationUnavailable("The bound Google Tasks list could not be verified.", reason_code=reason) from error
    if current.get("id") != target["id"] or current.get("title") != target["title"]:
        raise DestinationUnavailable("The bound Google Tasks list changed.")


def reconcile_task(state, target, key):
    from google_tasks import settle_clean_task

    with _api(state, "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json") as api:
        _verify_task_list(api, target)
        return settle_clean_task(state, api, target["id"], key, "reconcile")


TITLE_TOKENS = re.compile(r"[^\W_]+(?:[-‑][^\W_]+)*|[^\s\w]|\n")
TITLE_STOP_WORDS = frozenset("""
    ale ano asi aby ak aj ako a ani alebo bez bol bola boli bolo bude budu
    by byt cez co ci cosi chcem chcel chcela da dam dalsie dnes do dobra
    dobre este evidujem g ked kde k kto ktora ktore ktory lebo len ma mam
    mal mala malo maju medzi mi mimo mohol mohla mozno mu na nad nam
    napriklad neskor nie nieco niekedy niektore nech nechcem nechcel no
    o od odlozim ok on ona oni ono po pod podla potom poznamka
    poznamku poznamky poznamenam poznamenat prave pre pred preto pri proste rozne s sa
    sem si skusim sme so som su svoj svoju tak taka take taky tato teda
    ten teraz tej tejto tema tie tieto to tam tiez tom tomu toto
    tu uz u v vam vas vec veci ved viac vo vsetko vy z za zo ze
""".split())


def _topic_title(text):
    # Rank short phrases from across the note by repeated topics and phrases.
    # Clause boundaries and conversational filler never become part of a title.
    phrases = {}
    terms = Counter()
    run = []
    for match in TITLE_TOKENS.finditer(text):
        word = match[0]
        folded = word.translate(SLOVAK_FOLD).casefold()
        if len(folded) < 3 or folded in TITLE_STOP_WORDS or not any(char.isalpha() for char in folded):
            run.clear()
            continue
        root = folded[:5]
        terms[root] += 1
        run = [*run[-2:], (root, word)]
        for count in range(1, len(run) + 1):
            part = run[-count:]
            roots = tuple(term for term, _ in part)
            title = " ".join(value for _, value in part)
            if len(title) <= 34 and len(set(roots)) == count:
                previous, occurrences = phrases.get(roots, (title, 0))
                phrases[roots] = previous, occurrences + 1

    def score(item):
        roots, (title, occurrences) = item
        frequency = sum(math.log2(terms[root]) for root in roots) / len(roots)
        specificity = sum(min(len(word), 12) for word in title.split()) / len(roots)
        phrase_bonus = 0.6 if len(roots) > 1 else 0
        return frequency + math.log2(occurrences) + phrase_bonus + 0.025 * specificity

    if not phrases:
        return "Poznámka"
    roots, (title, _) = max(phrases.items(), key=score)
    if len(roots) == 1:
        topic = roots[0]
        nearby = [item for item in phrases.items() if len(item[0]) > 1 and topic in item[0]]
        if nearby:
            _, (title, _) = max(nearby, key=score)
        else:
            keywords = [item for item in phrases.items()
                        if len(item[0]) == 1 and item[0][0] != topic
                        and len(title) + 2 + len(item[1][0]) <= 34]
            if keywords:
                _, (related, _) = max(keywords, key=score)
                title = f"{title}, {related}"
    return title[0].upper() + title[1:]


def task_presentation(text):
    """Keep short dictations in the title and give longer notes a topical heading."""
    preview = " ".join(text.split())
    if text == preview and len(preview) <= 64:
        return preview, ""
    return _topic_title(text), text


def deliver_google(state, zone, kind, target, captured, text, key):
    note_route = kind in ("general", "sorting")
    if (kind == "docs" or kind.startswith("document:")
            or (note_route and target.get("provider") == "docs")):
        from google_docs import DOCUMENTS_SCOPE, append_note

        recorded = recording_time(captured, zone)
        if recorded is None:
            raise DestinationUnavailable("The Google Docs note needs its original recording date.")
        with _api(state, "docs", "v1", DOCUMENTS_SCOPE, "google-docs-token.json") as api:
            append_note(api, target["id"], target["title"], recorded.date().isoformat(), text, key)
        return target["id"]

    from google_tasks import insert_plain_task, settle_clean_task

    if kind != "shopping" and len(text) > 8192:
        raise DestinationUnavailable("The note exceeds the Google Tasks details limit.")
    with _api(state, "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json") as api:
        _verify_task_list(api, target)
        if kind == "shopping":
            return settle_clean_task(state, api, target["id"], key, "write", title=text, coalesce=True)
        title, notes = task_presentation(text)
        return insert_plain_task(api, target["id"], title, notes)["id"]


@dataclass(frozen=True)
class StagedGoogleDelivery:
    acknowledge: Callable[[], None]
    organize_calendar: bool

    def __call__(self):
        self.acknowledge()


class UsbGoogleDelivery:
    def __init__(self, state, config):
        self.state = state
        self.queue = DeliveryQueue(state)
        self.config = config
        self.zone = ZoneInfo(config.get("timezone", "Europe/Bratislava"))
        self.next_flush = 0
        self.activity = BridgeActivity(state, "delivery")

    def active_config(self):
        from note_web import processing_config

        config = processing_config(self.state, self.config)
        return config if config["processing_mode"] == "kubo" else {}

    def stager(self, device, staged=None, *, route=True):
        def stage(note, captured, text):
            recording = self.queue.remember_transcript(device, note, captured, text, on_note=False)
            with self.queue.database() as db:
                db.execute("INSERT OR IGNORE INTO transcript_receipts VALUES(?,?,?)",
                           (recording, int(route), captured))
                route_enabled, = db.execute("SELECT route FROM transcript_receipts WHERE recording=?",
                                            (recording,)).fetchone()
            config = self.active_config() if route_enabled else {}
            kind, _ = classify_transcript(text)
            organize_calendar = bool(config.get("calendar")) and kind == "calendar"
            fallback = general_fallback_kinds(config)
            if can_stage_google_route(config, kind) or organize_calendar:
                self.queue.stage(device, note, captured, text, ready=False, general_fallback=fallback)

            def promote():
                self.queue.remember_transcript(device, note, captured, text, on_note=True)
                if not route_enabled:
                    return
                active = self.active_config()
                if not can_stage_google_route(active, kind) and not (organize_calendar and active.get("calendar")):
                    return
                keys = self.queue.stage(device, note, captured, text, general_fallback=fallback)
                if staged is not None:
                    staged.extend(keys)

            def acknowledge():
                promote()
                with self.queue.database() as db:
                    db.execute("DELETE FROM transcript_receipts WHERE recording=?", (recording,))

            # A full BLE batch stages route=False because its next job organizes
            # the Note. Preserve that stage if USB resumes the unfinished audio.
            return StagedGoogleDelivery(acknowledge, organize_calendar or (route and not route_enabled))

        def recover_saved(read_saved):
            for note, captured, text, original_route in self.queue.unconfirmed(device):
                stored = read_saved(note)
                if stored is None:  # Interrupted before the Note published its text.
                    continue
                if stored != (text.encode("utf-8"), captured):
                    raise ValueError("The Note transcript differs from the unconfirmed Bridge receipt.")
                self.stager(device, staged, route=bool(original_route))(note, captured, text)()

        stage.recover_saved = recover_saved
        return stage

    def flush(self, keys=None):
        if keys is None:
            now = time.monotonic()
            if now < self.next_flush:
                return
            self.next_flush = now + 30
            keys = self.queue.pending()
        for key in keys:
            try:
                config = self.active_config()
                bindings = config.get("google_routes", {})
                if not bindings and config.get("destination") != "google":
                    return
                outcome = self.queue.deliver(
                    key, bindings, self._send, resolve_list=lambda title: bound_task_list(self.state, title, spoken=True))
                if outcome == "done":
                    print("Kubo Note Google delivery confirmed.", flush=True)
            except Exception as error:
                print(f"Kubo Note Google delivery deferred ({type(error).__name__}).",
                      file=sys.stderr, flush=True)

    def _send(self, kind, target, captured, text, key):
        with self.activity.step("google"):
            provider_id = deliver_google(self.state, self.zone, kind, target, captured, text, key)
            if provider_id and kind == "general" and target.get("provider", "tasks") == "tasks":
                general_task_count.invalidate(self.state, target)
            return provider_id


def route_saved(state, config, note, captured, text, device, *, bindings=None, reconcile=False):
    queue = DeliveryQueue(state)
    targets = config.get("google_routes", {}) if bindings is None else bindings
    resolve_list = None
    if bindings is None and (targets or config.get("destination") == "google"):
        def resolve_list(title):
            return bound_task_list(state, title, spoken=True)
    if reconcile:
        _, actions = _recording_actions(device, note, text)
        return [queue.reconcile_task(key, targets, lambda target, k: reconcile_task(state, target, k),
                                     resolve_list=resolve_list)
                for key, _ in actions]
    keys = queue.stage(device, note, captured, text)
    zone = ZoneInfo(config.get("timezone", "Europe/Bratislava"))

    def send(kind, target, when, body, key):
        return deliver_google(state, zone, kind, target, when, body, key)

    return [queue.deliver(key, targets, send, resolve_list=resolve_list) for key in keys]


def main():
    from pair import STATE

    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--transcript", type=Path, help="One existing UTF-8 Kubo Note TXT export.")
    source.add_argument("--usb-port", help="Read the existing TXT directly from a paired Kubo Note.")
    parser.add_argument("--note", type=int, required=True, help="Original note number on Kubo Note.")
    parser.add_argument("--captured", help="Original recording timestamp with its UTC offset.")
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--task-list", help="Exact approved Tasks list for a one-note task trial.")
    destination.add_argument("--general-list", help="Exact approved list for a plain General note.")
    destination.add_argument("--docs-id", help="Exact approved Google Docs document ID for one note.")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--apply", action="store_true", help="Write and verify this single note.")
    operation.add_argument("--reconcile", action="store_true", help="Only read back an uncertain Google Tasks action.")
    args = parser.parse_args()

    try:
        captured = args.captured
        config = {}
        device = None
        if args.usb_port:
            from serial.tools.list_ports import comports
            from usb_sync import _open_link, paired_port, read_saved

            config = json.loads((STATE / "config.json").read_text(encoding="utf-8-sig"))
            device, token = paired_port(comports(), args.usb_port, config["device_tokens"])
            with _open_link(args.usb_port) as link:
                text, recorded = read_saved(link, (token,), args.note)
            captured = recorded or captured
        else:
            text = args.transcript.read_text(encoding="utf-8-sig")
        kind, entries = classify_transcript(text)
        if not (args.apply or args.reconcile):
            print(f"Route: {kind}. Actions: {len(entries)}.")
            return
        if device is None:
            config = json.loads((STATE / "config.json").read_text(encoding="utf-8-sig"))
            devices = config.get("device_tokens", {})
            if len(devices) != 1:
                raise ValueError("The transcript must be bound to one identified, paired Kubo Note.")
            device = next(iter(devices))
        bindings = None
        if args.task_list is not None:
            if kind != "tasks":
                raise ValueError("The one-note Tasks trial requires an explicitly dictated task.")
            bindings = {"tasks": bound_task_list(STATE, args.task_list)}
        if args.general_list is not None:
            if kind not in ("general", "sorting"):
                raise ValueError("The General trial requires a plain personal dictation.")
            bindings = {kind: bound_task_list(STATE, args.general_list)}
        if args.docs_id is not None:
            if kind not in ("docs", "general", "sorting"):
                raise ValueError("The one-note Docs trial requires a personal note.")
            bindings = {kind: {"id": args.docs_id, "title": "Kubo notes general", "provider": "docs"}}
        result = route_saved(STATE, config, args.note, captured, text, device,
                             bindings=bindings, reconcile=args.reconcile)
        print(f"Note {args.note}: {kind}: {', '.join(result)}.", flush=True)
        if any(status != "done" for status in result):
            raise SystemExit(2)
    except DestinationUnavailable as error:
        raise SystemExit(str(error))
    except Exception as error:
        raise SystemExit(f"Google delivery stopped ({type(error).__name__}).")


if __name__ == "__main__":
    main()
