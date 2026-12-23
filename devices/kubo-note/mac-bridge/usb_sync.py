"""Synchronize recordings and the configured forecast with a paired Kubo Note."""
import argparse
import contextlib
from datetime import datetime, timezone
from dataclasses import dataclass, replace
import hashlib
import hmac
import importlib.util
import io
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import wave

from bridge_activity import BridgeActivity, activity_step
from holidays import holiday_snapshot
from note_web import processing_config
from pala_google import StagedGoogleDelivery


PREFIX = b"KUBO_USB_V1 "
MAX_WAV_BYTES = 25_000_000
MAX_TEXT_BYTES = 32_000
MAX_FORECAST_BYTES = 1024
# Keep requests and replies within the ESP32-S3 USB CDC buffer.
READ_CHUNK = 96
WRITE_CHUNK = 96
READ_ATTEMPTS = 3
ATTACHMENT_ATTEMPTS = 3
ATTACHMENT_RETRY_SECONDS = 15
USB_HELLO_TIMEOUT_SECONDS = 35
USB_SETTINGS_FIRST_HELLO_SECONDS = 0.45
USB_SETTINGS_HELLO_SECONDS = 3
# Returning to Home after a refresh or delivery can delay the next challenge.
# Extend only the second USB HELLO for manual refresh and journal reads.
USB_MANUAL_HELLO_SECONDS = 5
USB_SETTINGS_ACK_SECONDS = 3
MAX_REPLY = 2200
REPLY_TYPES = {
    "HELLO": ("CHALLENGE",),
    "AUTH": ("OK",),
    "NEXT": ("NOTE", "PARTS", "EMPTY"),
    "SELECT": ("NOTE", "PARTS", "INTAKE"),
    "PART": ("PART",),
    "PART-CACHED": ("OK",),
    "PART-ACCEPTED": ("OK",),
    "NO-SPEECH": ("OK",),
    "PIECE": ("OK",),
    "PIECE-END": ("OK",),
    "META": ("META",),
    "EXPORT": ("TRANSCRIPT",),
    "AUDIO": ("AUDIO",),
    "TEXT": ("OK",),
    "PUT": ("OK",),
    "COMMIT": ("SAVED",),
    "NAME": ("NAME-SAVED",),
    "CLOCK": ("CLOCK", "CLOCK-SAVED"),
    "BENCH": ("BENCH", "OK"),
    "JOURNAL": ("JOURNAL-ROW", "JOURNAL-END"),
    "WORK-DEFER": ("OK",),
    "DELIVERY": ("DELIVERY-SAVED",),
    "HOLIDAYS": ("HOLIDAYS-SAVED",),
    "HOME-REQUEST": ("HOME",),
    "HOME-SAVED": ("OK",),
    "HOME-RESULT": ("HOME-RESULT-SAVED",),
    "WORKSPACE-REQUEST": ("WORKSPACE",),
    "WORKSPACE-BEGIN": ("OK",),
    "WORKSPACE-PUT": ("OK",),
    "WORKSPACE-COMMIT": ("WORKSPACE-SAVED",),
    "WEATHER": ("OK",),
    "WEATHER-COMMIT": ("OK",),
    "WEATHER-READ": ("FORECAST",),
    "BATCH": ("BATCH",),
    "BATCH-NEXT": ("WORK", "EMPTY"),
    "WORK-PROTOCOL": ("WORK1", "WORK2", "WORK3", "WORK4"),
    "WORK-PLAN": ("PLAN",),
    "WORK-DATE-OPTION": ("OK",),
    "WORK-DATE": ("DATE-SELECTED", "DATE-PENDING"),
    "WORK-STATUS": ("STATUS",),
    "WORK-NEXT": ("WORK", "EMPTY"),
    "WORK-PREFERRED": ("WORK", "EMPTY"),
    "WORK-CLAIM": ("CLAIMED", "RECONCILE", "CONFLICT"),
    "WORK-DONE": ("DELIVERED",),
    "ORGANIZE": ("OK",),
    "JOB": ("WAIT", "REQUEST", "DONE", "DEFERRED"),
    "JOB-RESPONSE": ("OK",),
    "JOB-PUT": ("OK",),
    "JOB-COMMIT": ("OK",),
    "JOB-FAIL": ("OK",),
    "CLOSE": ("OK",),
}


FIRMWARE_ERRORS = {"AUTH", "BUSY", "COMMAND", "NOTE", "PART", "READ", "SAVE", "TEXT", "WEATHER", "NAME", "DELIVERY", "HOLIDAYS"}
BLOCK_COMMANDS = {"READ", "READTXT", "READWEATHER", "JOB-READ"}
ORGANIZATION_LIMIT = 80_000
ORGANIZATION_ROUTES = {"MEMORY": "/v1/responses", "EVENT": "/pala/event"}


@dataclass(frozen=True)
class UsbFailure:
    Category: str
    Phase: str | None = None
    Command: str | None = None
    FirmwareCode: str | None = None
    Offset: int | None = None
    Length: int | None = None
    Attempt: int | None = None
    TotalBytes: int | None = None
    Observation: str | None = None
    ObservedOffset: int | None = None
    ObservedHexLength: int | None = None
    ObservedBytes: int | None = None
    Errno: int | None = None
    WinError: int | None = None


class UsbSyncError(RuntimeError):
    def __init__(self, message, *, diagnostic=None):
        super().__init__(message)
        self.diagnostic = diagnostic


def _failure(error):
    saved = getattr(error, "diagnostic", None)
    if isinstance(saved, UsbFailure):
        return saved
    if isinstance(error, OSError):
        errno = getattr(error, "errno", None)
        winerror = getattr(error, "winerror", None)
        return UsbFailure("io", Errno=errno if type(errno) is int else None,
                          WinError=winerror if type(winerror) is int else None)
    return UsbFailure("protocol" if isinstance(error, UsbSyncError) else "invalid")


def _failure_context(error, **fields):
    error.diagnostic = replace(_failure(error), **fields)


@contextlib.contextmanager
def _usb_phase(phase):
    try:
        yield
    except (OSError, ValueError, UsbSyncError) as error:
        _failure_context(error, Phase=phase)
        raise


def report_usb_failure(state, error):
    _report_transport_failure(state, error, "usb")


def _report_transport_failure(state, error, transport):
    from note_web import atomic_write

    fields = {key: value for key, value in vars(_failure(error)).items() if value is not None}
    fields.update(Pid=os.getpid(), UpdatedAt=datetime.now(timezone.utc).isoformat())
    # Keep a single latest record. Never persist messages, raw frames, or payloads.
    with contextlib.suppress(OSError):
        atomic_write(state / f"{transport}-sync-last-error.json", fields)
    with contextlib.suppress(OSError):
        print(f"Kubo Note {transport.upper()} failure " + json.dumps(fields, separators=(",", ":")),
              file=sys.stderr, flush=True)


class UsbReplyTimeout(UsbSyncError):
    pass


class RecorderContentError(UsbSyncError):
    """The selected recording has invalid content; the link is still usable."""


@dataclass(frozen=True)
class SyncedNote:
    note: int
    audio_bytes: int
    state: str = "saved"


class BufferedSerial:
    """Read queued serial bytes in batches and retain subsequent frames."""

    watched = False

    def __init__(self, port):
        self.port = port
        self.buffer = bytearray()

    def write(self, data):
        return self.port.write(data)

    def read_until(self, terminator, limit):
        deadline = time.monotonic() + 0.20
        while True:
            newline = self.buffer.find(terminator, 0, limit)
            if newline >= 0:
                end = newline + len(terminator)
                break
            if len(self.buffer) >= limit or time.monotonic() >= deadline:
                end = min(len(self.buffer), limit)
                break
            available = max(1, min(self.port.in_waiting, 4096))
            self.buffer.extend(self.port.read(available))

        reply = bytes(self.buffer[:end])
        del self.buffer[:end]
        return reply


def _proof(token, role, host, device):
    message = PREFIX + f"{role} {host} {device}".encode("ascii")
    return hmac.new(token.encode("ascii"), message, hashlib.sha256).hexdigest()


def _exchange(port, command, *, read_block=None, accept_reply=None, reply_timeout=None, stale_errors=()):
    verb = command.partition(" ")[0]
    safe_verb = verb if verb in REPLY_TYPES or verb in BLOCK_COMMANDS else None
    request = PREFIX + command.encode("ascii") + b"\n"
    expected = REPLY_TYPES.get(verb, ())
    line = bytearray()
    observation = None
    observed_offset = observed_hex_length = None
    try:
        if port.write(request) != len(request):
            raise UsbSyncError("The USB command was interrupted.", diagnostic=UsbFailure("short-write"))
        wait = reply_timeout if reply_timeout is not None else (1 if read_block else 6)
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            chunk = port.read_until(b"\n", MAX_REPLY - len(line))
            line.extend(chunk)
            if line.endswith(b"\n"):
                if line.startswith(PREFIX):
                    try:
                        response = line[len(PREFIX):].decode("ascii").split()
                    except UnicodeDecodeError as exc:
                        raise UsbSyncError("Invalid USB reply.", diagnostic=UsbFailure("invalid-ascii")) from exc
                    if response[:1] == ["ERROR"]:
                        reason = response[1] if len(response) == 2 and response[1] in FIRMWARE_ERRORS else "UNKNOWN"
                        if reason in stale_errors:
                            line.clear()
                            continue
                        raise UsbSyncError(f"Kubo Note reported {reason}.",
                                           diagnostic=UsbFailure("firmware", FirmwareCode=reason))
                    if read_block is not None:
                        if _matches_audio_block(response, *read_block):
                            return response
                        if response[:1] == ["DATA"]:
                            observation = "unmatched-data"
                            if len(response) == 3:
                                observed_offset = (int(response[1]) if re.fullmatch(r"[0-9]{1,8}", response[1])
                                                   else None)
                                observed_hex_length = len(response[2])
                            else:
                                observed_offset = observed_hex_length = None
                    elif response and response[0] in expected:
                        if accept_reply is None or accept_reply(response):
                            return response
                line.clear()
            elif len(line) == MAX_REPLY:
                raise UsbSyncError("The USB reply exceeded its frame limit.", diagnostic=UsbFailure("frame-limit"))
        if line and (line.startswith(PREFIX) or PREFIX.startswith(line)):
            observation = "partial-frame"
            observed_offset = observed_hex_length = None
        raise UsbReplyTimeout("No complete USB sync reply. Check the cable, port and firmware.",
                              diagnostic=UsbFailure("timeout", Observation=observation,
                                                    ObservedOffset=observed_offset,
                                                    ObservedHexLength=observed_hex_length,
                                                    ObservedBytes=len(line) if observation == "partial-frame" else None))
    except (OSError, UsbSyncError) as error:
        _failure_context(error, Command=safe_verb)
        raise


def _matches_audio_block(reply, offset, length):
    return (len(reply) == 3 and reply[:2] == ["DATA", str(offset)]
            and len(reply[2]) == length * 2 and re.fullmatch(r"[0-9a-f]+", reply[2]))


def _expect_ok(port, command, *, reply_timeout=None):
    if _exchange(port, command, reply_timeout=reply_timeout) != ["OK"]:
        raise UsbSyncError("Kubo Note did not acknowledge the USB command.")


