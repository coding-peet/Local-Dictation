"""Discover and mutually authenticate a paired Kubo Note before transporting encrypted frames."""
import asyncio
import hashlib
import hmac
import re
import secrets
import struct
import threading
import time
from concurrent.futures import TimeoutError as FutureTimeout
from contextlib import asynccontextmanager

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


SERVICE = "a7727a10-7a9d-4bdd-aaf5-d3e331eddf71"
CAPABILITY = "a7727a11-7a9d-4bdd-aaf5-d3e331eddf71"
REQUEST = "a7727a12-7a9d-4bdd-aaf5-d3e331eddf71"
RESPONSE = "a7727a13-7a9d-4bdd-aaf5-d3e331eddf71"
SIGNAL = "a7727a14-7a9d-4bdd-aaf5-d3e331eddf71"
GATT_ENDPOINTS = ((CAPABILITY, "CAPABILITY"), (REQUEST, "REQUEST"),
                  (RESPONSE, "RESPONSE"), (SIGNAL, "SIGNAL"))
SETTINGS_GATT_TIMEOUT = 18
SETTINGS_HANDSHAKE_TIMEOUT = 10

IDENTITY_LABEL = b"KUBO_BLE_V1 identity"
KEY_INFO = b"KUBO_BLE_V2 keys"
PALA_VERSION = b"\x02"
BRIDGE_HELLO = b"\x01"
NONCE_BYTES = 16
KEY_BYTES = 32
MAX_PACKET = 512
TAG_BYTES = 16
AUDIO_REQUEST = 0x03
AUDIO_FRAGMENT = b"\x02"
AUDIO_OFFSET_BYTES = 4
MAX_AUDIO_BLOCK = 4096
MAX_AUDIO_NOTIFICATIONS = 32


def identity(token):
    return hmac.digest(token.encode("ascii"), IDENTITY_LABEL, hashlib.sha256)[:6]


class MissingNoteGatt(OSError):
    pass


def require_note_gatt(client):
    service = client.services.get_service(SERVICE)
    if service is None:
        raise MissingNoteGatt("missing GATT: SERVICE")
    missing = [name for endpoint, name in GATT_ENDPOINTS if service.get_characteristic(endpoint) is None]
    if missing:
        raise MissingNoteGatt("missing GATT: " + ", ".join(missing))


class BleFrames:
    def __init__(self, key, *, host):
        if len(key) != KEY_BYTES:
            raise ValueError("Invalid Kubo Note BLE session key.")
        self.cipher = AESGCM(key)
        self.send_direction = int(not host)
        self.read_direction = int(host)
        self.sent = 0
        self.received = 0

    @staticmethod
    def nonce(direction, sequence):
        return direction.to_bytes(4, "big") + sequence.to_bytes(8, "big")

    def seal(self, plaintext):
        if not 0 < len(plaintext) <= MAX_PACKET - TAG_BYTES:
            raise ValueError("Kubo Note BLE command exceeds the frame limit.")
        packet = self.cipher.encrypt(self.nonce(self.send_direction, self.sent), plaintext, None)
        self.sent += 1
        return packet

    def open(self, packet, *, max_packet=MAX_PACKET):
        if not TAG_BYTES < len(packet) <= max_packet:
            raise ValueError("Invalid Kubo Note BLE frame length.")
        plaintext = self.cipher.decrypt(self.nonce(self.read_direction, self.received), packet, None)
        self.received += 1
        return plaintext


