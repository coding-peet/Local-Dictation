"""Read the paired Note's monthly archive over the transport selected in Settings."""
import base64
import binascii
from dataclasses import dataclass, field
import re
import time

from note_web import SettingsError, SettingsMessage

BLE_BLOCK_BYTES = 300
BLOCK_BYTES = 2304
# A small first batch reduces startup buffering. Later batches amortize USB authentication.
FIRST_BATCH_BLOCKS = 4
BLOCKS_PER_SESSION = 40
SESSION_SECONDS = 1.2
UINT_MAX = 2**32 - 1
MONTH = re.compile(r"(?:000000|[0-9]{4}(?:0[1-9]|1[0-2]))")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def supported_version(transport, version):
    # BLE version 2 keeps authenticated archive work alive beyond enrollment.
    return type(version) is int and ((transport == "USB" and version in (1, 2)) or
                                     (transport == "BLE" and version == 2))


def unsigned(value, maximum=UINT_MAX):
    return type(value) is int and 0 <= value <= maximum


def exchange_checked(exchange, request, session):
    if session:
        request = {**request, "session": session}
    reply = exchange(request)
    if not isinstance(reply, dict) or type(reply.get("ok")) is not bool:
        raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
    if not reply["ok"]:
        if reply.get("access") == "locked":
            raise SettingsError(SettingsMessage.ErrPasswordRequired)
        if reply.get("access") == "setup":
            raise SettingsError(SettingsMessage.ErrSetupPasswordUsb)
        code = reply.get("errorCode")
        cause = SettingsMessage.__members__.get(code) if isinstance(code, str) else None
        raise SettingsError(cause or SettingsMessage.ErrSettingsRejected)
    return reply


@dataclass(frozen=True)
class ArchiveFile:
    target: str
    id: int
    kind: str
    size: int
    session: str | None = field(default=None, repr=False)
    transport: str = "USB"


def range_bounds(ranges, size):
    """Return start and byte count for a single HTTP range, including suffix ranges."""
    if not ranges:
        return 0, size
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", ranges[0])
    if len(ranges) != 1 or not match or not size:
        raise ValueError
    first, last = match.groups()
    if not first:
        if not last or not int(last):
            raise ValueError
        length = min(size, int(last))
        return size - length, length
    start = int(first)
    end = min(size - 1, int(last)) if last else size - 1
    if start > end:
        raise ValueError
    return start, end - start + 1


class NoteArchive:
    def __init__(self, session_factory, bluetooth_batch=None):
        self.session = session_factory
        self.bluetooth_batch = bluetooth_batch

    def supports(self, transport):
        return transport == "USB" or (transport == "BLE" and self.bluetooth_batch is not None)

    def run(self, target, transport, cancelled, work):
        if not isinstance(target, str) or not target:
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
        if transport == "BLE" and self.bluetooth_batch is not None:
            return self.bluetooth_batch(target, cancelled, work)
        if transport != "USB":
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
        with self.session(target, cancelled) as exchange:
            return work(exchange)

    def verify(self, target, transport, session, cancelled):
        request = {"op": "get", "section": "health"} if transport == "BLE" else {"op": "get"}
        reply = self.run(target, transport, cancelled, lambda exchange: exchange_checked(exchange, request, session))
        data = reply.get("health" if transport == "BLE" else "device")
        if not isinstance(data, dict) or not supported_version(transport, data.get("archiveVersion")):
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)

    def listing(self, target, *, legacy, month, cursor, session=None, cancelled=lambda: False, transport="USB"):
        if (type(legacy) is not bool or not isinstance(month, str)
                or (month and not MONTH.fullmatch(month)) or not unsigned(cursor)):
            raise SettingsError(SettingsMessage.ErrInvalidRequest)
        request = {"op": "archive.list", "month": month, "legacy": legacy, "cursor": cursor}
        reply = self.run(target, transport, cancelled, lambda exchange: exchange_checked(exchange, request, session))
        items, following = reply.get("items"), reply.get("next")
        if (not isinstance(items, list) or len(items) > 64 or "next" not in reply
                or (following is not None and (not unsigned(following) or following <= cursor))):
            raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
        clean = []
        for item in items:
            if not month and isinstance(item, str) and MONTH.fullmatch(item):
                clean.append(item)
            elif (month and isinstance(item, dict) and unsigned(item.get("id"), 2**31 - 1)
                  and item["id"] > 0 and type(item.get("text")) is bool and isinstance(item.get("utc"), str)
                  and (not item["utc"] or UTC.fullmatch(item["utc"]))):
                clean.append({key: item[key] for key in ("id", "utc", "text")})
            else:
                raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
        return {"ok": True, "items": clean, "next": following}

    @staticmethod
    def _size(exchange, note, kind, session):
        reply = exchange_checked(exchange, {"op": "archive.stat", "id": note, "kind": kind}, session)
        if not unsigned(reply.get("size")):
            raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
        return reply["size"]

    def file(self, target, note, kind, *, session=None, cancelled=lambda: False, transport="USB"):
        if not unsigned(note, 2**31 - 1) or note == 0 or kind not in ("wav", "txt"):
            raise SettingsError(SettingsMessage.ErrInvalidRequest)
        size = self.run(target, transport, cancelled, lambda exchange: self._size(exchange, note, kind, session))
        return ArchiveFile(target, note, kind, size, session, transport)

    def chunks(self, file, start, length, *, cancelled=lambda: False):
        """Yield only complete batches after returning control to the transport worker."""
        if not unsigned(start) or not unsigned(length) or start + length > file.size:
            raise SettingsError(SettingsMessage.ErrInvalidRequest)
        end = start + length
        block_size = BLE_BLOCK_BYTES if file.transport == "BLE" else BLOCK_BYTES

        def read_batch(exchange):
            if self._size(exchange, file.id, file.kind, file.session) != file.size:
                raise SettingsError(SettingsMessage.ErrRefreshPage)
            batch = bytearray()
            block_limit = FIRST_BATCH_BLOCKS if offset == start else BLOCKS_PER_SESSION
            if offset == start and file.transport == "BLE":
                block_limit = 1
            deadline = time.monotonic() + SESSION_SECONDS
            while offset + len(batch) < end and len(batch) < block_size * block_limit:
                if cancelled():
                    raise ConnectionAbortedError
                position = offset + len(batch)
                size = min(block_size, end - position)
                request = {"op": "archive.read", "id": file.id, "kind": file.kind,
                           "offset": position, "length": size}
                encoded = exchange_checked(exchange, request, file.session).get("data")
                if not isinstance(encoded, str) or len(encoded) != 4 * ((size + 2) // 3):
                    raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
                try:
                    data = base64.b64decode(encoded, validate=True)
                except (ValueError, binascii.Error) as error:
                    raise SettingsError(SettingsMessage.ErrInvalidSettingsReply) from error
                if len(data) != size:
                    raise SettingsError(SettingsMessage.ErrInvalidSettingsReply)
                batch.extend(data)
                if time.monotonic() >= deadline:
                    break
            return bytes(batch)

        offset = start
        while True:
            batch = self.run(file.target, file.transport, cancelled, read_batch)
            offset += len(batch)
            if batch:
                yield batch
            if offset == end:
                return


# Existing USB qualification scripts instantiate this interface directly.
UsbArchive = NoteArchive