def _authenticate(port, tokens, *, hello_timeout=None, ack_timeout=None):
    host = secrets.token_hex(16)
    identity = getattr(port, "peer_id", None)
    hello = f"HELLO {host}" + (f" {identity}" if identity else "")
    token = None
    rejected = None

    def matches_challenge(reply):
        nonlocal token, rejected
        if (len(reply) != 3 or not re.fullmatch(r"[0-9a-f]{32}", reply[1])
                or not re.fullmatch(r"[0-9a-f]{64}", reply[2])):
            rejected = "Invalid challenge from Kubo Note."
            return False
        device, proof = reply[1:]
        token = next((key for key in tokens
                      if hmac.compare_digest(proof, _proof(key, "device", host, device))), None)
        if token is None:
            rejected = "This Kubo Note is not paired with this Bridge."
        return token is not None

    # On USB the recorder can finish a long storage or display step after a
    # previous host attempt timed out. Only use a challenge for this nonce.
    if hello_timeout is None and isinstance(port, BufferedSerial):
        hello_timeout = USB_HELLO_TIMEOUT_SECONDS
    try:
        reply = _exchange(port, hello, accept_reply=matches_challenge, reply_timeout=hello_timeout)
    except UsbReplyTimeout as error:
        if rejected is not None:
            raise UsbSyncError(rejected) from error
        raise
    device = reply[1]
    try:
        _expect_ok(port, f"AUTH {_proof(token, 'host', host, device)}", reply_timeout=ack_timeout)
    except UsbReplyTimeout:
        # The paired device may have accepted AUTH before its reply was lost.
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE", reply_timeout=ack_timeout)
        raise
    return token, host, device


