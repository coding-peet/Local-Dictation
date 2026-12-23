"""Durable five-minute WAV intake shared by USB, BLE and paired Wi-Fi."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import sqlite3
import struct
import tempfile
import time
import wave
import zlib

PART_BYTES = 300 * 16000 * 2
MAX_PARTS = 448
MAX_DELIVERY_BYTES = 32000
PREVIEW_DELIMITER = "\n\n[Full transcript: Web Companion, recording #"


def _archive_name(device, note):
    prefix = hashlib.sha256(device.casefold().encode()).hexdigest()[:16]
    return f"{prefix}-{note}.txt"


def _compact_transcript(text, note, name):
    return text[:1400].rstrip() + (
        f"{PREVIEW_DELIMITER}{note}. Bridge: recording-transcripts/{name}]")


def delivery_text(state, device, note, text):
    """Expand a committed legacy preview only from its own verified archive."""
    if PREVIEW_DELIMITER not in text:
        return text
    name = _archive_name(device, note)
    suffix = f"{PREVIEW_DELIMITER}{note}. Bridge: recording-transcripts/{name}]"
    if not text.endswith(suffix):
        raise ValueError("The archived transcript reference does not match this Note and recording.")
    try:
        with (Path(state) / "recording-transcripts" / name).open("rb") as source:
            # Every accepted Note piece fits one wire message; the archive includes their separators.
            limit = MAX_PARTS * (MAX_DELIVERY_BYTES + 1)
            data = source.read(limit + 1)
    except OSError as error:
        raise ValueError("The full delivery transcript is unavailable on this Bridge.") from error
    if len(data) > limit or b"\x00" in data:
        raise ValueError("The complete transcript exceeds the recording format or contains invalid text.")
    full = data.decode("utf-8")
    if len(data) > MAX_DELIVERY_BYTES:
        # A legacy wire preview identifies its prefix only. Verify its unseen tail
        # against immutable, ordered ASR receipts before interpreting commands.
        database = Path(state) / "recording-parts.sqlite"
        if not database.is_file():
            raise ValueError("The complete transcript exceeds the wire limit and has no saved part receipts.")
        with contextlib.closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("SELECT idx,total,text FROM parts WHERE device=? AND note=? ORDER BY idx",
                              (device.casefold(), note)).fetchall()
        if (not rows or any(idx != position or total != len(rows)
                            for position, (idx, total, _) in enumerate(rows))
                or full != " ".join(piece for _, _, piece in rows if piece)):
            raise ValueError("The full transcript does not match the saved part receipts.")
    if _compact_transcript(full, note, name) != text:
        raise ValueError("The full transcript does not match the saved preview.")
    return full


def recognition_window(pcm, final):
    # Keep the end of an unfinished word for the next inference. Choose the
    # quietest 20 ms in the last two seconds; every sample goes to ASR once.
    if final:
        return pcm, b""
    start = len(pcm) - 2 * 32000
    step = 640

    def energy(offset):
        return sum(sample * sample for (sample,) in struct.iter_unpack("<h", pcm[offset:offset + step]))

    cut = min(range(start, len(pcm) - step + 1, step), key=energy) + step // 2
    return pcm[:cut], pcm[cut:]


# 100 ms of Note PCM16. Estimate noise only at the ends. A low amplitude
# alone is not evidence of silence (quiet voices, tones and DC fail this test).
_NOISE_FRAME = struct.Struct("<1600h")
_SIGN = bytes(i >> 7 for i in range(256))


def _noise_edge(pcm, reverse=False):
    width = _NOISE_FRAME.size
    reference = 0
    for total in range(0, len(pcm), width):
        # Overlap the previous frame at a fractional end instead of dropping
        # a possible last consonant in an unchecked remainder.
        offset = min(total, len(pcm) - width)
        if reverse:
            offset = len(pcm) - width - offset
        signs = pcm[offset + 1:offset + width:2].translate(_SIGN)
        crossings = signs.count(b"\0\1") + signs.count(b"\1\0")
        if not 690 <= crossings <= 910:
            return total
        samples = _NOISE_FRAME.unpack_from(pcm, offset)
        if max(samples) > 224 or min(samples) < -224:
            return total
        power = sum(x * x for x in samples)
        # Require broadband noise below about -57 dBFS and near-constant
        # power, relative to the first frame, so a slow rise cannot drift.
        if power > 1600 * 46 ** 2:
            return total
        # Near one quarter of the sample rate, even a steady tone crosses
        # zero about half the time. Its samples two places apart are linked.
        lag_two = sum(a * b for a, b in zip(samples, samples[2:]))
        if abs(lag_two) * 3 > power:
            return total
        if not reference:
            reference = power
        elif 4 * power < 3 * reference or 3 * power > 4 * reference:
            return total
    return len(pcm)


def speech_input(pcm):
    """Limit inference to the active span. Never alter stored PCM or its CRC."""
    leading = (len(pcm) - len(pcm.lstrip(b"\0"))) & ~1
    if leading == len(pcm):
        return b""
    trailing = (len(pcm) - len(pcm.rstrip(b"\0"))) & ~1
    if len(pcm) >= 2 * 32000:
        noise = _noise_edge(pcm)
        if noise == len(pcm):
            return b""
        if len(pcm) >= 10 * 32000:
            leading = max(leading, noise)
            trailing = max(trailing, _noise_edge(pcm, reverse=True))
    start = leading - 8000 if leading >= 320000 else 0
    end = len(pcm) - trailing + 8000 if trailing >= 320000 else len(pcm)
    return pcm[start:end]


@contextlib.contextmanager
def read_wav(audio):
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            yield wav
    except (wave.Error, EOFError) as error:
        raise ValueError("Invalid or truncated WAV recording.") from error


def pack_wav(pcm):
    data = io.BytesIO()
    with wave.open(data, "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", ""))
        output.writeframes(pcm)
    return data.getvalue()


def recording_key(device, note, index, count, crc):
    if not isinstance(device, str) or not device or type(note) is not int or not 0 < note <= 2_147_483_647:
        raise ValueError("Invalid paired recording identity.")
    if type(index) is not int or type(count) is not int or not 0 <= index < count <= MAX_PARTS:
        raise ValueError("Invalid recording part position.")
    if type(crc) is not int or not 0 <= crc <= 0xffffffff:
        raise ValueError("Invalid PCM checksum.")
    return device.casefold(), note


class SegmentedTranscription:
    def __init__(self, state):
        self.state = Path(state)
        self.database = self.state / "recording-parts.sqlite"
        self.intake = self.state / "recording-parts-intake.sqlite"

    @contextlib.contextmanager
    def _intake_db(self):
        with contextlib.closing(sqlite3.connect(self.intake)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS pending (
                device TEXT, note INTEGER, idx INTEGER, total INTEGER, digest TEXT,
                crc INTEGER, audio BLOB, retry_at REAL DEFAULT 0,
                PRIMARY KEY(device, note, idx))""")
            yield db

    def enqueue(self, device, note, index, count, crc, audio):
        key = recording_key(device, note, index, count, crc)
        pcm = self._validate(index, count, crc, audio)
        digest = hashlib.sha256(pcm).hexdigest()
        with self._intake_db() as db:
            db.execute("BEGIN IMMEDIATE")
            ready = self.cached(*key, index, count, crc, digest=digest)
            if ready is not None:
                return ready
            row = db.execute(
                "SELECT total,digest FROM pending WHERE device=? AND note=? AND idx=?", (*key, index)
            ).fetchone()
            if row is not None:
                if row != (count, digest):
                    raise ValueError("Queued recording segment changed.")
            else:
                if index:
                    previous = db.execute(
                        "SELECT total FROM pending WHERE device=? AND note=? AND idx=?", (*key, index - 1)
                    ).fetchone()
                    if previous is None:
                        previous = self._stored_count(key, index - 1)
                    if previous != (count,):
                        raise ValueError("Previous recording segment missing.")
                db.execute("INSERT INTO pending(device,note,idx,total,digest,crc,audio) VALUES(?,?,?,?,?,?,?)",
                           (*key, index, count, digest, crc, audio))
        return {"pending": True, "part": index, "count": count, "crc": crc}

    def has_complete_intake(self, device, note):
        # Enqueue requires predecessor parts. Acceptance of the final part
        # proves that this Bridge can service a status-only follow-up.
        for path, table in ((self.intake, "pending"), (self.database, "parts")):
            if not path.is_file():
                continue
            with contextlib.closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True,
                                                    timeout=0.5)) as db:
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                    found = db.execute(f"SELECT 1 FROM {table} WHERE device=? AND note=? AND idx=total-1",
                                       (device.casefold(), note)).fetchone()
                    if found:
                        return True
        return False

    def status(self, device, note, index, count, crc):
        key = recording_key(device, note, index, count, crc)
        row = None
        if self.intake.exists():
            with self._intake_db() as db:
                row = db.execute(
                    "SELECT total,crc FROM pending WHERE device=? AND note=? AND idx=?", (*key, index)
                ).fetchone()
        ready = self.cached(*key, index, count, crc)
        if row is None or ready is not None:
            return ready
        if row != (count, crc):
            raise ValueError("Queued recording part identity changed.")
        return {"pending": True, "part": index, "count": count, "crc": crc}

    def has_pending(self):
        if not self.intake.exists():
            return False
        with self._intake_db() as db:
            return db.execute("SELECT 1 FROM pending LIMIT 1").fetchone() is not None

    def process_next(self, recognize):
        if not self.intake.exists():
            return False
        with self._intake_db() as db:
            row = db.execute("""SELECT device,note,idx,total,crc,audio FROM pending AS part
                WHERE retry_at <= ? AND NOT EXISTS (
                    SELECT 1 FROM pending AS prior WHERE prior.device=part.device
                    AND prior.note=part.note AND prior.idx<part.idx)
                ORDER BY rowid LIMIT 1""", (time.time(),)).fetchone()
        if row is None:
            return False
        try:
            self.receive(*row, recognize)
        except Exception:
            with self._intake_db() as db:
                db.execute("UPDATE pending SET retry_at=? WHERE device=? AND note=? AND idx=?",
                           (time.time() + 30, *row[:3]))
            raise
        with self._intake_db() as db:
            db.execute("DELETE FROM pending WHERE device=? AND note=? AND idx=?", row[:3])
        return True

    def _stored_count(self, key, index):
        if not self.database.exists():
            return None
        with contextlib.closing(sqlite3.connect(self.database)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='parts'").fetchone():
                return db.execute("SELECT total FROM parts WHERE device=? AND note=? AND idx=?",
                                  (*key, index)).fetchone()
        return None

    @staticmethod
    def _validate(index, count, crc, audio):
        with read_wav(audio) as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                raise ValueError("Invalid segment format.")
            pcm = wav.readframes(wav.getnframes())
            if not pcm or wav.getnframes() * 2 != len(pcm) or len(audio) != 44 + len(pcm):
                raise ValueError("Incomplete WAV segment.")

        final = index == count - 1
        if len(pcm) > PART_BYTES or (not final and len(pcm) != PART_BYTES) or zlib.crc32(pcm) != crc:
            raise ValueError("WAV segment length or checksum mismatch.")
        return pcm

    def receive(self, device, note, index, count, crc, audio, recognize):
        key = recording_key(device, note, index, count, crc)
        pcm = self._validate(index, count, crc, audio)
        final = index + 1 == count
        digest = hashlib.sha256(pcm).hexdigest()

        with contextlib.closing(sqlite3.connect(self.database, timeout=300)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS parts (
                device TEXT, note INTEGER, idx INTEGER, total INTEGER, digest TEXT,
                crc INTEGER, tail BLOB, text TEXT, PRIMARY KEY(device, note, idx))""")
            existing = db.execute(
                "SELECT total,digest,text FROM parts WHERE device=? AND note=? AND idx=?", (*key, index)
            ).fetchone()
            if existing:
                if existing[:2] != (count, digest):
                    raise ValueError("Recording segment changed.")
                return self._receipt(db, key, index, count, crc, existing[2])

            tail = b""
            if index:
                previous = db.execute(
                    "SELECT total,tail FROM parts WHERE device=? AND note=? AND idx=?", (*key, index - 1)
                ).fetchone()
                if not previous or previous[0] != count:
                    raise ValueError("Previous recording segment missing.")
                tail = previous[1]

            window, tail = recognition_window(tail + pcm, final)
            window = speech_input(window)
            result = recognize(pack_wav(window)) if window else {"text": ""}
            if not isinstance(result, dict) or not isinstance(result.get("text"), str) or "\x00" in result["text"]:
                raise ValueError("Invalid segment recognition.")
            piece = result["text"].strip()
            db.execute("INSERT INTO parts VALUES(?,?,?,?,?,?,?,?)", (*key, index, count, digest, crc, tail, piece))
            if index:
                # Once the successor is durable, replay needs only the previous receipt.
                db.execute("UPDATE parts SET tail=X'' WHERE device=? AND note=? AND idx=?", (*key, index - 1))
            return self._receipt(db, key, index, count, crc, piece)

    def cached(self, device, note, index, count, crc, *, digest=None):
        key = recording_key(device, note, index, count, crc)
        if not self.database.exists():
            return None
        with contextlib.closing(sqlite3.connect(self.database, timeout=300)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='parts'").fetchone():
                return None
            row = db.execute(
                "SELECT total,crc,text,digest FROM parts WHERE device=? AND note=? AND idx=?", (*key, index)
            ).fetchone()
            if not row:
                return None
            if row[:2] != (count, crc) or (digest is not None and digest != row[3]):
                raise ValueError("Stored recording part identity changed.")
            return self._receipt(db, key, index, count, crc, row[2])

    def _receipt(self, db, key, index, count, crc, piece):
        receipt = {"part": index, "count": count, "crc": crc, "piece": piece}
        if index + 1 < count:
            return receipt
        rows = db.execute("SELECT text FROM parts WHERE device=? AND note=? ORDER BY idx", key).fetchall()
        if len(rows) != count:
            raise ValueError("Incomplete recording.")
        text = " ".join(line for (line,) in rows if line)
        if len(text) > 7600 or len(text.encode("utf-8")) > 30000:
            device, note = key
            directory = self.state / "recording-transcripts"
            directory.mkdir(exist_ok=True)
            name = _archive_name(device, note)
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
                temporary = Path(tmp.name)
            try:
                with temporary.open("wb") as output:
                    output.write(text.encode("utf-8"))
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, directory / name)
            finally:
                temporary.unlink(missing_ok=True)
            if len(text.encode("utf-8")) > MAX_DELIVERY_BYTES:
                text = _compact_transcript(text, note, name)
        receipt["text"] = text
        return receipt
