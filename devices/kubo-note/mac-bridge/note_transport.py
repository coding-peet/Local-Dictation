"""Synchronize local settings jobs with the watcher's transport ownership."""
import contextlib
from collections.abc import Callable
import queue
import threading
import time
from dataclasses import dataclass, field

from note_archive import supported_version
from note_web import SettingsMessage
from note_settings import SettingsError


# Leave time for discovery, the settings GATT connection, authentication and the reply.
BLUETOOTH_SETTINGS_TIMEOUT = 40


@dataclass
class BluetoothRequest:
    body: dict
    done: threading.Event = field(default_factory=threading.Event)
    result: dict | bytes | int | None = None
    error: str = ""
    cancelled: bool = False
    archive_work: Callable | None = None


class SettingsTransport:
    def __init__(self, connected_usb, read_usb, lock, stop, bluetooth_available, known_devices=lambda: True):
        self.connected_usb, self.read_usb = connected_usb, read_usb
        self.lock, self.stop, self.bluetooth_available = lock, stop, bluetooth_available
        self.known_devices = known_devices
        self.bluetooth = queue.Queue(maxsize=1)
        self.device = None
        self.last_ble_seen = None
        self.usb_settings_waiting = threading.Event()

    def observe_ble(self, device, settings_window):
        device = device.casefold()
        if self.device == device:
            self.last_ble_seen = (device, time.monotonic()) if settings_window else None

    def presence(self, device, link):
        if self.stop.is_set() or not device or device != self.device:
            return "unknown"
        if link == "USB":
            port = self.connected_usb()
            return "usb-attached" if port and port[1].casefold() == device else "absent"
        if link == "BLE":
            seen = self.last_ble_seen
            if seen and seen[0] == device and time.monotonic() - seen[1] < 30:
                return "ble-recent"
            return "not-seen"
        return "unknown"

    def _exchange(self, body, device, exchange):
        device = device.casefold()
        payload = dict(body)
        if payload.get("op") != "get" and payload.pop("_target", self.device) != device:
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
        reply = exchange(payload)
        if body["op"] == "get" and (reply["ok"] or reply.get("access") in ("locked", "setup")):
            self.device = device
            return {**reply, "_selectedDevice": device}
        return reply

    def _acquire_usb(self, timeout):
        if not self.lock.acquire(blocking=False):
            self.usb_settings_waiting.set()
            if not self.lock.acquire(timeout=timeout):
                return False
        self.usb_settings_waiting.clear()
        return True

    def request(self, body):
        if self.stop.is_set():
            raise SettingsError(SettingsMessage.ErrWatcherStopping)
        port = self.connected_usb()
        if port is not None:
            timeout = 10 if body["op"] in ("get", "auth.save") else .3
            if not self._acquire_usb(timeout):
                raise SettingsError(SettingsMessage.ErrTransferBusy)
            try:
                if self.stop.is_set():
                    raise SettingsError(SettingsMessage.ErrWatcherStopping)
                port = self.connected_usb()
                if port is None:
                    raise SettingsError(SettingsMessage.ErrUsbAttachmentChanged)
                reply = self._exchange(body, port[1], lambda data: self.read_usb(port, data))
                return reply, "USB"
            finally:
                self.lock.release()
        return self._request_bluetooth(BluetoothRequest(body)), "BLE"

    def archive_bluetooth(self, target, cancelled, work):
        if not isinstance(target, str) or not target or self.stop.is_set() or cancelled():
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
        request = BluetoothRequest({"op": "archive.batch", "_target": target}, archive_work=work)
        return self._request_bluetooth(request, cancelled)

    def _request_bluetooth(self, request, cancelled=None):
        if not self.bluetooth_available:
            raise SettingsError(SettingsMessage.ErrBluetoothUnavailable)
        if not self.known_devices():
            raise SettingsError(SettingsMessage.ErrPairedDeviceRequired)
        try:
            self.bluetooth.put_nowait(request)
        except queue.Full as error:
            raise SettingsError(SettingsMessage.ErrSettingsBusy) from error
        if cancelled is None:
            complete = request.done.wait(BLUETOOTH_SETTINGS_TIMEOUT)
        else:
            deadline = time.monotonic() + BLUETOOTH_SETTINGS_TIMEOUT
            while not (complete := request.done.wait(.1)):
                if self.stop.is_set() or cancelled() or time.monotonic() >= deadline:
                    break
        if not complete:
            request.cancelled = True
            with self.bluetooth.mutex:
                if request in self.bluetooth.queue:
                    self.bluetooth.queue.remove(request)
                    self.bluetooth.not_full.notify()
                    raise SettingsError(SettingsMessage.ErrWakePairedNote)
            raise SettingsError(SettingsMessage.ErrRequestTimeout)
        if request.error:
            raise SettingsError(request.error)
        return request.result

    @contextlib.contextmanager
    def archive_session(self, target, cancelled, open_usb):
        """Use only the USB peer authorized by the page which requested this file."""
        if not isinstance(target, str) or not target:
            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
        deadline = time.monotonic() + 40
        while True:
            if self.stop.is_set():
                raise SettingsError(SettingsMessage.ErrWatcherStopping)
            if cancelled():
                raise ConnectionAbortedError
            if self._acquire_usb(.2):
                break
            if time.monotonic() >= deadline:
                raise SettingsError(SettingsMessage.ErrTransferBusy)
        try:
            if self.stop.is_set() or cancelled():
                raise ConnectionAbortedError
            port = self.connected_usb()
            if port is None or port[1].casefold() != target:
                raise SettingsError(SettingsMessage.ErrUsbAttachmentChanged)
            with open_usb(port) as exchange:
                yield exchange
        finally:
            self.lock.release()

    def wants_bluetooth(self, device):
        with self.bluetooth.mutex:
            if not self.bluetooth.queue:
                return False
            body = self.bluetooth.queue[0].body
            return body["op"] == "get" or body.get("_target", self.device) == device.casefold()

    def serve_bluetooth(self, device, exchange, *, keep_open=False, archive_session=None,
                        disconnected=lambda: False):
        deadline = time.monotonic() + .2
        archive_exchange = None
        archive_served = False
        with contextlib.ExitStack() as active:
            while not self.stop.is_set() and not disconnected():
                remaining = min(.2, deadline - time.monotonic())
                if (remaining <= 0 or self.usb_settings_waiting.is_set()
                        or (not self.bluetooth.empty() and not self.wants_bluetooth(device))):
                    self.usb_settings_waiting.clear()
                    return archive_served
                # Wait without claiming work. A lost GATT connection during
                # this wait must leave the next request for the new session.
                with self.bluetooth.not_empty:
                    if not self.bluetooth.queue:
                        self.bluetooth.not_empty.wait(remaining)
                        continue
                if disconnected() or self.stop.is_set():
                    return archive_served
                try:
                    request = self.bluetooth.get_nowait()
                except queue.Empty:
                    continue
                if request.cancelled:
                    continue
                try:
                    if request.archive_work is not None:
                        if request.body.get("_target") != device.casefold() or archive_session is None:
                            raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
                        if archive_exchange is None:
                            archive_exchange = active.enter_context(archive_session())
                            version_checked = False
                            # An ordinary recording advertisement also needs time for synchronization.
                            archive_deadline = time.monotonic() + 3
                        archive_served = True

                        def checked_exchange(payload):
                            nonlocal version_checked
                            if self.stop.is_set() or request.cancelled:
                                raise ConnectionAbortedError
                            if not version_checked:
                                health = {"op": "get", "section": "health"}
                                if "session" in payload:
                                    health["session"] = payload["session"]
                                reply = archive_exchange(health)
                                if not reply.get("ok"):
                                    return reply
                                fields = reply.get("health")
                                if not isinstance(fields, dict) or not supported_version("BLE", fields.get("archiveVersion")):
                                    raise SettingsError(SettingsMessage.ErrRefreshDeviceIdentity)
                                version_checked = True
                                if payload == health:
                                    return reply
                            return archive_exchange(payload)

                        request.result = request.archive_work(checked_exchange)
                        # Reuse the encrypted GATT connection and inner protocol authentication
                        # for the next HTTP batch. Release them promptly if the reader pauses.
                        deadline = time.monotonic() + .35
                        if not keep_open:
                            deadline = min(deadline, archive_deadline)
                    else:
                        active.close()
                        archive_exchange = None
                        request.result = self._exchange(request.body, device, exchange)
                        self.observe_ble(device, True)
                        if keep_open:
                            deadline = time.monotonic() + 20
                except SettingsError as error:
                    request.error = error.cause
                    if request.archive_work is not None:
                        return archive_served
                except (OSError, ValueError, RuntimeError):
                    request.error = SettingsMessage.ErrBluetoothTransferFailed
                    return archive_served
                finally:
                    request.done.set()
                if not keep_open and request.archive_work is None:
                    return archive_served
        return archive_served