def _check_stop(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError("Kubo Note USB sync stopped.")


DEFER_REASONS = frozenset({"date_choice_required", "destination_unavailable", "account_unavailable", "processing_disabled",
                          "plan_conflict", "receipt_pending", "provider_unavailable"})
JOURNAL_REASONS = DEFER_REASONS | {"accepted", "saved", "delivered", "retry", "interrupted",
                                   "storage_unavailable", "bridge_unavailable", "no_speech", "claimed", "reconcile"}


def read_delivery_journal(link, token):
    """Read the newest 32 safe events over a paired USB or BLE link, newest first."""
    _paired_session(link, (token,), journal=True)
    rows = []
    before = 0
    # Reading an immutable cursor is safe to repeat. A late response can
    # otherwise displace the next row. Never resend a write or a BLE frame.
    retries = 2 if isinstance(link, BufferedSerial) else 0
    delayed = []
    try:
        for _ in range(32):
            repeated = 0

            def accept(row):
                if row in delayed:
                    delayed.remove(row)
                    return False
                return True

            while True:
                try:
                    result = _exchange(link, f"JOURNAL {before}", accept_reply=accept if delayed else None)
                    break
                except UsbReplyTimeout:
                    if retries == 0:
                        raise
                    retries -= 1
                    repeated += 1
            if repeated and result[:1] == ["JOURNAL-ROW"]:
                delayed.extend([result] * repeated)
            if result == ["JOURNAL-END"]:
                break
            if (len(result) != 7 or result[0] != "JOURNAL-ROW"
                    or any(not re.fullmatch(r"[0-9]{1,10}", field) for field in result[1:4])
                    or result[4] not in ("usb", "ble", "wifi")
                    or result[5] not in ("intake", "transcript", "delivery", "home", "sync")
                    or result[6] not in JOURNAL_REASONS):
                raise UsbSyncError("Invalid Note diagnostic entry.")
            sequence, utc, note = map(int, result[1:4])
            if not 0 < sequence <= (before - 1 if before else 0xffffffff) or utc > 0xffffffff or note > 0x7fffffff:
                raise UsbSyncError("Invalid Note diagnostic entry.")
            rows.append(dict(sequence=sequence, utc=utc or None, note=note or None,
                             transport=result[4], stage=result[5], reason=result[6]))
            before = sequence
        return rows
    finally:
        with contextlib.suppress(UsbSyncError, OSError):
            _expect_ok(link, "CLOSE")


def _bluetooth_journal(serial, enrollments):
    import asyncio
    from bluetooth_sync import watch_bluetooth

    device = usb_identity(serial)
    token = enrollments.tokens().get(device)
    if not token:
        raise UsbSyncError("Choose a Note paired with this Bridge.")
    record = enrollments.devices().get(device)
    stop = threading.Event()
    rows = None
    failed = False

    def read(link, _device, paired_token, _settings, *, delivery_only=False):
        nonlocal rows
        if delivery_only:
            return
        rows = read_delivery_journal(link, paired_token)
        stop.set()

    def on_error(_error):
        nonlocal failed
        failed = True
        stop.set()

    timer = threading.Timer(45, stop.set)
    timer.start()
    try:
        asyncio.run(watch_bluetooth({device: token}, stop, read, on_error,
                                    enrollments=lambda: {device: record} if record else {},
                                    settings_pending=lambda target: target == device))
    finally:
        timer.cancel()
        stop.set()
    if failed or rows is None:
        raise UsbSyncError("Could not read the paired Note journal over Bluetooth.")
    return rows


def _report_deferred(link, note, reason):
    # Older recorder firmware shares WORK4 but does not implement this advisory command.
    if not getattr(link, "recorder_owner", False) or getattr(link, "defer_unsupported", False):
        return
    if not isinstance(reason, str) or reason not in DEFER_REASONS:
        reason = "destination_unavailable"
    try:
        _expect_ok(link, f"WORK-DEFER {note} {reason}")
    except UsbSyncError as error:
        if _failure(error).FirmwareCode == "COMMAND":
            link.defer_unsupported = True
    except OSError:
        pass


def _download_blocks(port, command, size, stop=None):
    data = bytearray()
    while len(data) < size:
        _check_stop(stop)
        offset = len(data)
        length = min(getattr(port, "read_chunk", READ_CHUNK), size - offset)
        for attempt in range(1, READ_ATTEMPTS + 1):
            try:
                reply = _exchange(port, f"{command} {offset} {length}", read_block=(offset, length))
                break
            except UsbReplyTimeout as error:
                if attempt == READ_ATTEMPTS:
                    _failure_context(error, Offset=offset, Length=length, Attempt=attempt, TotalBytes=size)
                    raise UsbSyncError(f"Kubo Note did not return {command} data at byte {offset}.",
                                       diagnostic=_failure(error)) from error
            except (OSError, UsbSyncError) as error:
                _failure_context(error, Offset=offset, Length=length, Attempt=attempt, TotalBytes=size)
                raise
        data.extend(bytes.fromhex(reply[2]))
    return bytes(data)


def _download_audio(port, size, stop):
    if hasattr(port, "read_audio_block"):
        _check_stop(stop)
        try:
            response = _exchange(port, "AUDIO")
        except UsbSyncError as error:
            if _failure(error).FirmwareCode != "COMMAND":
                raise
        else:
            if (len(response) != 2 or not re.fullmatch(r"[1-9][0-9]{0,3}", response[1])
                    or int(response[1]) > port.audio_block_limit):
                raise UsbSyncError("Invalid Kubo Note BLE audio block limit.")
            block_limit = min(int(response[1]), port.preferred_audio_block_size)
            audio = bytearray()
            while len(audio) < size:
                _check_stop(stop)
                length = min(block_limit, size - len(audio))
                block = port.read_audio_block(len(audio), length)
                if len(block) != length:
                    raise UsbSyncError("Incomplete Kubo Note BLE audio block.")
                audio.extend(block)
            return bytes(audio)
    return _download_blocks(port, "READ", size, stop)


def _download(port, size, stop):
    audio = _download_audio(port, size, stop)
    try:
        with wave.open(io.BytesIO(audio), "rb") as recording:
            frame_bytes = recording.getnframes() * recording.getnchannels() * recording.getsampwidth()
            if (recording.getnchannels() != 1 or recording.getsampwidth() != 2
                    or frame_bytes == 0 or frame_bytes > len(audio) - 44
                    or len(recording.readframes(recording.getnframes())) != frame_bytes):
                raise RecorderContentError("The recording is not a complete mono PCM WAV.",
                                   diagnostic=UsbFailure("invalid-wav", TotalBytes=size))
    except (wave.Error, EOFError) as exc:
        raise RecorderContentError("The recording is not a valid WAV.",
                           diagnostic=UsbFailure("invalid-wav", TotalBytes=size)) from exc
    return audio


def _require_note(note):
    if type(note) is not int or not 0 < note <= 2_147_483_647:
        raise UsbSyncError("Choose a positive Kubo Note recording number.")


def _paired_session(port, tokens, *, settings=False, manual_refresh=False, journal=False):
    usable = tuple(token for token in tokens
                   if isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,128}", token))
    if not usable:
        raise UsbSyncError("No device pairing token is available.")
    # The watcher shares its transfer lock with Bluetooth and retries on
    # later polls. Reserve the long initial storage wait for one-shot USB.
    if not isinstance(port, BufferedSerial) or not (settings or manual_refresh or journal or port.watched):
        return _authenticate(port, usable)
    # The first HELLO can wake a recorder without returning a challenge.
    # A reset can also clear a verified challenge before AUTH arrives.
    # Reopen the handshake with a fresh nonce on this same USB connection.
    # Retry only the handshake. Replaying the caller's first command here
    # could duplicate a write whose acknowledgement was lost.
    remaining_retries = {"HELLO", "AUTH"}
    hello_timeout = USB_SETTINGS_FIRST_HELLO_SECONDS
    while True:
        try:
            return _authenticate(port, usable, hello_timeout=hello_timeout,
                                 ack_timeout=USB_SETTINGS_ACK_SECONDS)
        except UsbSyncError as error:
            failure = _failure(error)
            stale_challenge = ((manual_refresh or port.watched) and failure.Command == "AUTH" and
                               failure.FirmwareCode == "AUTH")
            if failure.Command not in remaining_retries or not (isinstance(error, UsbReplyTimeout) or stale_challenge):
                raise
            remaining_retries.remove(failure.Command)
            hello_timeout = (USB_MANUAL_HELLO_SECONDS
                             if (manual_refresh or journal) and failure.Command == "HELLO"
                             else USB_SETTINGS_HELLO_SECONDS)


def config_exchange(port, data):
    from note_web import SettingsMessage

    from note_settings import MAX_LINE, PREFIX as CONFIG, SettingsError, decode_response, encode_request

    wire = encode_request(data)
    if len(wire) > getattr(port, "settings_frame_limit", MAX_LINE) or port.write(wire) != len(wire):
        raise SettingsError(SettingsMessage.ErrRequestSendFailed)
    password_save = data.get("op") == "auth.save"
    # A USB password change hashes the new password and commits it to flash
    # before acknowledging. Keep listening on that session without resending.
    usb_password_save = password_save and isinstance(port, BufferedSerial)
    deadline = time.monotonic() + (12 if usb_password_save else 4)
    line = bytearray()
    while time.monotonic() < deadline:
        line.extend(port.read_until(b"\n", MAX_LINE - len(line)))
        if line.endswith(b"\n"):
            if line.startswith(CONFIG):
                return decode_response(line)
            # Firmware separates settings replies from logs with a leading newline.
            # The payload may already be buffered immediately after that separator.
            line.clear()
            continue
        elif len(line) >= MAX_LINE:
            raise SettingsError(SettingsMessage.ErrReplyTooLarge)
        if not line:
            time.sleep(.01)
    if password_save:
        raise SettingsError(SettingsMessage.ErrPasswordChangeUnconfirmed)
    raise SettingsError(SettingsMessage.ErrFirmwareNoReply)


@contextlib.contextmanager
def paired_archive_session(port, token):
    """Authenticate once for multiple bounded read-only archive commands."""
    _paired_session(port, (token,), settings=True)
    try:
        yield lambda data: config_exchange(port, data)
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE", reply_timeout=USB_SETTINGS_ACK_SECONDS if isinstance(port, BufferedSerial) else None)


def paired_config(port, token, request):
    from note_web import SettingsMessage

    from note_settings import SettingsError

    _paired_session(port, (token,), settings=True)
    try:
        reading = request["op"] == "get"
        reply = config_exchange(port, {**request, "pagedHealth": True} if reading else request)
        if reply["ok"] and request["op"] == "get" and "pageCounts" in reply:
            counts = reply["pageCounts"]
            if not isinstance(counts, dict):
                raise SettingsError(SettingsMessage.ErrInvalidPageList)
            if "health" in counts:
                if type(counts["health"]) is not int or counts["health"] != 1 or not isinstance(reply.get("device"), dict):
                    raise SettingsError(SettingsMessage.ErrInvalidPageList)
                page = config_exchange(port, {**request, "section": "health"})
                if not page["ok"]:
                    return page
                health = page.get("health")
                if not isinstance(health, dict):
                    raise SettingsError(SettingsMessage.ErrSettingsListReadFailed)
                for field in ("batteryPercent", "ramUsage", "psramUsage", "firmware", "pendingAudio",
                              "pendingDelivery", "sdUsedMiB", "sdTotalMiB", "archiveVersion"):
                    if field in health:
                        reply["device"][field] = health[field]
                reply["enableBlePairing"] = page.get("enableBlePairing") is True
            for section in ("wifi", "peers"):
                count = counts.get(section)
                if type(count) is not int or not 0 <= count <= 16:
                    raise SettingsError(SettingsMessage.ErrSettingsListTooLarge)
                reply[section] = []
                for index in range(count):
                    page_request = {"op": "get", "section": section, "index": index}
                    if "session" in request:
                        page_request["session"] = request["session"]
                    page = config_exchange(port, page_request)
                    items = page.get(section)
                    if not page["ok"]:
                        return page
                    if not isinstance(items, list) or len(items) != 1:
                        raise SettingsError(SettingsMessage.ErrSettingsListReadFailed)
                    reply[section].extend(items)
        return reply
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE", reply_timeout=USB_SETTINGS_ACK_SECONDS if isinstance(port, BufferedSerial) else None)


def _export_transcript(port, note, stop=None, *, full=False):
    reply = _exchange(port, f"EXPORT {note}" + (" FULL" if full else ""))
    if (len(reply) != 4 or reply[:2] != ["TRANSCRIPT", str(note)]
            or not re.fullmatch(r"[0-9]{1,5}", reply[2])):
        raise UsbSyncError("Kubo Note returned an invalid saved-transcript header.")
    size = int(reply[2])
    if not 0 < size <= MAX_TEXT_BYTES:
        raise RecorderContentError("The stored transcript has an unsupported size.")
    captured = _captured(reply[3])
    return _download_blocks(port, "READTXT", size, stop), captured


def _delivery_transcript(link, note, stop, *, stored=None):
    from recording_parts import PREVIEW_DELIMITER

    data, captured = _export_transcript(link, note, stop) if stored is None else stored
    if PREVIEW_DELIMITER.encode() in data:
        try:
            return _export_transcript(link, note, stop, full=True)
        except UsbSyncError as error:
            if _failure(error).FirmwareCode != "COMMAND":
                raise
            # A Bridge that created the legacy preview can expand it locally.
    return data, captured


def _confirmed_saved(port, note, data, captured, stop):
    try:
        _check_stop(stop)
        saved, saved_at = _export_transcript(port, note, stop)
    except (OSError, ValueError, UsbSyncError):
        return False
    return saved_at == captured and hmac.compare_digest(saved, data)


def read_saved(port, tokens, note):
    """Read existing text over an authenticated USB session without running ASR."""
    _require_note(note)
    _paired_session(port, tokens)
    try:
        _recorder_protocol(port)
        data, captured = _export_transcript(port, note)
        return data.decode("utf-8"), captured
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


def transfer_paired_clock(port, tokens):
    """Set UTC on a paired Note. Earlier firmware can still sync recordings."""
    token, host, device = _paired_session(port, tokens)
    try:
        epoch = int(time.time())
        if not 1704067200 <= epoch < 4102444800:  # RTC supports 2024 through 2099.
            raise UsbSyncError("The Bridge clock is outside the Note's supported range.")
        signature = _proof(token, f"clock {epoch}", host, device)
        try:
            reply = _exchange(port, f"CLOCK {epoch} {signature}")
        except UsbSyncError as error:
            if _failure(error).FirmwareCode == "COMMAND":
                return False
            raise
        expected = _proof(token, f"clock-saved {epoch}", host, device)
        if len(reply) != 2 or reply[0] != "CLOCK-SAVED" or not hmac.compare_digest(reply[1], expected):
            raise UsbSyncError("The Note did not verify its hardware clock.")
        return True
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


# Retain the callable used by existing USB bench scripts.
transfer_usb_clock = transfer_paired_clock


def sync_clock_for_recordings(port, tokens):
    try:
        return transfer_paired_clock(port, tokens)
    except UsbSyncError as error:
        if _failure(error).FirmwareCode != "SAVE":
            raise
        print("Kubo Note could not save the hardware clock. Continuing recording sync.", file=sys.stderr, flush=True)
        return False


def transfer_note_name(port, tokens, name):
    from bridge import valid_note_name

    if not valid_note_name(name):
        raise ValueError("The Note name must use 1–10 letters, digits, spaces or hyphens.")
    payload = name.encode("ascii").hex()
    token, host, device = _paired_session(port, tokens)
    try:
        signature = _proof(token, f"name {payload}", host, device)
        response = _exchange(port, f"NAME {payload} {signature}")
        proof = _proof(token, f"name-saved {payload}", host, device)
        if len(response) != 3 or response[1] != payload or not hmac.compare_digest(response[2], proof):
            raise UsbSyncError("Kubo Note did not verify the saved display name.")
        return name
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


@contextlib.contextmanager
def _home_sync_session(port, tokens, session=None, *, manual_refresh=False):
    if session is not None:
        yield session
        return
    paired = _paired_session(port, tokens, manual_refresh=manual_refresh)
    try:
        yield paired
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


def manual_home_request(port, token, completed=None, *, outcome=None, session=None):
    if completed is not None and (type(completed) is not int or not 0 < completed <= 0xffffffff or
                                  outcome not in ("full", "partial", "error", "failed", "workspace")):
        raise UsbSyncError("Invalid Home refresh result.")
    with _home_sync_session(port, (token,), session, manual_refresh=True) as (token, host, device):
        if completed is not None:
            for status in (("failed", "error") if outcome == "failed" else (outcome,)):
                value = f"{completed},{status}"
                signature = _proof(token, f"home-result {value}", host, device)
                try:
                    response = _exchange(port, f"HOME-RESULT {value} {signature}")
                except UsbSyncError as error:
                    code = _failure(error).FirmwareCode
                    if status == "failed" and code == "DELIVERY":
                        continue
                    if code != "COMMAND":
                        raise
                    # Older firmware understands only a successful completion.
                    if status == "full":
                        _expect_ok(port, f"HOME-SAVED {completed}")
                    return None
                proof = _proof(token, f"home-result-saved {value}", host, device)
                if len(response) != 3 or response[1] != value or not hmac.compare_digest(response[2], proof):
                    raise UsbSyncError("Kubo Note did not verify the Home refresh result.")
                return completed
        try:
            response = _exchange(port, "HOME-REQUEST")
        except UsbSyncError as error:
            if _failure(error).FirmwareCode == "COMMAND":
                return None
            raise
        if (len(response) != 2 or re.fullmatch(r"[0-9]{1,10}", response[1]) is None or
                int(response[1]) > 0xffffffff):
            raise UsbSyncError("Invalid Home refresh request.")
        return int(response[1])

def _workspace_request(port, token, host, device, *, recovering=False):
    # Discard only the error a truncated PUT can leave ahead of this signed reply.
    stale_errors = ("COMMAND", "SAVE") if recovering else ()
    reply = _exchange(port, "WORKSPACE-REQUEST", stale_errors=stale_errors)
    if (len(reply) != 3 or re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", reply[1]) is None or
            int(reply[1]) > 0xffffffff or
            not hmac.compare_digest(reply[2], _proof(token, f"workspace {reply[1]}", host, device))):
        raise UsbSyncError("Kubo Note did not verify its Workspace request.")
    return int(reply[1])


def _write_workspace_snapshot(port, manifest, signature, snapshot, stop):
    _expect_ok(port, f"WORKSPACE-BEGIN {manifest} {signature}")
    chunk = getattr(port, "write_chunk", WRITE_CHUNK)
    for offset in range(0, len(snapshot), chunk):
        _check_stop(stop)
        block = snapshot[offset:offset + chunk]
        try:
            _expect_ok(port, f"WORKSPACE-PUT {offset} {block.hex()}")
        except UsbReplyTimeout as error:
            _failure_context(error, Offset=offset, Length=len(block), TotalBytes=len(snapshot))
            raise


def sync_requested_workspace(port, token, read_snapshot, stop=None, *, session=None):
    from workspace_sync import MAX_WORKSPACE_BYTES

    with _home_sync_session(port, (token,), session) as (token, host, device):
        try:
            request = _workspace_request(port, token, host, device)
        except UsbSyncError as error:
            if _failure(error).FirmwareCode == "COMMAND":
                return None
            raise
        if not request:
            return None
        _check_stop(stop)
        snapshot = read_snapshot()
        if not 0 < len(snapshot) <= MAX_WORKSPACE_BYTES:
            raise UsbSyncError("Invalid Workspace transfer.")
        digest = hashlib.sha256(snapshot).hexdigest()
        manifest = f"{request},{len(snapshot)},{digest}"
        signature = _proof(token, f"workspace-begin {manifest}", host, device)
        for attempt in range(2):
            try:
                _write_workspace_snapshot(port, manifest, signature, snapshot, stop)
                break
            except (OSError, UsbSyncError) as error:
                failure = _failure(error)
                if (not isinstance(port, BufferedSerial) or failure.Command != "WORKSPACE-PUT" or
                        failure.Category not in ("timeout", "short-write", "io")):
                    raise
                # Even on the final attempt, end torn input before CLOSE. A late
                # PUT acknowledgement cannot stand in for the signed reply.
                try:
                    ended = port.write(b"\n") == 1
                except OSError:
                    ended = False  # Preserve the failed PUT on a disconnected port.
                if not ended:
                    raise
                _check_stop(stop)
                current = _workspace_request(port, token, host, device, recovering=True)
                if attempt or not isinstance(error, UsbReplyTimeout) or current != request:
                    raise
                # Restart from zero only once, with the same snapshot and request.
                _check_stop(stop)
        signature = _proof(token, f"workspace-commit {request}", host, device)
        reply = _exchange(port, f"WORKSPACE-COMMIT {request} {signature}")
        if len(reply) == 3:
            receipt, signature = reply[1:]
            for status in ("online", "offline", "unsupported"):
                if receipt == f"{request},{digest},{status}" and hmac.compare_digest(
                        signature, _proof(token, f"workspace-saved {receipt}", host, device)):
                    return status
        raise UsbSyncError("Kubo Note did not verify the saved Workspace snapshot.")

def _exchange_delivery(port, payload, token, host, device):
    signature = _proof(token, f"delivery {payload}", host, device)
    response = _exchange(port, f"DELIVERY {payload} {signature}")
    proof = _proof(token, f"delivery-saved {payload}", host, device)
    if len(response) != 3 or response[1] != payload or not hmac.compare_digest(response[2], proof):
        raise UsbSyncError("Kubo Note did not verify the delivery counters.")


def transfer_manual_home(port, token, request, update, *, session=None):
    with _home_sync_session(port, (token,), session) as (token, host, device):
        try:
            _exchange_delivery(port, f"m,{request},{update}", token, host, device)
            return True
        except UsbSyncError as error:
            if _failure(error).FirmwareCode == "DELIVERY":
                return False  # Firmware with only the routine dashboard format.
            raise


def transfer_delivery_counts(port, tokens, payload, *, dashboard=None, session=None):
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2},[0-9]{1,9},[0-9]{1,9}", payload) is None:
        raise UsbSyncError("Invalid Google delivery counters.")
    candidates = [payload]
    if dashboard is not None:
        fields = r"(?:-1|[0-9]{1,9}),[0-9]{1,9},(?:-|(?:[01][0-9]|2[0-3]):[0-5][0-9])"
        epoch = r"[0-9]{10}"
        window = rf"(-1|[0-9]{{1,3}}),(0|{epoch})"
        windows = re.fullmatch(rf"h4,({fields}),({epoch}),{window},{window}", dashboard)
        usage = re.fullmatch(rf"h3,({fields}),([0-9]{{1,3}}),({epoch})", dashboard)
        if windows:
            counts = windows[1]
            sample_expires, short, short_reset, week, week_reset = map(int, windows.groups()[1:])
            if not (1_704_067_200 <= sample_expires <= 0xffffffff and
                    all(-1 <= percent <= 100 and (reset == 0 or
                        percent >= 0 and 1_704_067_200 <= reset <= 0xffffffff)
                        for percent, reset in ((short, short_reset), (week, week_reset)))):
                raise UsbSyncError("Invalid Home dashboard.")
            candidates[:0] = [dashboard, "h2," + counts]
            legacy, reset = (short, short_reset) if short >= 0 else (week, week_reset)
            if legacy >= 0:
                candidates.insert(1, f"h3,{counts},{legacy},{reset or sample_expires}")
        elif usage and int(usage[2]) <= 100 and 1_704_067_200 <= int(usage[3]) <= 0xffffffff:
            candidates[:0] = [dashboard, "h2," + usage[1]]
        elif re.fullmatch(rf"h2,{fields}", dashboard):
            candidates.insert(0, dashboard)
        else:
            raise UsbSyncError("Invalid Home dashboard.")
    with _home_sync_session(port, tokens, session) as (token, host, device):
        for candidate in candidates:
            try:
                _exchange_delivery(port, candidate, token, host, device)
            except UsbSyncError as error:
                if candidate != payload and _failure(error).FirmwareCode == "DELIVERY":
                    continue  # Older firmware accepts an earlier format.
                raise
            return candidate

