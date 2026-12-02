"""Decode a read-only recorder marker dump without contacting the Note or Bridge."""
import hashlib
import re

ID_FLAG = 1 << 30
MONTH_BITS = 10
MAX_SEQUENCE = (ID_FLAG - 1) >> MONTH_BITS
NAMES = ("layout",) + tuple(
    name + extension
    for name in ("plan", "claim", "notes.delivery", "recordings.delivery")
    for extension in ("", ".bak", ".tmp")
)


def parse_snapshot(transcript, note):
    files = None
    for line in transcript.splitlines():
        if line.startswith("B128RO begin "):
            files = {} if line == f"B128RO begin {note}" else None
            continue
        if files is None or not line.startswith("B128RO "):
            continue
        fields = line.split()
        if len(fields) < 3:
            raise ValueError("Incomplete diagnostic line")
        name, state = fields[1:3]
        if name == "end":
            if set(files) != set(NAMES) or fields[2:] != ["0"]:
                raise ValueError("Incomplete snapshot or rejected write attempt")
            return files
        if name not in NAMES or name in files:
            raise ValueError(f"Unknown or repeated file label: {name}")
        if state == "data" and len(fields) == 4:
            files[name] = bytes.fromhex(fields[3]) if fields[3] != "-" else b""
        elif state in ("missing", "oversized") and len(fields) == 3:
            files[name] = state
        elif state == "error" and len(fields) == 4:
            files[name] = state
        else:
            raise ValueError(f"Unexpected file state: {state}")
    raise ValueError("Snapshot end was not received")


def summarize(files, note):
    sequence = (note - ID_FLAG) >> MONTH_BITS
    month = note & ((1 << MONTH_BITS) - 1)
    if not 1 <= sequence <= MAX_SEQUENCE or month > 972:
        raise ValueError("Invalid recorder note ID")
    layout = files["layout"]
    first = None
    archive = None
    if isinstance(layout, bytes) and len(layout) == 4:
        candidate = int.from_bytes(layout, "little")
        if 1 <= candidate <= MAX_SEQUENCE:
            first = candidate
            archive = "recordings" if first <= sequence else "notes"
    # Firmware accepts an absent layout only after checking that /recordings
    # is empty. Marker dumps carry no directory listing to establish that.
    def effective(name, validator):
        source = name if files[name] != "missing" else name + ".bak"
        value = files[source]
        if value == "missing":
            return {"source": None, "valid": False, "state": "missing"}
        if not isinstance(value, bytes):
            return {"source": source, "valid": False, "state": value}
        result = {
            "source": source, "valid": bool(re.fullmatch(validator, value)),
            "state": "data", "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest(),
        }
        if name != "plan" and result["valid"]:
            result["digest"] = value[:64].decode("ascii")
        return result

    digest = rb"[a-f0-9]{64}"
    result = {
        "note": note, "first_new_sequence": first, "archive": archive,
        "plan": effective("plan", rb"V2(?:\.[A-Za-z0-9_-]{1,120})?"),
        "claim": effective("claim", digest + rb"(?:\.[a-f0-9]{32})?"),
        "temporary_files": [name for name in NAMES if name.endswith(".tmp") and files[name] != "missing"],
        "physical_write_attempts": 0,
    }
    for root in ("notes", "recordings"):
        result[root + ".delivery"] = effective(root + ".delivery", digest)
    result["delivery"] = result[archive + ".delivery"] if archive is not None else None
    return result
