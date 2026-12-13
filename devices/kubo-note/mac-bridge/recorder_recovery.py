"""Inspect an interrupted recorder delivery or acknowledge a verified existing Google task."""
import argparse
from contextlib import closing, contextmanager, suppress
import hmac
import re
import sqlite3

from google_tasks import (_action_hash, _read_action, _read_task, _scan_tasks, _split_notes,
                          purchase_key, task_receipt_lock)
from note_settings import EnrollmentStore
from note_web import read_object
from pala_google import DeliveryQueue, task_presentation
from recorder_delivery import Delivery, _prepare_saved_delivery, attempt_owner, prepare_delivery, settle_recorder_delivery
from recording_parts import PREVIEW_DELIMITER, _archive_name, _compact_transcript, delivery_text
from usb_sync import (UsbSyncError, _delivery_transcript, _exchange, _expect_ok, _export_transcript, _open_link,
                      _paired_session, _recorder_protocol, paired_port, usb_identity)


def require_pending(link, note, digest):
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("A complete lowercase claim digest is required.")
    reply = _exchange(link, f"WORK-STATUS {note}")
    if reply != ["STATUS", "PENDING", digest]:
        raise ValueError("The Note no longer has the selected pending claim.")


def adopt_task(plan, task_id):
    """Bind the operator-selected ID only after reading its full contents in the bound list."""
    if not isinstance(plan, Delivery) or plan.purchase or len(plan.actions) != 1:
        raise ValueError("Only a single ordinary Google task can be adopted.")
    with task_receipt_lock(plan.state):
        return _adopt_locked(plan, task_id)