def transfer_holidays(port, tokens, snapshot):
    token, host, device = _paired_session(port, tokens)
    try:
        signature = _proof(token, f"holidays {snapshot}", host, device)
        response = _exchange(port, f"HOLIDAYS {snapshot} {signature}")
        expected = _proof(token, f"holidays-saved {snapshot}", host, device)
        if len(response) != 2 or not hmac.compare_digest(response[1], expected):
            raise UsbSyncError("Kubo Note did not verify the saved holiday calendar.")
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


def transfer_forecast(port, tokens, forecast):
    """Send one forecast and independently verify SD bytes and today's selected values."""
    data = json.dumps(forecast, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if not 0 < len(data) <= MAX_FORECAST_BYTES:
        raise UsbSyncError("The forecast exceeds the Kubo Note cache limit.")

    _paired_session(port, tokens)
    try:
        _expect_ok(port, f"WEATHER {len(data)} {hashlib.sha256(data).hexdigest()}")
        chunk = getattr(port, "write_chunk", WRITE_CHUNK)
        for offset in range(0, len(data), chunk):
            _expect_ok(port, f"PUT {offset} {data[offset:offset+chunk].hex()}")
        with contextlib.suppress(UsbReplyTimeout):
            _expect_ok(port, "WEATHER-COMMIT")
        # Keep the session open so a display refresh cannot interrupt readback.
        reply = _exchange(port, "WEATHER-READ")
        if (len(reply) not in (3, 6) or re.fullmatch(r"[1-9][0-9]{0,3}", reply[1]) is None
                or int(reply[1]) > MAX_FORECAST_BYTES):
            raise UsbSyncError("Kubo Note reported an unexpected weather cache size.")
        size = int(reply[1])
        if forecast["days"] and size != len(data):
            raise UsbSyncError("Kubo Note reported an unexpected weather cache size.")
        stored = _download_blocks(port, "READWEATHER", size)
        if not forecast["days"]:
            # The device can retain an earlier control or a same-location offline forecast.
            try:
                saved = json.loads(stored)
            except ValueError:
                saved = None
            location = forecast.get("location")
            if isinstance(saved, dict) and location is not None and saved.get("location") == location:
                days = saved.get("days")
                if days == [] and reply[2:] == ["-"]:
                    return None
                if location and isinstance(days, list) and days:
                    return None
            raise UsbSyncError("Kubo Note did not verify the updated weather location.")
        if stored != data:
            raise UsbSyncError("The stored forecast differs from the sent forecast.")
        if reply[2:] == ["-"]:
            raise UsbSyncError("Kubo Note saved the forecast, but its display date has no matching entry.")
        today = next((day for day in forecast["days"] if day["date"] == reply[2]), None)
        if today is None or reply[3:] != [str(today[key]) for key in ("minimum", "maximum", "code")]:
            raise UsbSyncError("Kubo Note's current weather differs from the expected values.")
        return today
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(port, "CLOSE")


def _captured(value):
    if value == "-":
        return None
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value) is None:
        raise UsbSyncError("Kubo Note returned an invalid recording timestamp.")
    return value


def _recording_time(port):
    try:
        reply = _exchange(port, "META")
    except UsbSyncError as error:
        if str(error) == "Kubo Note reported COMMAND.":
            return None  # The original USB firmware has no metadata command.
        raise
    if len(reply) != 2 or reply[0] != "META":
        raise UsbSyncError("Kubo Note returned invalid recording metadata.")
    return _captured(reply[1])


def _recover_saved(port, stage_transcript, stop):
    recover = getattr(stage_transcript, "recover_saved", None)
    if recover is None:
        return

    def read(note):
        _check_stop(stop)
        try:
            return _export_transcript(port, note, stop)
        except UsbSyncError as error:
            if _failure(error).FirmwareCode in ("NOTE", "COMMAND"):
                return None
            raise

    recover(read)


def _check_part_receipt(result, index, count, crc):
    if (not isinstance(result, dict)
            or any(type(result.get(name)) is not int or result[name] != expected
                   for name, expected in (("part", index), ("count", count), ("crc", crc)))
            or (result.get("pending") is not True and not isinstance(result.get("piece"), str))):
        raise RecorderContentError("Invalid recording part receipt.")