class BleLink:
    """Provide the USB worker's synchronous byte interface from a BLE worker thread."""

    read_chunk = 224
    write_chunk = 224
    settings_frame_limit = MAX_PACKET - TAG_BYTES
    audio_block_limit = MAX_AUDIO_BLOCK

    def __init__(self, client, loop):
        self.client = client
        self.loop = loop
        self.buffer = bytearray()
        self.ready = asyncio.Event()
        self.audio_packet = None
        self.audio_packet_size = 0
        self.frames = None
        self.handshake_started = False
        self.failed = False

    @classmethod
    @asynccontextmanager
    async def connect(cls, client_type, device, **options):
        loop = asyncio.get_running_loop()

        # Keep each callback bound to its own session, even after a reconnect.
        def disconnected(_client):
            loop.call_soon_threadsafe(link._on_disconnect)

        client = client_type(device, disconnected_callback=disconnected, **options)
        link = cls(client, loop)
        async with client:
            yield link

    def _on_disconnect(self):
        self.failed = True
        self.ready.set()

    async def initialize(self, token):
        if self.handshake_started:
            raise OSError("The Kubo Note BLE connection has already attempted authentication.")
        self.handshake_started = True
        try:
            capability = bytes(await self.client.read_gatt_char(CAPABILITY, use_cached=False))
            if len(capability) != 1 + NONCE_BYTES or capability[:1] != PALA_VERSION:
                raise ValueError("Kubo Note does not support the required BLE authentication protocol.")
            bridge_nonce = secrets.token_bytes(NONCE_BYTES)
            keys = HKDF(algorithm=hashes.SHA256(), length=2 * KEY_BYTES,
                        salt=capability[1:] + bridge_nonce, info=KEY_INFO).derive(token.encode("ascii"))
            auth_key, session_key = keys[:KEY_BYTES], keys[KEY_BYTES:]
            transcript = capability + bridge_nonce
            bridge_proof = hmac.digest(auth_key, b"bridge" + transcript, "sha256")
            await self.client.start_notify(SIGNAL, self._on_ready)
            proof = await self._request(BRIDGE_HELLO + bridge_nonce + bridge_proof)
            expected = PALA_VERSION + hmac.digest(auth_key, b"pala" + transcript, "sha256")
            if len(proof) != len(expected) or not hmac.compare_digest(proof, expected):
                raise ValueError("Kubo Note BLE authentication failed.")
            self.frames = BleFrames(session_key, host=True)
        except (Exception, asyncio.CancelledError):
            self.failed = True
            raise

    def _on_ready(self, _characteristic, data):
        if data == b"\x01":
            self.ready.set()
        elif self.audio_packet is not None and not self.ready.is_set() and data[:1] == AUDIO_FRAGMENT:
            self.audio_packet.extend(data[1:])
            if len(data) == 1 or len(self.audio_packet) >= self.audio_packet_size:
                self.ready.set()

    @property
    def preferred_audio_block_size(self):
        # ATT uses three bytes and the stream adds one fragment marker.
        fragment_size = min(243, max(19, self.client.mtu_size - 4))
        return min(self.audio_block_limit, MAX_AUDIO_NOTIFICATIONS * fragment_size - AUDIO_OFFSET_BYTES - TAG_BYTES)

    async def _send_and_wait(self, packet):
        self.ready.clear()
        framed = len(packet).to_bytes(2, "big") + packet
        chunk_size = min(MAX_PACKET, max(20, self.client.mtu_size - 3))
        for offset in range(0, len(framed), chunk_size):
            self._require_connected()
            await self.client.write_gatt_char(REQUEST, framed[offset:offset + chunk_size], response=True)
        await self.ready.wait()
        self._require_connected()

    async def _request(self, packet):
        await self._send_and_wait(packet)
        return await self.client.read_gatt_char(RESPONSE, use_cached=False)

    async def _exchange(self, data):
        reply = await self._request(self.frames.seal(data))
        return self.frames.open(reply)

    async def _read_audio_block(self, offset, length):
        expected_size = AUDIO_OFFSET_BYTES + length + TAG_BYTES
        self.audio_packet = bytearray()
        self.audio_packet_size = expected_size
        try:
            request = struct.pack("!BIH", AUDIO_REQUEST, offset, length)
            await self._send_and_wait(self.frames.seal(request))
            if len(self.audio_packet) != expected_size:
                raise ValueError("Incomplete Kubo Note BLE audio block.")
            reply = self.frames.open(bytes(self.audio_packet), max_packet=expected_size)
            if int.from_bytes(reply[:AUDIO_OFFSET_BYTES], "big") != offset:
                raise ValueError("The Kubo Note BLE audio block has the wrong offset.")
            return reply[AUDIO_OFFSET_BYTES:]
        finally:
            self.audio_packet = None

    def _require_connected(self):
        if self.failed:
            raise OSError("The Kubo Note BLE session has ended.")

    def _require_active(self):
        self._require_connected()
        if self.frames is None:
            raise OSError("Kubo Note BLE authentication is incomplete.")

    def _wait(self, operation):
        request = asyncio.run_coroutine_threadsafe(operation, self.loop)
        try:
            return request.result(timeout=8)
        except Exception as error:
            self.failed = True
            if isinstance(error, FutureTimeout):
                request.cancel()
            raise OSError("The Kubo Note BLE exchange was interrupted.") from error

    def write(self, data):
        self._require_active()
        self.buffer.extend(self._wait(self._exchange(data)))
        return len(data)

    def read_audio_block(self, offset, length):
        self._require_active()
        if not 0 <= offset <= 0xffffffff or not 0 < length <= self.audio_block_limit:
            raise ValueError("Invalid Kubo Note BLE audio block request.")
        return self._wait(self._read_audio_block(offset, length))

    def read_until(self, terminator, limit):
        found = self.buffer.find(terminator, 0, limit)
        size = found + len(terminator) if found >= 0 else min(len(self.buffer), limit)
        result = bytes(self.buffer[:size])
        del self.buffer[:size]
        return result