def _adopt_locked(plan, task_id):
    key, body = plan.actions[0]
    title, notes = (plan.title, body) if plan.title else task_presentation(body)
    saved = _read_task(plan.api.tasks(), plan.list_id, task_id)
    if saved.get("title") != title or (saved.get("notes") or "") != notes:
        raise ValueError("The selected Google task differs from the intended title or full notes.")
    action = _action_hash(plan.list_id, key)
    with closing(sqlite3.connect(plan.state / "purchase-receipts.sqlite")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS purchase_receipts (
            action TEXT PRIMARY KEY, task TEXT, title TEXT, details TEXT, confirmed INTEGER NOT NULL)""")
        row = db.execute("SELECT task FROM purchase_receipts WHERE action=?", (action,)).fetchone()
        other = db.execute("SELECT 1 FROM purchase_receipts WHERE task=? AND action<>?",
                           (task_id, action)).fetchone()
        if other or (row and row[0] is not None and row[0] != task_id):
            raise ValueError("The selected task conflicts with another delivery receipt.")
        db.execute("""INSERT INTO purchase_receipts (action,task,title,details,confirmed) VALUES (?,?,?,?,1)
                      ON CONFLICT(action) DO UPDATE SET task=excluded.task,title=excluded.title,
                      details=excluded.details,confirmed=1""", (action, task_id, title, notes))
    return task_id


def _historical_action(plan, key):
    """Read an identity from its confirmed receipt or an original provider action marker."""
    action = _action_hash(plan.list_id, key)
    path = plan.state / "purchase-receipts.sqlite"
    row = None
    if path.is_file():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='purchase_receipts' AND type='table'").fetchone():
                row = db.execute("SELECT task,details FROM purchase_receipts WHERE action=? AND confirmed=1",
                                 (action,)).fetchone()
    tasks = plan.api.tasks()
    if row and row[0] and (not plan.purchase or row[1] == ""):
        saved = _read_task(tasks, plan.list_id, row[0])
    else:
        # Unmarked repeat counts can be another shopper's update.
        task_id, _ = _scan_tasks(tasks, plan.list_id, action)
        if task_id is None:
            raise ValueError("The historical action has no verified Google task ID or marker.")
        saved = _read_action(tasks, plan.list_id, task_id, action)
    notes, _, markers = _split_notes(saved.get("notes") or "")
    if markers and action not in markers:
        raise ValueError("The existing Google task is marked for a different action.")
    return saved, notes


def reconcile_compact_claim(prior, current, digest, device, note, preview, full):
    if preview == full or preview != _compact_transcript(full, note, _archive_name(device, note)):
        raise ValueError("The complete recording does not match the stored historical preview.")
    if not isinstance(prior, Delivery) or not isinstance(current, Delivery):
        raise ValueError("Historical preview recovery supports identifiable Google Tasks actions only.")
    if not hmac.compare_digest(prior.digest, digest) or not prior.account or prior.account != current.account:
        raise ValueError("The historical account, destination or plan differs from the device claim.")
    if (prior.kind != current.kind or prior.list_id != current.list_id or prior.purchase != current.purchase
            or len(prior.actions) != len(current.actions) or not current.actions):
        raise ValueError("The complete recording requires different actions from the historical claim.")
    with task_receipt_lock(prior.state):
        for (key, previous), (_, body) in zip(prior.actions, current.actions):
            if current.purchase and previous != body:
                raise ValueError("The complete recording requires different purchase actions.")
            saved, actual_notes = _historical_action(prior, key)
            if current.purchase:
                matches = purchase_key(saved.get("title") or "") == purchase_key(body)
            else:
                title, notes = (current.title, body) if current.title else task_presentation(body)
                matches = saved.get("title") == title and actual_notes == notes
            if not matches:
                raise ValueError("The identified Google task does not contain the complete intended action.")
        DeliveryQueue(current.state).record_recorder_delivery(device, note, shopping=prior.actions if prior.purchase else ())


def main():
    from serial.tools.list_ports import comports
    from pair import STATE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--device", required=True, help="Paired Note USB serial")
    parser.add_argument("--note", type=int, required=True)
    parser.add_argument("--digest", help="Exact 64-character pending claim for the selected operation")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--acknowledge", action="store_true", help="Reconcile and acknowledge a known delivery")
    actions.add_argument("--adopt-task", metavar="ID", help="Verify and acknowledge this existing Google task ID")
    args = parser.parse_args()
    if not 0 < args.note <= 2147483647 or ((args.acknowledge or args.adopt_task) and not args.digest):
        parser.error("Choose a positive recorder ID and supply its digest for acknowledgement.")
    config = read_object(STATE / "config.json")
    enrollments = EnrollmentStore(STATE, config)
    device, token = paired_port(comports(), args.port, enrollments.tokens())
    if usb_identity(device) != usb_identity(args.device):
        raise ValueError("The selected port is paired to a different Note.")
    peer = enrollments.devices().get(device, {}).get("id")

    @contextmanager
    def connect():
        with _open_link(args.port, peer) as link:
            _paired_session(link, (token,), settings=True)
            try:
                if not _recorder_protocol(link) or not link.recorder_owner:
                    raise ValueError("This Note needs a firmware supporting delivery inspection.")
                yield link
            finally:
                with suppress(OSError, UsbSyncError):
                    _expect_ok(link, "CLOSE")

    with connect() as link:
        status = _exchange(link, f"WORK-STATUS {args.note}")
        if not (args.acknowledge or args.adopt_task):
            print(" ".join(status))
            if status[:2] == ["STATUS", "PENDING"]:
                print("Review the original delivery before acknowledging an existing task.")
            return
        if status == ["STATUS", "DELIVERED", args.digest]:
            print("Note already confirmed the selected receipt.")
            return
        require_pending(link, args.note, args.digest)
        stored = _export_transcript(link, args.note)
        original = stored[0].decode("utf-8")
        data, captured = _delivery_transcript(link, args.note, None, stored=stored)
        if stored[1] != captured:
            raise ValueError("The capture identity changed while reading the transcript.")
        saved = _exchange(link, f"WORK-PLAN {args.note}")
        if len(saved) != 2 or saved[0] != "PLAN" or saved[1] == "-":
            raise ValueError("The Note has no usable committed plan.")
    full = delivery_text(STATE, device, args.note, data.decode("utf-8"))
    with prepare_delivery(STATE, config, device, args.note, captured, data.decode("utf-8"), plan=saved[1]) as plan:
        compact = not hmac.compare_digest(args.digest, plan.digest)
        if compact:
            if not args.acknowledge or PREVIEW_DELIMITER not in original:
                raise ValueError("The account, destination, plan or complete transcript differs from the claim.")
            with _prepare_saved_delivery(STATE, config, device, args.note, captured, original, plan=saved[1]) as prior:
                reconcile_compact_claim(prior, plan, args.digest, device, args.note, original, full)
        if args.adopt_task:
            if not isinstance(plan, Delivery) or plan.purchase or len(plan.actions) != 1:
                raise ValueError("This route does not support manual adoption.")
            owner = attempt_owner(STATE, device, args.note, plan)
            with connect() as link:
                qualified = _exchange(link, f"WORK-STATUS {args.note} {owner}")
                if (qualified[:3] != ["STATUS", "PENDING", args.digest] or len(qualified) != 4
                        or qualified[3] not in ("LEGACY", "LOCAL")):
                    raise ValueError("Use the Bridge that owns this delivery attempt.")
            adopt_task(plan, args.adopt_task)
        if not compact and not settle_recorder_delivery(STATE, device, args.note, plan, "reconcile"):
            raise ValueError("Delivery needs review. No identifiable provider receipt was found.")
    with connect() as link:
        status = _exchange(link, f"WORK-STATUS {args.note}")
        if status == ["STATUS", "PENDING", args.digest]:
            if _exchange(link, f"WORK-DONE {args.note} {args.digest}") != ["DELIVERED", str(args.note)]:
                raise UsbSyncError("The Note did not acknowledge the receipt.")
        if _exchange(link, f"WORK-STATUS {args.note}") != ["STATUS", "DELIVERED", args.digest]:
            raise UsbSyncError("The stored Note receipt could not be verified.")
    print("Verified the delivery receipt on the Note.")


if __name__ == "__main__":
    main()