def sync_one(port, tokens, transcribe_local, *, note=None, stop=None, stage_transcript=None, activity=None,
             session_open=False, organize=False, replay=None, device=None, segmented=None, cached_segment=None,
             intake_segment=None, legacy_ready=None):
    """Use one already-open serial port. Return None for an empty queue."""
    if note is not None:
        _require_note(note)
    _check_stop(stop)
    if not session_open:
        with _usb_phase("authenticating"):
            _paired_session(port, tokens)
    try:
        if not session_open:
            _recover_saved(port, stage_transcript, stop)
        with _usb_phase("selecting"):
            reply = _exchange(port, "NEXT" if note is None else f"SELECT {note}")
        if note is None and reply in (["EMPTY"], ["EMPTY", "RECHECK"]):
            port.recheck_when_empty = reply == ["EMPTY", "RECHECK"]
            return None
        intake = reply[:1] == ["INTAKE"]
        if intake and (not intake_segment or not cached_segment or not device or not session_open):
            raise UsbSyncError("Recording intake requires a paired recorder session.")
        if (len(reply) != (5 if intake else 3) or reply[0] not in ("NOTE", "PARTS", "INTAKE")
                or not all(re.fullmatch(r"[0-9]{1,10}", part) for part in reply[1:3])):
            raise UsbSyncError("Invalid recording selection.")
        selected, size = map(int, reply[1:3])
        if not 0 < selected <= 2_147_483_647 or (note is not None and selected != note):
            raise UsbSyncError("Kubo Note selected a different note.")
        captured = _recording_time(port) if stage_transcript is not None else None
        audio_bytes = 0
        if not intake and legacy_ready is not None and not legacy_ready():
            return None
        if intake or reply[0] == "PARTS":
            if not (intake or segmented) or not 1 <= size <= 448:
                raise RecorderContentError("Unsupported segmented recording.")
            handoff = silent = False
            if intake:
                if (not re.fullmatch(r"[0-9]{1,10}", reply[3]) or int(reply[3]) > 0xffffffff
                        or reply[4] not in ("NEW", "PROCESSING")):
                    raise UsbSyncError("Invalid recording intake header.")
                final_crc = int(reply[3])
                final = cached_segment(device, selected, size - 1, size, final_crc)
                if final is not None:
                    _check_part_receipt(final, size - 1, size, final_crc)
                handoff = final is None or final.get("pending") is True
                # A different paired Bridge may have accepted the audio. Only poll for its receipt.
                if handoff and reply[4] == "PROCESSING":
                    return SyncedNote(selected, 0, "processing")
                silent = final is not None and not handoff and final.get("text") == ""
            for index in range(size):
                _check_stop(stop)
                info = _exchange(port, f"PART {index}")
                if (len(info)!=4 or info[0]!="PART" or info[1]!=str(index) or
                        not all(re.fullmatch(r"[0-9]{1,10}",v) for v in info[2:])):
                    raise UsbSyncError("Invalid recording part selection.")
                length,crc = map(int,info[2:])
                if not 44<length<=9_600_044 or crc>0xffffffff:
                    raise RecorderContentError("Unsupported recording part.")
                if intake and index == size - 1 and crc != final_crc:
                    raise RecorderContentError("The final recording part checksum changed.")
                result = cached_segment(device, selected, index, size, crc) if cached_segment else None
                if result is not None:
                    _check_part_receipt(result, index, size, crc)
                    _expect_ok(port, f"PART-CACHED {index} {crc}")
                else:
                    if intake and not handoff:
                        raise RecorderContentError("An accepted recording part is missing.")
                    with _usb_phase("receiving"), activity_step(activity,"receiving"):
                        audio = _download(port,length,stop)
                        audio_bytes += len(audio)
                    if intake:
                        result = intake_segment(device, selected, index, size, crc, audio)
                    else:
                        with _usb_phase("transcribing"), activity_step(activity, "transcribing"):
                            result = segmented(device, selected, index, size, crc, audio, transcribe_local)
                    _check_part_receipt(result, index, size, crc)
                if handoff or silent:
                    if silent and result.get("piece") != "":
                        raise RecorderContentError("Inconsistent silent recording receipt.")
                    _check_stop(stop)
                    command = "NO-SPEECH" if silent and index == size - 1 else "PART-ACCEPTED"
                    _expect_ok(port, f"{command} {index} {crc}")
                    continue
                piece=result.get("piece")
                if not isinstance(piece,str) or "\x00" in piece or len(piece.encode("utf-8"))>MAX_TEXT_BYTES:
                    raise RecorderContentError("Invalid recording part text.")
                payload=piece.encode("utf-8")
                _expect_ok(port,f"PIECE {len(payload)} {hashlib.sha256(payload).hexdigest()}")
                step=getattr(port,"write_chunk",WRITE_CHUNK)
                for offset in range(0,len(payload),step):
                    _check_stop(stop)
                    _expect_ok(port,f"PUT {offset} {payload[offset:offset+step].hex()}")
                _expect_ok(port,"PIECE-END")
            if handoff or silent:
                return SyncedNote(selected, audio_bytes, "no-speech" if silent else "processing")
        else:
            if not 44 < size <= MAX_WAV_BYTES:
                raise RecorderContentError("The recording has an unsupported size.")
            with _usb_phase("receiving"), activity_step(activity, "receiving"):
                audio = _download(port, size, stop)
                audio_bytes = len(audio)
            _check_stop(stop)
            with _usb_phase("transcribing"), activity_step(activity, "transcribing"):
                result = (replay(device, selected, audio, transcribe_local) if replay is not None
                          else transcribe_local(audio))
        _check_stop(stop)
        text = result.get("text") if isinstance(result, dict) else None
        data = text.strip().encode("utf-8") if isinstance(text, str) else b""
        if isinstance(text, str) and not data and reply[0] == "NOTE" and getattr(port, "recorder_owner", False):
            try:
                _expect_ok(port, "NO-SPEECH")
            except UsbSyncError as error:
                if _failure(error).FirmwareCode not in ("COMMAND", "PART"):
                    raise
            else:
                return SyncedNote(selected, audio_bytes, "no-speech")
        if not data or len(data) > MAX_TEXT_BYTES or b"\x00" in data:
            raise RecorderContentError("The local transcript is empty or exceeds the device limit.")
        acknowledge = (stage_transcript(selected, captured, data.decode("utf-8"))
                       if stage_transcript is not None else None)
        with _usb_phase("returning"), activity_step(activity, "returning"):
            _expect_ok(port, f"TEXT {len(data)} {hashlib.sha256(data).hexdigest()}")
            write_chunk = getattr(port, "write_chunk", WRITE_CHUNK)
            for offset in range(0, len(data), write_chunk):
                _check_stop(stop)
                _expect_ok(port, f"PUT {offset} {data[offset:offset + write_chunk].hex()}")
            _check_stop(stop)
            try:
                if organize or isinstance(acknowledge, StagedGoogleDelivery) and acknowledge.organize_calendar:
                    try:
                        receipt = _exchange(port, "COMMIT CALENDAR")
                    except UsbSyncError as error:
                        if organize or _failure(error).FirmwareCode != "COMMAND":
                            raise
                        # Older Notes reject the command before saving any text.
                        receipt = _exchange(port, "COMMIT")
                else:
                    receipt = _exchange(port, "COMMIT")
            except (OSError, UsbReplyTimeout):
                # A write can reach the Note even when its reply does not. Verify
                # the exact recording on this session before releasing delivery.
                if acknowledge is None or not _confirmed_saved(port, selected, data, captured, stop):
                    raise
            else:
                if receipt != ["SAVED", str(selected)]:
                    raise UsbSyncError("Kubo Note did not confirm saving the transcript.")
        if acknowledge is not None:
            acknowledge()
        return SyncedNote(selected,audio_bytes)
    finally:
        if not session_open:
            with contextlib.suppress(OSError, UsbSyncError):
                _expect_ok(port, "CLOSE")


def usb_identity(serial):
    value = (serial or "").casefold()
    # USB descriptors on Windows present the firmware's twelve hex digits as octets.
    if re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", value):
        return value.replace(":", "")
    return value


def paired_port(ports, port_name, tokens):
    paired = {usb_identity(key): (key, token) for key, token in tokens.items()}
    for port in ports:
        identity = usb_identity(port.serial_number)
        if (port.device.casefold() == port_name.casefold()
                and (port.vid, port.pid) == (0x303A, 0x1001) and identity in paired):
            return paired[identity]
    raise UsbSyncError("The selected port does not identify a paired Kubo Note.")


def watch_paired(list_ports, tokens, is_ready, sync_attachment, stop, on_error, flush=None,
                 prepare_attachment=None, preparation_revision=None, refresh_attachment=None):
    """Refresh paired devices independently of the local ASR readiness gate."""
    attempts = {}
    retries = {}
    preparations = {}
    without_refresh = set()
    previous_revision = None
    previous_tokens = None
    while not stop.is_set():
        current_tokens = tokens() if callable(tokens) else tokens
        if current_tokens != previous_tokens:
            attempts.clear()
            retries.clear()
            preparations.clear()
            without_refresh.clear()
            previous_tokens = dict(current_tokens)
        paired = {usb_identity(key): token for key, token in current_tokens.items()}
        if preparation_revision is not None:
            revision = preparation_revision()
            if revision != previous_revision:
                preparations.clear()
                previous_revision = revision
        attached = {}
        for port in list_ports():
            identity = usb_identity(port.serial_number)
            if identity and (port.vid, port.pid) == (0x303A, 0x1001) and identity in paired:
                attached[(port.device, identity)] = paired[identity]
        attempts = {key: count for key, count in attempts.items() if key in attached}
        retries = {key: due for key, due in retries.items() if key in attached}
        preparations = {key: count for key, count in preparations.items() if key in attached}
        without_refresh.intersection_update(attached)
        for key, token in attached.items():
            if stop.is_set():
                break
            if refresh_attachment is not None and key not in without_refresh:
                try:
                    if not refresh_attachment(key[0], token):
                        without_refresh.add(key)
                except (UsbSyncError, OSError, ValueError, sqlite3.OperationalError) as error:
                    if not stop.is_set():
                        on_error(error)
                    # HELLO/AUTH already spent the wake retry on this handle.
                    # Yield the shared link until the next poll of this Note.
                    if _failure(error).Command in ("HELLO", "AUTH"):
                        continue
            if stop.is_set():
                break
            if prepare_attachment is not None and preparations.get(key, 0) < ATTACHMENT_ATTEMPTS:
                try:
                    prepare_attachment(key[0], token)
                except (UsbSyncError, OSError, ValueError, sqlite3.OperationalError) as error:
                    preparations[key] = preparations.get(key, 0) + 1
                    if not stop.is_set():
                        on_error(error)
                    if _failure(error).Command in ("HELLO", "AUTH"):
                        continue
                else:
                    preparations[key] = ATTACHMENT_ATTEMPTS
            if stop.is_set():
                continue
            if attempts.get(key, 0) >= ATTACHMENT_ATTEMPTS:
                # Failures back off without disarming an attached Note after it wakes.
                # A completed one-shot attachment has no retry scheduled.
                due = retries.get(key)
                if due is None or time.monotonic() < due:
                    continue
            if not is_ready():
                continue
            try:
                recheck = sync_attachment(key[0], token)
            except (UsbSyncError, OSError, ValueError, sqlite3.OperationalError) as error:
                if not stop.is_set():
                    attempts[key] = attempts.get(key, 0) + 1
                    if attempts[key] >= ATTACHMENT_ATTEMPTS:
                        retries[key] = time.monotonic() + ATTACHMENT_RETRY_SECONDS
                    on_error(error)
            else:
                retries.pop(key, None)
                attempts[key] = 0 if recheck else ATTACHMENT_ATTEMPTS
        if flush is not None and not stop.is_set():
            try:
                flush()
            except sqlite3.OperationalError as error:
                on_error(error)
        stop.wait(2)


@contextlib.contextmanager
def _open_link(port_name, peer_id=None, *, watched=False):
    import serial

    with serial.Serial(baudrate=115200, timeout=0.035, write_timeout=3) as port:
        port.dtr = False
        port.rts = False
        port.port = port_name
        port.open()
        link = BufferedSerial(port)
        link.watched = watched
        link.peer_id = peer_id
        yield link


def _transcribe_when_ready(bridge, stop, activity, audio):
    deadline = time.monotonic() + 60
    if not bridge.local_transcription_ready():
        with activity_step(activity, "waiting"):
            while not bridge.local_transcription_ready():
                if time.monotonic() >= deadline:
                    raise UsbSyncError("Local Dictation stayed unavailable or busy.",
                                       diagnostic=UsbFailure("local-asr", Phase="waiting"))
                stop.wait(1)
                _check_stop(stop)
    _check_stop(stop)
    return bridge.transcribe_local(audio)


def _recorder_protocol(link, *, intake=False):
    link.recorder_intake = False
    link.recorder_owner = False

    def negotiate_owner(intake):
        try:
            flags = "INTAKE OWNER" if intake else "OWNER"
            reply = _exchange(link, f"WORK-PROTOCOL {flags}")
            link.recorder_owner = reply == ["WORK4"]
        except UsbSyncError as error:
            if _failure(error).FirmwareCode != "COMMAND":
                raise
    try:
        if intake:
            try:
                protocol = _exchange(link, "WORK-PROTOCOL INTAKE")
            except UsbSyncError as error:
                if _failure(error).FirmwareCode != "COMMAND":
                    raise
                protocol = _exchange(link, "WORK-PROTOCOL")
            if protocol == ["WORK3"]:
                negotiate_owner(True)
                link.recorder_intake = link.recorder_work_plans = True
                return True
        else:
            protocol = _exchange(link, "WORK-PROTOCOL")
        if protocol not in (["WORK1"], ["WORK2"]):
            raise UsbSyncError("Unknown recorder work protocol.")
        link.recorder_work_plans = protocol == ["WORK2"]
        if link.recorder_work_plans:
            negotiate_owner(False)
        return True
    except UsbSyncError as error:
        if _failure(error).FirmwareCode != "COMMAND":
            raise
        return False