async def _enroll_bluetooth(device, job, client_type, broker, enroll, transfer_lock):
    from note_web import SettingsMessage

    from note_bluetooth_pair import windows_numeric_pair
    from note_settings import SettingsError, decode_response, encode_request

    if transfer_lock is not None and not transfer_lock.acquire(blocking=False):
        job.finish(SettingsMessage.ErrPairTransferBusy)
        return
    try:
        await asyncio.wait_for(windows_numeric_pair(device, job), max(.1, job.deadline - time.monotonic()))
        if not job.pending():
            return
        loop = asyncio.get_running_loop()
        async with BleLink.connect(client_type, device, timeout=6) as link:
            await asyncio.wait_for(link.client.start_notify(SIGNAL, link._on_ready), 6)

            def exchange(data):
                packet = encode_request(data)
                if len(packet) > MAX_PACKET:
                    raise SettingsError(SettingsMessage.ErrBluetoothRequestTooLarge)
                request = asyncio.run_coroutine_threadsafe(link._request(packet), loop)
                try:
                    return decode_response(request.result(timeout=6))
                except FutureTimeout:
                    request.cancel()
                    raise SettingsError(SettingsMessage.ErrBluetoothPairNoReply)

            await asyncio.to_thread(broker.run, job, lambda pending: enroll(pending, exchange))
    except SettingsError as error:
        job.finish(str(error))
    except Exception:
        job.finish(SettingsMessage.ErrBluetoothEnrollmentFailed)
    finally:
        if transfer_lock is not None:
            transfer_lock.release()