def transfer_recorder_date_choice(link, note, choices):
    if len(choices) not in (1, 2):
        raise UsbSyncError("Invalid recorder Calendar date choices.")
    frames = choices if len(choices) == 2 else choices * 2
    for index, choice in enumerate(frames):
        command = "WORK-DATE-OPTION" if index == 0 else "WORK-DATE"
        wire = f"{command} {note} {choice['plan']} {choice['due']} {choice['end']}"
        response = _exchange(link, wire, reply_timeout=40 if index else None)
        if index == 0 and response != ["OK"]:
            raise UsbSyncError("The Note did not accept the first Calendar date.")
    if response == ["DATE-PENDING"]:
        return None
    if len(response) != 2 or response[0] != "DATE-SELECTED" or response[1] not in {
            choice["plan"] for choice in choices}:
        raise UsbSyncError("The Note did not verify its selected Calendar date.")
    return response[1]


def _drain_recorder_work(link, token, bridge, device, stop, activity, *, only_note=None, one=False):
    from pala_google import DestinationUnavailable
    from recorder_delivery import DateChoiceRequired, attempt_owner, prepare_delivery, settle_recorder_delivery

    after = only_note - 1 if only_note is not None else 0
    saved = False
    check_preferred = not one and only_note is None and getattr(link, "recorder_owner", False)
    preferred_note = 0
    while not stop.is_set():
        preferred = check_preferred
        check_preferred = False
        if preferred:
            try:
                work = _exchange(link, "WORK-PREFERRED")
            except UsbSyncError as error:
                if _failure(error).FirmwareCode != "COMMAND":
                    raise
                continue
            if work == ["EMPTY"]:
                continue
        else:
            work = _exchange(link, f"WORK-NEXT {after}")
            if work in (["EMPTY"], ["EMPTY", "RECHECK"]):
                return saved, work == ["EMPTY", "RECHECK"]
        if len(work) != 3 or work[0] != "WORK" or work[2] not in ("AUDIO", "TEXT"):
            raise UsbSyncError("Invalid recorder work item.")
        if not re.fullmatch(r"[1-9][0-9]{0,9}", work[1]):
            raise UsbSyncError("Invalid recorder note number.")
        note = int(work[1])
        _require_note(note)
        if preferred:
            if preferred_note and note != preferred_note:
                raise UsbSyncError("Kubo Note changed the interrupted recorder work item.")
            preferred_note = note
        else:
            if note <= after:
                raise UsbSyncError("The recorder work cursor did not advance.")
            after = note
            if note == preferred_note:
                continue
        if only_note is not None and note != only_note:
            return saved, False
        try:
            if work[2] == "AUDIO":
                intake = getattr(link, "recorder_intake", False)
                if not intake and not bridge.local_transcription_ready():
                    continue
                result = sync_one(link, (token,), lambda audio: _transcribe_when_ready(bridge, stop, activity, audio),
                                  note=note, stop=stop, activity=activity, session_open=True,
                                  cached_segment=bridge.segment_status if intake else getattr(bridge, "cached_segment", None),
                                  intake_segment=bridge.intake_segment if intake else None,
                                  legacy_ready=bridge.local_transcription_ready if intake else None,
                                  segmented=getattr(bridge, "transcribe_segment", None),
                                  replay=bridge.replay_transcription, device=device)
                if result is None or result.state != "saved":
                    if result is not None and (result.audio_bytes or result.state == "no-speech"):
                        saved = True
                    if one:
                        return saved, True
                    continue
                print(f"Kubo Note saved the transcript of note {result.note}.", flush=True)
                saved = True
            _check_stop(stop)
            data, captured = _delivery_transcript(link, note, stop)
        except (UsbSyncError, ValueError) as error:
            fault = _failure(error)
            item_error = (isinstance(error, (RecorderContentError, ValueError))
                          or fault.FirmwareCode in ("NOTE", "PART", "READ", "TEXT"))
            if not item_error or only_note is not None or one:
                raise
            print(f"Kubo Note recording {note} remains pending ({fault.FirmwareCode or 'invalid content'}).",
                  file=sys.stderr, flush=True)
            continue
        try:
            options = {}
            if getattr(link, "recorder_work_plans", False):
                stored = _exchange(link, f"WORK-PLAN {note}")
                if len(stored) != 2:
                    raise UsbSyncError("Invalid recorder delivery plan reply.")
                options["plan"] = "" if stored[1] == "-" else stored[1]
            with prepare_delivery(bridge.state, bridge.config, device, note, captured,
                                  data.decode("utf-8"), **options) as plan:
                _check_stop(stop)
                if options.get("plan") == "":
                    saved_plan = _exchange(link, f"WORK-PLAN {note} {plan.plan}")
                    if saved_plan != ["PLAN", plan.plan]:
                        _report_deferred(link, note, "plan_conflict")
                        continue
                claim_key = plan.digest
                if getattr(link, "recorder_owner", False):
                    claim_key += "." + attempt_owner(bridge.state, device, note, plan)
                claim = _exchange(link, f"WORK-CLAIM {note} {claim_key}")
                if claim == ["CONFLICT"]:
                    _report_deferred(link, note, "plan_conflict")
                    continue
                if claim not in (["CLAIMED"], ["RECONCILE"]):
                    raise UsbSyncError("Invalid recorder delivery claim.")
                mode = "write" if claim == ["CLAIMED"] else "reconcile"
                if not settle_recorder_delivery(bridge.state, device, note, plan, mode):
                    _report_deferred(link, note, "receipt_pending")
                    continue
                _check_stop(stop)
                if _exchange(link, f"WORK-DONE {note} {plan.digest}") != ["DELIVERED", str(note)]:
                    raise UsbSyncError("Kubo Note did not confirm the delivery receipt.")
                saved = True
        except DateChoiceRequired as question:
            _report_deferred(link, note, "date_choice_required")
            try:
                if transfer_recorder_date_choice(link, note, question.choices) is not None:
                    # The Note durably saved its choice. Reopen this same work item.
                    if preferred:
                        check_preferred = True
                    else:
                        after = note - 1
                    continue
            except UsbSyncError as error:
                if _failure(error).FirmwareCode != "COMMAND":
                    raise
        except DestinationUnavailable as error:
            _report_deferred(link, note, getattr(error, "reason_code", "destination_unavailable"))
        except (UsbSyncError, ValueError) as error:
            fault = _failure(error)
            if (one or only_note is not None
                    or not (isinstance(error, ValueError) or fault.FirmwareCode == "SAVE")):
                raise
            print(f"Kubo Note delivery {note} remains pending ({fault.FirmwareCode or 'invalid content'}).",
                  file=sys.stderr, flush=True)
        if one:
            return saved, False
    return saved, False


def _supports_intake(bridge, device):
    return (isinstance(device, str) and bool(device) and callable(getattr(bridge, "intake_segment", None))
            and callable(getattr(bridge, "segment_status", None)))


def _drain_link(link, token, bridge, stop, stage_transcript=None, activity=None, *, device):
    _paired_session(link, (token,))
    try:
        if _recorder_protocol(link, intake=_supports_intake(bridge, device)):
            return _drain_recorder_work(link, token, bridge, device, stop, activity)[1]
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(link, "CLOSE")
    if not bridge.local_transcription_ready():
        return True
    while not stop.is_set():
        result = sync_one(link, (token,), lambda audio: _transcribe_when_ready(bridge, stop, activity, audio), stop=stop,
                          stage_transcript=stage_transcript, activity=activity,
                          device=device, cached_segment=getattr(bridge,"cached_segment",None), segmented=getattr(bridge,"transcribe_segment",None), replay=bridge.replay_transcription)
        if result is None:
            return link.recheck_when_empty
        print(f"Kubo Note saved the transcript of note {result.note}.", flush=True)
    return False


def _organize_bluetooth_note(link, note, bridge, device, stop):
    _expect_ok(link, f"ORGANIZE {note}")
    deadline = time.monotonic() + 360
    while time.monotonic() < deadline:
        _check_stop(stop)
        job = _exchange(link, "JOB")
        if job == ["WAIT"]:
            stop.wait(0.3)
            continue
        if job in (["DONE"], ["DEFERRED"]):
            return job == ["DONE"]
        if (len(job) != 3 or job[0] != "REQUEST" or job[1] not in ORGANIZATION_ROUTES
                or not re.fullmatch(r"[1-9][0-9]{0,4}", job[2]) or int(job[2]) > ORGANIZATION_LIMIT):
            raise UsbSyncError("Invalid Bluetooth Kubo request.")
        request = _download_blocks(link, "JOB-READ", int(job[2]), stop)
        try:
            result = bridge.dispatch(ORGANIZATION_ROUTES[job[1]], request, "application/json", device=device)
            response = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except Exception as error:
            _expect_ok(link, "JOB-FAIL")
            raise UsbSyncError(f"Bluetooth Kubo processing failed ({type(error).__name__}).") from None
        _check_stop(stop)
        if len(response) > ORGANIZATION_LIMIT:
            _expect_ok(link, "JOB-FAIL")
            raise UsbSyncError("The Bluetooth Kubo response is too large.")
        _expect_ok(link, f"JOB-RESPONSE {len(response)} {hashlib.sha256(response).hexdigest()}")
        for offset in range(0, len(response), getattr(link, "write_chunk", WRITE_CHUNK)):
            _check_stop(stop)
            piece = response[offset:offset + getattr(link, "write_chunk", WRITE_CHUNK)]
            _expect_ok(link, f"JOB-PUT {offset} {piece.hex()}")
        _expect_ok(link, "JOB-COMMIT")
        deadline = time.monotonic() + 360
    raise UsbSyncError("The Bluetooth Kubo job did not finish.")


def drain_bluetooth_backlog(link, token, bridge, device, stop, stage_transcript=None, activity=None, retain_transcript=None):
    """Synchronize the negotiated backlog and report whether to refresh Home."""
    process = processing_config(bridge.state, bridge.config)["processing_mode"] == "kubo"
    _paired_session(link, (token,))
    saved = False
    try:
        if _recorder_protocol(link, intake=_supports_intake(bridge, device)):
            return _drain_recorder_work(link, token, bridge, device, stop, activity)[0]
        transcribe = bridge.local_transcription_ready()
        if not process and not transcribe:
            return False
        mode = "FULL" if process and transcribe else "TEXT" if process else "AUDIO"
        _recover_saved(link, stage_transcript or retain_transcript, stop)
        try:
            batch = _exchange(link, f"BATCH {mode}")
        except UsbSyncError as error:
            if _failure(error).FirmwareCode != "COMMAND":
                raise
            pass
        else:
            if len(batch) != 2 or not re.fullmatch(r"[0-9]{1,8}", batch[1]):
                raise UsbSyncError("Invalid Bluetooth backlog size.")
            while not stop.is_set():
                work = _exchange(link, "BATCH-NEXT")
                if work == ["EMPTY"]:
                    return saved
                if (len(work) != 3 or work[0] != "WORK" or work[2] not in ("AUDIO", "TEXT")
                        or not re.fullmatch(r"[1-9][0-9]{0,9}", work[1])):
                    raise UsbSyncError("Invalid Bluetooth backlog item.")
                note = int(work[1])
                _require_note(note)
                if work[2] == "AUDIO":
                    if not transcribe:
                        raise UsbSyncError("The Bluetooth backlog requested an unavailable recording stage.")
                    result = sync_one(link, (token,), lambda audio: _transcribe_when_ready(bridge, stop, activity, audio),
                                      note=note, stop=stop, stage_transcript=retain_transcript if process else stage_transcript,
                                      activity=activity, session_open=True, organize=process,
                                      cached_segment=getattr(bridge,"cached_segment",None), segmented=getattr(bridge,"transcribe_segment",None), replay=bridge.replay_transcription, device=device)
                    print(f"Kubo Note saved the transcript of note {result.note}.", flush=True)
                    saved = True
                elif not process:
                    raise UsbSyncError("The Bluetooth backlog requested disabled Kubo processing.")
                else:
                    with activity_step(activity, "processing"):
                        if not _organize_bluetooth_note(link, note, bridge, device, stop):
                            return saved
                    saved = True
            return saved
    finally:
        with contextlib.suppress(OSError, UsbSyncError):
            _expect_ok(link, "CLOSE")
    if transcribe:
        _drain_link(link, token, bridge, stop, stage_transcript, activity, device=device)
    return transcribe


def main():
    from note_web import SettingsMessage

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port", help="Connected Kubo Note USB port, for example COM24.")
    mode.add_argument("--bluetooth", metavar="SERIAL", help="Read diagnostics from this paired Bluetooth Note.")
    mode.add_argument("--watch", action="store_true", help="Synchronize when a paired Kubo Note appears.")
    parser.add_argument("--note", type=int, help="Select a specific pending note number.")
    metadata = parser.add_mutually_exclusive_group()
    metadata.add_argument("--journal", action="store_true", help="Read recent Note diagnostic events as JSON.")
    metadata.add_argument("--weather-only", action="store_true", help="Sync the forecast without transcribing.")
    metadata.add_argument("--name-only", action="store_true", help="Sync the display name without transcribing.")
    metadata.add_argument("--delivery-only", action="store_true", help="Sync Google delivery counters without transcribing.")
    parser.add_argument("--managed", action="store_true", help="Stop on closure of the owning control pipe.")
    args = parser.parse_args()
    if args.bluetooth and not args.journal:
        parser.error("--bluetooth requires --journal.")
    if args.journal and (args.watch or args.note is not None):
        parser.error("--journal requires --port or --bluetooth and reads all recent note IDs.")
    if (args.watch and args.note is not None) or (args.managed and not args.watch):
        parser.error("--note requires --port, and --managed requires --watch.")
    if (args.weather_only or args.name_only or args.delivery_only) and args.note is not None:
        parser.error("--note cannot be used for metadata-only synchronization.")
    if (args.name_only or args.delivery_only) and args.watch:
        parser.error("--name-only and --delivery-only require --port.")
    try:
        from bridge import (Bridge, local_dictation_note_name, local_dictation_settings,
                            local_dictation_weather_location, managed_stop_event)
        from pair import STATE
        from note_settings import EnrollmentStore, PairingBroker, SettingsError, SettingsRoute, complete_pairing
        from note_transport import SettingsTransport
        from note_web import bridge_preferences, read_object, serve_settings

        config = read_object(STATE / "config.json")
        web_owner = os.environ.get("PALA_NOTE_SETTINGS_OWNER") if args.managed and not args.weather_only else None
        if web_owner:
            STATE.mkdir(parents=True, exist_ok=True)
        enrollments = EnrollmentStore(STATE, config)
        tokens = enrollments.tokens()
        if not tokens and not web_owner:
            raise UsbSyncError("The local Bridge has no paired devices.")

        def paired_link(port, token):
            peer = next((entry["id"] for entry in enrollments.devices().values() if entry["token"] == token), None)
            return _open_link(port, peer, watched=True) if args.watch else _open_link(port, peer)

        def token_device(token):
            return next((device for device, value in enrollments.tokens().items() if value == token), None)
        usb_activity = BridgeActivity(STATE, "usb")

        def configured_name():
            return local_dictation_note_name(local_dictation_settings())

        def send_name(link, token):
            try:
                transfer_note_name(link, (token,), configured_name())
            except UsbSyncError as error:
                failure = _failure(error)
                # A Note with a locally managed name rejects remote renames. Keep
                # syncing other fields, but surface explicit --name-only failures.
                if args.watch and failure.Command == "NAME" and failure.FirmwareCode == "COMMAND":
                    return
                raise
            print("Kubo Note verified the saved display name.", flush=True)

        def send_holidays(link, paired_tokens):
            from weather import LOCATION_ZONE

            country = bridge_preferences(STATE, {})["holidayCountry"]
            snapshot = holiday_snapshot(country, datetime.now(LOCATION_ZONE).year)
            try:
                transfer_holidays(link, paired_tokens, snapshot)
            except UsbSyncError as error:
                if str(error) != "Kubo Note reported COMMAND.":
                    raise

        if args.journal:
            if args.bluetooth:
                rows = _bluetooth_journal(args.bluetooth, enrollments)
            else:
                from serial.tools.list_ports import comports

                try:
                    _, token = paired_port(comports(), args.port, tokens)
                    with paired_link(args.port, token) as link:
                        rows = read_delivery_journal(link, token)
                except OSError:
                    raise UsbSyncError("Could not read the paired Note journal over USB.") from None
            print(json.dumps(rows, indent=2))
            return
        if args.name_only:
            from serial.tools.list_ports import comports

            _, token = paired_port(comports(), args.port, tokens)
            with usb_activity.step("settings"), paired_link(args.port, token) as link:
                send_name(link, token)
            return
        if args.delivery_only:
            from serial.tools.list_ports import comports
            from pala_google import general_open_count, home_dashboard_payload, home_delivery_payload

            device, token = paired_port(comports(), args.port, tokens)
            payload = home_delivery_payload(STATE, config, device)
            dashboard = home_dashboard_payload(STATE, config, device, version=4)
            with paired_link(args.port, token) as link:
                transfer_delivery_counts(link, (token,), payload, dashboard=dashboard)
            print("Kubo Note verified the Google delivery counters.", flush=True)
            return
        if args.weather_only or args.watch:
            from serial.tools.list_ports import comports
            from weather import ForecastCache, LOCATION_ZONE
            from pala_google import general_open_count, home_codex_usage, home_dashboard_payload, home_delivery_payload

            weather = ForecastCache(local_dictation_weather_location)
            weather_revision = 0
            delivery_path = STATE / "google-delivery.sqlite"

            def send_delivery(link, token, *, wait_for_sources=0, previous=None):
                device = token_device(token)
                queue = router.queue if router is not None else None
                dashboard = home_dashboard_payload(STATE, config, device, queue=queue, version=4,
                                                   wait_for_sources=wait_for_sources)
                if dashboard == previous:
                    return previous
                payload = home_delivery_payload(STATE, config, device, queue=queue)
                try:
                    transfer_delivery_counts(link, (token,), payload, dashboard=dashboard)
                except UsbSyncError as error:
                    if str(error) != "Kubo Note reported COMMAND.":
                        raise
                    return None
                return dashboard

            def metadata_revision():
                nonlocal weather_revision
                try:
                    changed = delivery_path.stat().st_mtime_ns
                except FileNotFoundError:
                    changed = None
                current = datetime.now(LOCATION_ZONE)
                refresh_at = weather.next_refresh_at
                if weather_revision < refresh_at <= current.timestamp():
                    weather_revision = refresh_at
                try:
                    settings = local_dictation_settings()
                except (OSError, ValueError):
                    settings = None
                preferences = bridge_preferences(STATE, settings or {})
                name = local_dictation_note_name(settings) if settings is not None else None
                location = preferences["weatherLocation"] if settings is not None else None
                country = preferences["holidayCountry"]
                known_usb = {usb_identity(ident) for ident in enrollments.tokens()}
                connected = any(usb_identity(port.serial_number) in known_usb for port in comports())
                open_count = general_open_count(STATE, config) if connected else -1
                usage = home_codex_usage(STATE, config) if connected else None
                return name, current.date(), changed, location, weather_revision, open_count, country, usage

            def send_forecast(link, token, forecast):
                try:
                    today = transfer_forecast(link, (token,), forecast)
                except UsbSyncError as error:
                    response = str(error)
                    if args.watch and (response == "Kubo Note reported COMMAND." or
                                       (not forecast["days"] and response == "Kubo Note reported WEATHER.")):
                        return
                    raise
                if today is None:
                    print("Kubo Note verified the weather location state.", flush=True)
                else:
                    print(f"Kubo Note verified weather for {today['date']}: "
                          f"{today['minimum']} / {today['maximum']} C (code {today['code']}).", flush=True)

            def prepare_usb(port, token):
                with usb_activity.step("weather" if args.weather_only else "settings"):
                    if not args.weather_only:
                        with paired_link(port, token) as link:
                            sync_clock_for_recordings(link, (token,))
                            send_name(link, token)
                            send_delivery(link, token)
                            send_holidays(link, (token,))
                    forecast = weather.get()
                    if forecast is None:
                        if args.weather_only and not args.watch:
                            raise UsbSyncError("The weather location settings are currently unavailable.")
                        return
                    with paired_link(port, token) as link:
                        send_forecast(link, token, forecast)

            if args.weather_only:
                if args.watch:
                    stop = managed_stop_event(sys.stdin.buffer) if args.managed else threading.Event()
                    watch_paired(comports, tokens, lambda: False, lambda *_: None, stop,
                                 lambda error: print(f"Kubo Note weather sync interrupted ({type(error).__name__}).",
                                                     file=sys.stderr, flush=True),
                                 prepare_attachment=prepare_usb, preparation_revision=metadata_revision)
                else:
                    _, token = paired_port(comports(), args.port, tokens)
                    prepare_usb(args.port, token)
                return

        bridge = Bridge(STATE, config)
        from pala_google import UsbGoogleDelivery

        router = UsbGoogleDelivery(STATE, config)
        stop = managed_stop_event(sys.stdin.buffer) if args.managed else threading.Event()
        if args.watch:
            transfer_lock = threading.Lock()
            bluetooth_activity = BridgeActivity(STATE, "bluetooth")
            ble_available = sys.platform == "win32" and importlib.util.find_spec("bleak") is not None

            def connected_usb(allow_unpaired=False):
                attached = []
                current = {usb_identity(serial): token for serial, token in enrollments.tokens().items()}
                for port in comports():
                    serial = usb_identity(port.serial_number)
                    if (port.vid, port.pid) == (0x303A, 0x1001) and serial and (allow_unpaired or serial in current):
                        attached.append((port.device, serial, current.get(serial)))
                if len(attached) > 1:
                    raise SettingsError(SettingsMessage.ErrMultipleUsbNotes)
                return attached[0] if attached else None

            def read_usb(port, request):
                name, _, token = port
                with usb_activity.step("settings"), paired_link(name, token) as link:
                    return paired_config(link, token, request)

            @contextlib.contextmanager
            def open_archive_usb(port):
                name, _, token = port
                with usb_activity.step("settings"), paired_link(name, token) as link:
                    with paired_archive_session(link, token) as exchange:
                        yield exchange

            def enroll(job, exchange, *, attached_serial=None):
                from bridge_discovery import bridge_name

                certificate_path = STATE / "discovery-cert.pem"
                certificate = address = None
                if config.get("discovery_id") and certificate_path.is_file() and (STATE / "discovery-key.pem").is_file():
                    address = bridge_name(config)
                    certificate = certificate_path.read_text(encoding="ascii")
                    if not 0 < len(certificate) <= 2_048:
                        raise SettingsError(SettingsMessage.ErrInvalidBridgeCertificate)
                return complete_pairing(job, exchange, enrollments, certificate, address, attached_serial=attached_serial)

            def pair_usb(job):
                port = connected_usb(allow_unpaired=True)
                if port is None:
                    raise SettingsError(SettingsMessage.ErrUsbPairMenuRequired)
                if not transfer_lock.acquire(timeout=1):
                    raise SettingsError(SettingsMessage.ErrTransferBusy)
                try:
                    with usb_activity.step("settings"), _open_link(port[0]) as link:
                        enroll(job, lambda request: config_exchange(link, request), attached_serial=port[1])
                finally:
                    transfer_lock.release()

            transport = SettingsTransport(connected_usb, read_usb, transfer_lock, stop, ble_available, enrollments.tokens)
            pairing = PairingBroker(pair_usb, ble_available,
                                    lambda: bridge_preferences(STATE, local_dictation_settings())["name"])

            def cancel_pairing_on_stop():
                stop.wait()
                pairing.stop()

            if web_owner:
                threading.Thread(target=cancel_pairing_on_stop, name="pala-pair-stop", daemon=True).start()

            def locked_prepare_usb(port, token):
                with transfer_lock:
                    prepare_usb(port, token)

            def drain(link, device, token, activity):
                stage = router.stager(device) if router is not None else None
                return _drain_link(link, token, bridge, stop, stage, activity, device=device)

            from workspace_sync import PairedWorkspaceSnapshot

            workspace = PairedWorkspaceSnapshot(STATE, config)

            def refresh_workspace(link, token, activity):
                try:
                    with activity.step("settings"):
                        return sync_requested_workspace(link, token, lambda: workspace.read(token_device(token)), stop)
                except (OSError, ValueError, UsbSyncError) as error:
                    if activity is usb_activity:
                        report_usb_failure(STATE, error)
                    else:
                        bluetooth_error(error)
                    return "offline"

            def drain_usb(port, token):
                with transfer_lock, paired_link(port, token) as link:
                    recheck = drain(link, token_device(token), token, usb_activity)
                    if not stop.is_set():
                        refresh_workspace(link, token, usb_activity)
                    return recheck

            def refresh_requested_home(link, token, activity):
                from pala_google import manual_home_response

                with _home_sync_session(link, (token,), manual_refresh=True) as session:
                    request = manual_home_request(link, token, session=session)
                    if not request:
                        return request
                    with activity.step("settings"):
                        device = token_device(token)
                        queue = router.queue if router is not None else None
                        workspace_status = sync_requested_workspace(
                            link, token, lambda: workspace.read(device), stop, session=session)
                        try:
                            response = manual_home_response(STATE, config, device, queue=queue)
                            outcome = "workspace" if workspace_status == "offline" else "full"
                            if not transfer_manual_home(link, token, request, response.update, session=session):
                                dashboard, outcome = response.dashboard, response.outcome
                                legacy = home_delivery_payload(STATE, config, device, queue=queue)
                                saved = transfer_delivery_counts(
                                    link, (token,), legacy, dashboard=dashboard, session=session)
                                if saved != dashboard:
                                    retained = saved.startswith("h3,") or (saved.startswith("h2,") and
                                                                           not saved.startswith("h2,-1,"))
                                    outcome = "partial" if outcome == "full" and retained else "error"
                        except (OSError, ValueError, UsbSyncError, sqlite3.Error):
                            with contextlib.suppress(OSError, UsbSyncError):
                                manual_home_request(link, token, completed=request, outcome="failed", session=session)
                            raise
                        manual_home_request(link, token, completed=request, outcome=outcome, session=session)
                with activity.step("settings"):
                    send_holidays(link, (token,))
                    send_name(link, token)
                with activity.step("weather"):
                    forecast = weather.get()
                    if forecast is not None:
                        send_forecast(link, token, forecast)
                return request

            def refresh_usb(port, token):
                with transfer_lock, paired_link(port, token) as link:
                    return refresh_requested_home(link, token, usb_activity) is not None

            def drain_bluetooth(link, device, token, settings_window, *, delivery_only=False):
                def refresh_home(wait_for_sources, previous=None):
                    try:
                        return send_delivery(link, token, wait_for_sources=wait_for_sources, previous=previous)
                    except (OSError, UsbSyncError, ValueError) as error:
                        bluetooth_error(error)
                        return None

                # A short USB probe may still own the lock when GATT is ready.
                # Allow the same one-second handoff as pairing, well inside
                # the recorder's idle timeout. Never run two transfers at once.
                def disconnected():
                    return getattr(link, "failed", False)

                if transfer_lock.acquire(timeout=1):
                    try:
                        if stop.is_set() or disconnected():
                            return
                        if delivery_only:
                            refresh_workspace(link, token, bluetooth_activity)
                            with bluetooth_activity.step("settings"):
                                refresh_home(4)
                            return
                        if web_owner:
                            archive_served = transport.serve_bluetooth(
                                device, lambda request: paired_config(link, token, request), keep_open=settings_window,
                                archive_session=lambda: paired_archive_session(link, token),
                                disconnected=disconnected)
                            if stop.is_set() or disconnected() or (settings_window and archive_served):
                                return
                        if settings_window:
                            # Serve the local menu before any potentially slow Home data source.
                            with bluetooth_activity.step("settings"):
                                refresh_home(4)
                            return
                        sync_clock_for_recordings(link, (token,))
                        # Only recording windows reach this point. Get the recorder work
                        # before optional Workspace, usage, name or weather requests can
                        # consume the session or fail. A manual Home-only window returns
                        # EMPTY without starting a recording schedule on the Note.
                        stage = router.stager(device) if router is not None else None
                        retain = router.stager(device, route=False) if router is not None else None
                        try:
                            drain_bluetooth_backlog(link, token, bridge, device, stop, stage, bluetooth_activity, retain)
                        except (RuntimeError, ValueError, sqlite3.Error) as error:
                            # A local processing error should not suppress Home. A
                            # transport failure, on the other hand, needs a new session.
                            if isinstance(error, UsbSyncError):
                                failure = _failure(error)
                                if failure.FirmwareCode not in ("BUSY", "STORAGE") and failure.Category != "local-asr":
                                    raise
                            bluetooth_error(error)
                        if stop.is_set() or refresh_requested_home(link, token, bluetooth_activity):
                            return
                        with bluetooth_activity.step("settings"):
                            try:
                                send_name(link, token)
                            except (UsbSyncError, ValueError) as error:
                                bluetooth_error(error)
                            refresh_home(4)
                        if stop.is_set():
                            return
                        refresh_workspace(link, token, bluetooth_activity)
                        with bluetooth_activity.step("settings"):
                            try:
                                send_holidays(link, (token,))
                            except (UsbSyncError, ValueError) as error:
                                bluetooth_error(error)
                        # Weather can take longer than the Note's idle BLE session.
                        with bluetooth_activity.step("weather"):
                            forecast = weather.get()
                            if forecast is not None:
                                try:
                                    send_forecast(link, token, forecast)
                                except (UsbSyncError, ValueError) as error:
                                    bluetooth_error(error)
                    finally:
                        transfer_lock.release()

            bluetooth = None
            if sys.platform == "win32":
                try:
                    from bluetooth_sync import MissingNoteGatt, start_bluetooth_watcher
                except ImportError as error:
                    print(f"Kubo Note Bluetooth sync unavailable ({type(error).__name__}).", file=sys.stderr, flush=True)
                else:
                    def bluetooth_error(error):
                        _report_transport_failure(STATE, error, "bluetooth")
                        detail = str(error) if isinstance(error, MissingNoteGatt) else type(error).__name__
                        print(f"Kubo Note Bluetooth sync unavailable or interrupted ({detail}).",
                              file=sys.stderr, flush=True)

                    bluetooth = start_bluetooth_watcher(
                        enrollments.tokens, stop, drain_bluetooth, bluetooth_error,
                        enrollments=enrollments.devices, pairing=pairing if web_owner else None, enroll=enroll,
                        settings_pending=transport.wants_bluetooth if web_owner else None, pairing_lock=transfer_lock,
                        observed=transport.observe_ble if web_owner else None)
            try:
                route = SettingsRoute(transport.request, pairing)
                if web_owner:
                    from note_archive import NoteArchive

                    def archive_session(target, cancelled):
                        return transport.archive_session(target, cancelled, open_archive_usb)

                    web = serve_settings(STATE, web_owner, route, archive=NoteArchive(archive_session, transport.archive_bluetooth),
                                         presence=transport.presence)
                else:
                    web = contextlib.nullcontext()
                with web:
                    watch_paired(
                        comports, enrollments.tokens, lambda: True, drain_usb, stop,
                        lambda error: report_usb_failure(STATE, error),
                        router.flush if router is not None else None,
                        prepare_attachment=locked_prepare_usb,
                        preparation_revision=metadata_revision,
                        refresh_attachment=refresh_usb,
                    )
            finally:
                pairing.stop()
                stop.set()
                if bluetooth is not None:
                    bluetooth.join(timeout=2)
            return
        from serial.tools.list_ports import comports

        staged = []
        device, token = paired_port(comports(), args.port, tokens)
        selected_tokens = (token,)
        stage = router.stager(device, staged) if router is not None else None
        with paired_link(args.port, token) as link:
            sync_clock_for_recordings(link, selected_tokens)
            _paired_session(link, selected_tokens)
            try:
                if _recorder_protocol(link, intake=_supports_intake(bridge, device)):
                    changed, _ = _drain_recorder_work(link, token, bridge, device, stop, usb_activity,
                                                      only_note=args.note, one=True)
                    print("Kubo Note recorder work updated." if changed else "No runnable Kubo Note recorder work.")
                    return
            finally:
                with contextlib.suppress(OSError, UsbSyncError):
                    _expect_ok(link, "CLOSE")
            if not bridge.local_transcription_ready():
                raise UsbSyncError("Local Dictation is unavailable or busy.")
            result = sync_one(link, selected_tokens, bridge.transcribe_local, note=args.note,
                              stage_transcript=stage, activity=usb_activity, cached_segment=getattr(bridge,"cached_segment",None), segmented=getattr(bridge,"transcribe_segment",None), replay=bridge.replay_transcription,
                              device=device)
            try:
                send_holidays(link, selected_tokens)
            except (OSError, ValueError, UsbSyncError) as error:
                report_usb_failure(STATE, error)
        if router is not None:
            router.flush(staged)
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, UsbSyncError) as exc:
        sys.exit(str(exc))
    if result is None:
        print("No pending recording is available on Kubo Note.")
    else:
        print(f"Kubo Note saved the transcript of note {result.note} ({result.audio_bytes} WAV bytes).")


if __name__ == "__main__":
    main()