async def watch_bluetooth(tokens, stop, drain, on_error, *, enrollments=None, pairing=None,
                          enroll=None, settings_pending=None, pairing_lock=None, observed=None):
    from bleak import BleakClient, BleakScanner

    def available():
        configured = tokens() if callable(tokens) else tokens
        known = [(device, token) for device, token in configured.items()
                 if isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,128}", token)]
        tagged = {identity(token): (device, token) for device, token in known}
        legacy = {"Kubo-" + tag.hex(): peer for tag, peer in tagged.items()}
        if enrollments is not None:
            tagged.update({bytes.fromhex(record["advertiser"]): (device, record["token"])
                           for device, record in enrollments().items()})
        return known, tagged, legacy

    if not callable(tokens) and not available()[0] and pairing is None:
        return
    loop = asyncio.get_running_loop()

    async def scan():
        # A scanner may still dispatch an advertisement after it stops. Never let
        # that callback select the peer or transport mode for a later scan.
        found = loop.create_future()

        def discover(device, data):
            if found.done() or (SERVICE not in data.service_data and SERVICE not in data.service_uuids):
                return
            _, peers, legacy_names = available()
            settings_window = False
            delivery_only = False
            if SERVICE in data.service_data:
                tag = data.service_data[SERVICE]
                settings_window = len(tag) == 7 and tag[:1] in (b"P", b"S")
                delivery_only = len(tag) == 7 and tag[:1] == b"D"
                if settings_window:
                    # Only a physical enrollment window can accept a new pairing.
                    job = pairing.claim_ble() if tag[:1] == b"P" and pairing is not None else None
                    if job is not None:
                        found.set_result((device, None, None, job, settings_window, False))
                        return
                    peer = peers.get(tag[1:])

                else:
                    peer = peers.get(tag[1:] if delivery_only else tag)
            elif SERVICE in data.service_uuids:
                peer = legacy_names.get(data.local_name)
            else:
                peer = None
            if peer:
                if observed is not None:
                    observed(peer[0], settings_window)
                if settings_window and (settings_pending is None or not settings_pending(peer[0])):
                    return
                found.set_result((device, *peer, None, settings_window, delivery_only))

        try:
            async with BleakScanner(detection_callback=discover):
                while not stop.is_set() and not found.done():
                    await asyncio.wait((found,), timeout=1)
                if not stop.is_set():
                    return found.result()
        except (Exception, asyncio.CancelledError):
            # A scanner shutdown failure must not strand the pairing request
            # claimed by discover() until its 90-second deadline.
            if found.done() and not found.cancelled():
                _, _, _, job, _, _ = found.result()
                if job is not None:
                    from note_web import SettingsMessage
                    job.finish(SettingsMessage.ErrBluetoothEnrollmentFailed)
            raise
        finally:
            found.cancel()

    scan_error = None
    while not stop.is_set():
        try:
            match = await scan()
            if match is None:
                return
            device, device_id, token, job, settings_window, delivery_only = match
            scan_error = None
        except Exception as error:
            if scan_error is not type(error):
                on_error(error)
                scan_error = type(error)
            await asyncio.to_thread(stop.wait, 5)
            continue

        try:
            if stop.is_set():
                return
            if job is not None:
                await _enroll_bluetooth(device, job, BleakClient, pairing, enroll, pairing_lock)
                continue
            # An uncached value read does not refresh WinRT's characteristic list.
            # A single WinRT GATT operation can wait seven seconds on an unreachable peer.
            connect_timeout = SETTINGS_GATT_TIMEOUT if settings_window else 6
            handshake_timeout = SETTINGS_HANDSHAKE_TIMEOUT if settings_window else 6
            async with BleLink.connect(BleakClient, device, timeout=connect_timeout, services=[SERVICE],
                                       winrt={"use_cached_services": False}) as link:
                require_note_gatt(link.client)
                await asyncio.wait_for(link.initialize(token), timeout=handshake_timeout)
                if delivery_only:
                    await asyncio.to_thread(drain, link, device_id, token, False, delivery_only=True)
                else:
                    await asyncio.to_thread(drain, link, device_id, token, settings_window)
        except Exception as error:
            if observed is not None and device_id is not None:
                observed(device_id, False)
            if not stop.is_set():
                on_error(error)
                await asyncio.to_thread(stop.wait, 1)


def start_bluetooth_watcher(tokens, stop, drain, on_error, **settings):
    def run():
        try:
            asyncio.run(watch_bluetooth(tokens, stop, drain, on_error, **settings))
        except Exception as error:
            if not stop.is_set():
                on_error(error)

    thread = threading.Thread(target=run, name="Kubo Note Bluetooth sync", daemon=True)
    thread.start()
    return thread
