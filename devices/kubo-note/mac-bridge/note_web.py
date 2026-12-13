"""Loopback-only settings for the Local Dictation-owned Note watcher."""
import contextlib
from dataclasses import dataclass, field, replace
from enum import Enum
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import select
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from holidays import DEFAULT_HOLIDAY_COUNTRY, HOLIDAY_COUNTRIES
from weather import _location_parts


class SettingsMessage(str, Enum):
    # Keep the typed cause when existing transport queues forward str(error).
    def __str__(self):
        return self

    # BEGIN generated settings error codes
    ErrPairTransferBusy = "The current Note transfer is busy. Try pairing again shortly."
    ErrBluetoothEnrollmentFailed = "Bluetooth Numeric Comparison or enrollment could not finish. Try again or use USB."
    ErrBluetoothRequestTooLarge = "The Bluetooth pairing request is too large."
    ErrBluetoothPairNoReply = "The Note did not answer the Bluetooth pairing request."
    ErrWindowsDeviceUnknown = "Windows could not identify the Bluetooth Note."
    ErrWindowsDeviceUnavailable = "Windows could not open the Bluetooth Note."
    ErrWindowsPairingNeedsReset = "Remove this exact Note in Windows Bluetooth settings and retry, or pair over USB."
    ErrWindowsPairStartFailed = "Windows could not start pairing with this Note."
    ErrPairCodeUnconfirmed = "Bluetooth Numeric Comparison was not confirmed on both devices."
    ErrUnsupportedSetting = "The requested Note setting is invalid or unsupported."
    ErrInvalidTrashReply = "The Note returned an invalid Trash reply."
    ErrPairCancelledOrExpired = "Pairing cancelled or expired."
    ErrInvalidField = "A Note settings field has an invalid value."
    ErrPasswordFormat = "Use 8 to 48 printable ASCII characters for the password."
    ErrSettingsRejected = "The Note rejected the settings request."
    ErrInvalidSettingsReply = "The Note returned an invalid settings reply."
    ErrPasswordRepeat = "Enter the new password twice."
    ErrInvalidSession = "The Note returned an invalid sign-in session."
    ErrRestartPromptMissing = "The Note did not open a restart confirmation."
    ErrInvalidAuditReport = "The Note returned an invalid storage check report."
    ErrInvalidPairingFile = "The local Bridge pairing file is invalid."
    ErrInvalidPairReceipt = "The Note returned an invalid pairing receipt."
    ErrPairRejected = "The Note rejected pairing. Open its pairing menu and try again."
    ErrInvalidPairTicket = "The Note returned an invalid pairing ticket."
    ErrInvalidDisplayPages = "Invalid display page settings."
    ErrInvalidCodexLimit = "Invalid Codex limit selection."
    ErrPasswordRequired = "Enter the Note password."
    ErrSetupPasswordUsb = "Set the Note password over USB."
    ErrIncorrectPassword = "Incorrect password."
    ErrLoginBackoff = "Wait before trying again."
    ErrPasswordSaveFailed = "Could not save the Note password."
    ErrInvalidIdentityFile = "The local Bridge identity file is invalid."
    ErrPairWindowExpired = "Pairing timed out. Open pairing on the Note again."
    ErrPairIncomplete = "Pairing could not finish. Reopen pairing on the Note and try again."
    ErrAuthenticationOrConnectionFailed = "The paired Note could not be reached or authenticated."
    ErrChoosePairTransport = "Choose USB or Bluetooth for pairing."
    ErrBluetoothRuntimeMissing = "Bluetooth pairing requires the Windows Bridge Bluetooth runtime."
    ErrPairAlreadyActive = "Finish the current Note pairing before starting another."
    ErrPairRequestExpired = "This pairing request has expired."
    ErrWindowsPairSaveFailed = "Windows could not save the pairing. Remove this Bridge on the Note and retry."
    ErrCertificateRejected = "The Note rejected the Bridge HTTPS certificate."
    ErrPairNotFinished = "The Note did not finish pairing."
    ErrCodexLoginRequired = "Codex CLI is unavailable or signed out. Run codex login, then check again."
    ErrWaitForPairCode = "Wait for the Bluetooth code before confirming its match."
    ErrConfirmPairCode = "Confirm or cancel the code."
    ErrRefreshDeviceIdentity = "Refresh Note settings before changing this device."
    ErrWatcherStopping = "The local Note watcher is stopping."
    ErrBluetoothUnavailable = "Connect the paired Note by USB. Bluetooth Bridge is unavailable."
    ErrPairedDeviceRequired = "Pair a Note first or connect the paired Note by USB."
    ErrRequestTimeout = "The Note did not finish in time. Refresh its settings before retrying."
    ErrTransferBusy = "The current Note transfer is busy. Try again shortly."
    ErrSettingsBusy = "The current Note settings request is busy."
    ErrBluetoothTransferFailed = "Bluetooth settings transfer failed. Wake the Note and try again."
    ErrUsbAttachmentChanged = "The USB connection changed. Reconnect the Note and refresh its settings."
    ErrWakePairedNote = "Wake the paired Note and retry, or connect it by USB."
    ErrInvalidLocalSettings = "Expected a local settings object."
    ErrInvalidProcessingMode = "Invalid Bridge processing mode."
    ErrChooseProcessingMode = "Select a Bridge processing mode."
    ErrBridgeNameMissing = "Enter a Bridge name."
    ErrBridgeNameTooLong = "Enter a Bridge name of up to 24 bytes."
    ErrInvalidHolidayCountry = "Select a supported holiday country."
    ErrTaskListNameRequired = "Enter the exact name of an existing Google Tasks list."
    ErrCalendarIdRequired = "Enter a calendar ID or use primary for your personal calendar."
    ErrRefreshPage = "Refresh the Note settings page."
    ErrOpenFromLocalDictation = "Open Note settings from Local Dictation."
    ErrUnknownOperation = "Unknown settings operation."
    ErrInvalidRequest = "Invalid settings request."
    ErrSettingsUnavailable = "Note settings are temporarily unavailable."
    ErrConnectTasksList = "Connect Google Tasks and enter one existing list name."
    ErrUnknownPage = "Unknown settings page."
    ErrFirmwareNoReply = "The Note did not answer. Check that its firmware supports browser settings."
    ErrRequestSendFailed = "The Note settings request could not be sent."
    ErrPasswordChangeUnconfirmed = "The Note did not confirm the password change. Keep the Note awake and try again."
    ErrReplyTooLarge = "The Note settings reply exceeded its size limit."
    ErrInvalidPageList = "The Note settings page list is invalid."
    ErrSettingsListTooLarge = "The Note settings list is too large."
    ErrMultipleUsbNotes = "Connect only one Note by USB for settings."
    ErrUsbPairMenuRequired = "Connect the Note by USB and open its pairing menu."
    ErrSettingsListReadFailed = "The Note settings list could not be read."
    ErrInvalidBridgeCertificate = "The paired Bridge HTTPS certificate is invalid."
    ErrPairPending = "A pairing request is already pending."
    ErrBridgePortRequired = "A valid Bridge port is required."
    ErrAuthenticateFirst = "Authenticate the Note connection first."
    ErrRemoveBridgeFailed = "Bridge was not removed."
    ErrCertificateNeedsPem = "Certificate must use PEM text."
    ErrCertificateUploadUnavailable = "Certificate upload is unavailable."
    ErrInvalidRestartMode = "Choose a supported restart."
    ErrInvalidSyncMode = "Choose a supported sync timing."
    ErrInvalidPasswordPolicy = "Choose whether a password is required."
    ErrUsbRequiredForPassword = "Connect the Note by USB to change its password."
    ErrUsbRequiredForPolicy = "Connect the paired Note by USB to change password protection."
    ErrCreateTicketFailed = "Could not create a pairing ticket."
    ErrEmptyTrashFailed = "Could not empty Trash. Refresh to see what remains."
    ErrPasswordStorageUnavailable = "Could not open Note password storage."
    ErrSessionCreateFailed = "Could not open a sign-in session."
    ErrReadTrashFailed = "Could not read the Note's Trash."
    ErrRetentionSaveFailed = "Could not save Trash retention. Choose 1 to 3650 days."
    ErrPolicySaveFailed = "Could not save password protection."
    ErrDeviceSaveFailed = "Could not save the Note settings."
    ErrPageSaveFailed = "Could not save the display pages."
    ErrRadioSaveFailed = "Could not save the radio settings."
    ErrSleepSaveFailed = "Could not save the sleep timeout."
    ErrSyncSaveFailed = "Could not save the sync timing."
    ErrWifiSaveFailed = "Could not save this Wi-Fi profile."
    ErrPrioritySaveFailed = "Could not save wireless sync priority."
    ErrCertificateWriteFailed = "Could not store certificate chunk."
    ErrEnrollmentNeedsApproval = "Enrollment requires the current physical USB or approved Bluetooth connection."
    ErrInvalidPrivateAddress = "Enter a private IPv4 address with an optional port, or leave the field empty."
    ErrInvalidSleepTimeout = "Enter a timeout from 1 to 99 minutes or use Default."
    ErrDeviceBusy = "Finish the current activity or confirmation first."
    ErrInvalidBridgeOrder = "Invalid Bridge order."
    ErrInvalidDeviceRequest = "Invalid Note settings request."
    ErrInvalidTrashIndex = "Invalid Trash entry index."
    ErrInvalidCertificateChunk = "Invalid certificate chunk."
    ErrInvalidCertificateEnding = "Invalid certificate ending."
    ErrBridgeOrderSaveFailed = "Invalid or unsaved Bridge order."
    ErrInvalidPageIndex = "Invalid page index."
    ErrInvalidPeer = "Invalid peer id, name or Bridge address."
    ErrInvalidPage = "Invalid settings page."
    ErrDeviceTicketExpired = "Pairing request expired."
    ErrPeerSlotsUnavailable = "Peer id already exists or all five slots are in use."
    ErrSetupPasswordPairedUsb = "Set the Note password from a paired USB connection."
    ErrWirelessLoginOnly = "Sign-in is available on a wireless connection."
    ErrRestoreFailed = "The recording could not be restored."
    ErrTrashEntryChanged = "This Trash entry has changed. Refresh Trash."
    ErrConfirmEmptyTrash = "Type EMPTY TRASH to permanently delete trashed recordings."
    ErrPeerSaveFailed = "Unable to save the peer or its Bridge certificate."
    ErrCertificateOffset = "Unexpected certificate offset."
    ErrUnsupportedDeviceOp = "Unsupported Note settings operation."
    ErrUnsupportedTrashOp = "Unsupported Trash operation."
    ErrRemoveWifiFailed = "Wi-Fi profile was not removed."
    ErrMissingRequestHeader = "Missing settings request header."
    ErrInvalidRequestSignature = "Invalid settings request signature."
    ErrOpenNoteAddress = "Open the address shown on the Note."
    ErrDeveloperUsbRequired = "Connect the paired Note by USB to change developer mode."
    ErrDeveloperSaveFailed = "Could not safely set developer mode."
    # END generated settings error codes


ARCHIVE_PAGE = Path(__file__).with_name("note_archive.html")
PAGE = Path(__file__).resolve().parents[1] / "pala_note" / "src" / "app" / "note_settings_page.inc"
API = "/api/note-settings"
NOTE_SESSION_HEADER = "X-Pala-Note-Session"


def valid_note_session(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{48}", value) is not None
PREFERENCES = "note-bridge-preferences.json"
PROCESSING = "bridge-processing.json"
DISCOVERY = "note-settings-runtime.json"
MAX_BODY = 2_048
NO_CACHE = "no-store"
FILE_IDLE_SECONDS = 300


def read_object(path):
    try:
        result = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    if not isinstance(result, dict):
        raise ValueError(SettingsMessage.ErrInvalidLocalSettings)
    return result


def atomic_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as stream:
            scratch = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False)
        os.replace(scratch, path)
    finally:
        if scratch is not None:
            scratch.unlink(missing_ok=True)


def processing_config(state, config):
    """Apply the per-user mode and routing preferences to the pairing profile."""
    settings = read_object(state / PROCESSING)
    legacy_mode = "kubo" if config.get("destination") in ("google", "apple") or config.get("google_routes") else "transcribe"
    mode = settings.get("mode", config.get("processing_mode", legacy_mode))
    if mode not in ("transcribe", "kubo"):
        raise ValueError(SettingsMessage.ErrInvalidProcessingMode)
    bindings = dict(config.get("google_routes", {}))
    if "general" in settings:
        general = settings["general"]
        if general is None:
            bindings.pop("general", None)
        else:
            bindings["general"] = general
    configured_google = bool(settings.get("general") or settings.get("calendar"))
    return {**config, "processing_mode": mode, "google_routes": bindings,
            "destination": "google" if configured_google else config.get("destination"),
            "personal_note_collection": settings.get("personalNoteCollection", config.get("personal_note_collection", False)),
            "calendar": settings.get("calendar", config.get("calendar", ""))}


def processing_preferences(state):
    config = processing_config(state, read_object(state / "config.json"))
    general = config["google_routes"].get("general", {})
    return {"mode": config["processing_mode"], "taskList": general.get("title", ""),
            "calendarId": config.get("calendar", ""),
            "tasksLoginConfigured": (state / "google-tasks-token.json").is_file(),
            "calendarLoginConfigured": (state / "google-token.json").is_file(),
            "workspaceLoginConfigured": (state / "workspace-read-token.json").is_file()}


def save_processing_preferences(state, mode, task_list, calendar_id):
    if mode not in ("transcribe", "kubo"):
        raise ValueError(SettingsMessage.ErrChooseProcessingMode)
    path = state / PROCESSING
    settings = read_object(path)
    if mode == "kubo":
        if not isinstance(task_list, str) or len(task_list.strip()) > 120 or any(not c.isprintable() for c in task_list):
            raise ValueError(SettingsMessage.ErrTaskListNameRequired)
        if not isinstance(calendar_id, str) or re.fullmatch(r"[^\s\x00-\x1f]{0,240}", calendar_id.strip()) is None:
            raise ValueError(SettingsMessage.ErrCalendarIdRequired)
        before = processing_config(state, read_object(state / "config.json"))
        target = before["google_routes"].get("general")
        task_list = task_list.strip()
        if task_list and (not target or target.get("title") != task_list):
            from pala_google import bound_task_list

            try:
                target = bound_task_list(state, task_list)
            except RuntimeError as error:
                raise ValueError(SettingsMessage.ErrConnectTasksList) from error
        settings.update(general=target if task_list else None, calendar=calendar_id.strip())
    settings["mode"] = mode
    atomic_write(path, settings)
    return processing_preferences(state)


def bridge_preferences(state, legacy):
    value = read_object(state / PREFERENCES)
    return {"name": value.get("name", legacy.get("PalaBridgeName") or "Local Dictation"),
            "weatherLocation": value.get("weatherLocation", legacy.get("PalaWeatherLocation") or ""),
            "holidayCountry": value.get("holidayCountry", DEFAULT_HOLIDAY_COUNTRY)}


_preferences_thread_lock = threading.Lock()


@contextlib.contextmanager
def _locked_bridge_preferences(state):
    # The desktop command and the browser writer share this cross-process lock.
    state.mkdir(parents=True, exist_ok=True)
    with _preferences_thread_lock, (state / "note-bridge-preferences.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if lock.tell() == 0:
                lock.write(b"\\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def save_bridge_name(state, name, legacy):
    return patch_bridge_preferences(state, {"name": name}, legacy)


def patch_bridge_preferences(state, changes, legacy):
    if (not isinstance(changes, dict) or set(changes) - {"name", "weatherLocation", "holidayCountry"}
            or any(not isinstance(value, str) for value in changes.values())):
        raise ValueError(SettingsMessage.ErrInvalidRequest)
    with _locked_bridge_preferences(state):
        current = bridge_preferences(state, legacy)
        if not changes:
            return current
        current.update(changes)
        return _save_bridge_preferences(state, current["name"], current["weatherLocation"], current["holidayCountry"])


def save_bridge_preferences(state, name, weather_location, holiday_country=None):
    with _locked_bridge_preferences(state):
        return _save_bridge_preferences(state, name, weather_location, holiday_country)


def _save_bridge_preferences(state, name, weather_location, holiday_country=None):
    if not isinstance(name, str):
        raise ValueError(SettingsMessage.ErrBridgeNameMissing)
    name = name.strip()
    if not name or len(name.encode("utf-8")) > 24 or any(not char.isprintable() for char in name):
        raise ValueError(SettingsMessage.ErrBridgeNameTooLong)
    town, country = _location_parts(weather_location)
    location = f"{town}, {country}" if country else town
    if holiday_country is None:
        holiday_country = bridge_preferences(state, {})["holidayCountry"]
    if holiday_country not in HOLIDAY_COUNTRIES:
        raise ValueError(SettingsMessage.ErrInvalidHolidayCountry)
    value = {"name": name, "weatherLocation": location, "holidayCountry": holiday_country}
    atomic_write(state / PREFERENCES, value)
    return value


def settings_page(path=PAGE):
    source = path.read_bytes().replace(b"\r\n", b"\n").strip()
    start, end = b'R"PALAHTML(', b')PALAHTML"'
    if not source.startswith(start) or not source.endswith(end):
        raise ValueError("Shared Note settings page has an unexpected format.")
    return source[len(start):-len(end)]


@dataclass(frozen=True)
class PageGrant:
    device: str | None
    archive_link: str | None
    language: str = "en"
    session: str | None = field(default=None, repr=False)
    archive_only: bool = False
    settings_link: str | None = None


class SettingsHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, route, page, *, archive=None, presence=None):
        super().__init__(("127.0.0.1", 0), SettingsHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.archive = archive
        self.files = {}
        self.archive_visits = {}
        self.nonces = {}
        self.nonce_lock = threading.Lock()
        self.target_key = secrets.token_bytes(32)
        self.route = route
        self.presence = presence
        self.page = page

    def issue(self, store, value, lifetime):
        with self.nonce_lock:
            now = time.monotonic()
            for key in [key for key, (expiry, _) in store.items() if expiry <= now]:
                del store[key]
            if len(store) >= 64:
                del store[next(iter(store))]
            token = secrets.token_urlsafe(32)
            store[token] = (now + lifetime, value)
            return token

    def file_used(self, key, file):
        # Audio players may make a series of Range requests several minutes apart.
        with self.nonce_lock:
            entry = self.files.get(key)
            now = time.monotonic()
            if entry is not None and entry[0] > now and entry[1] is file:
                del self.files[key]
                self.files[key] = (now + FILE_IDLE_SECONDS, file)

    def lookup(self, store, key):
        with self.nonce_lock:
            entry = store.get(key)
            if entry is not None and entry[0] > time.monotonic():
                return entry[1]
        return None


class SettingsHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        # Provisioning input and query strings must not reach an access log.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def _header(self, name, value):
        return self.headers.get_all(name, []) == [value]

    def _note_session(self, data):
        data.pop("session", None)
        tokens = self.headers.get_all(NOTE_SESSION_HEADER, [])
        if len(tokens) == 1 and valid_note_session(tokens[0]):
            data["session"] = tokens[0]
        return data

    def _same_site(self):
        origins = self.headers.get_all("Origin", [])
        sites = self.headers.get_all("Sec-Fetch-Site", [])
        destinations = self.headers.get_all("Sec-Fetch-Dest", [])
        refs = self.headers.get_all("Referer", [])
        return (self.client_address[0] == "127.0.0.1" and self._header("Host", self.server.host)
                and origins in ([], [self.server.origin]) and sites in ([], ["none"], ["same-origin"])
                and len(destinations) <= 1 and not any(d in ("iframe", "frame", "embed", "object") for d in destinations)
                and (not refs or (len(refs) == 1 and refs[0].startswith(self.server.origin + "/"))))

    def _headers(self, status, content_type, length):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", NO_CACHE)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "img-src 'self' data:; connect-src 'self'; media-src 'self'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'self'")

    def _send(self, status, payload, content_type, *, cookie=None):
        self._headers(status, content_type, len(payload))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        with contextlib.suppress(BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.wfile.write(payload)

    def _json(self, status, result, *, cookie=None):
        cause = result.get("error")
        if isinstance(cause, SettingsMessage):
            result = {**result, "errorCode": cause.name}
        self._send(status, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                   cookie=cookie)

    def _error(self, status, message):
        self._json(status, {"ok": False, "error": message})

    def do_GET(self):
        if not self._same_site():
            self._error(403, SettingsMessage.ErrOpenFromLocalDictation)
        elif self.path in ("/settings", "/note-settings"):
            self._send(200, self.server.page, "text/html; charset=utf-8")
        elif self.path in ("/archive", "/archive?") and self.server.archive is not None:
            self._send(200, ARCHIVE_PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path.startswith("/archive/file/"):
            self._archive_file()
        elif self.path == API + "/status":
            token = self.headers.get("X-Pala-CSRF", "")
            grant = self.server.lookup(self.server.nonces, token)
            if (not self._header("X-Pala-Settings", "1") or not self._header("X-Pala-CSRF", token)
                    or not grant or grant.archive_only or not grant.settings_link or self.server.presence is None):
                self._error(403, SettingsMessage.ErrRefreshPage)
                return
            try:
                state = self.server.presence(grant.device, grant.settings_link)
            except (OSError, ValueError, RuntimeError):
                state = "unknown"
            self._json(200, {"state": state})
        elif self.path == API:
            if self._header("X-Pala-Settings", "1"):
                if "X-Pala-Archive-Target" in self.headers or "X-Pala-Archive-Transport" in self.headers:
                    self._archive_visit()
                else:
                    self._dispatch(self._note_session({"op": "get"}), include_csrf=True)
            else:
                self._error(403, SettingsMessage.ErrOpenFromLocalDictation)
        else:
            self._error(404, SettingsMessage.ErrUnknownPage)

    def _cancelled(self):
        try:
            readable, _, _ = select.select([self.connection], [], [], 0)
            return bool(readable) and not self.connection.recv(1, socket.MSG_PEEK)
        except (OSError, ValueError):
            return True

    def _target_key(self, device):
        return hmac.digest(self.server.target_key, device.encode("utf-8"), "sha256").hex()

    def _open_archive(self, grant):
        # The tab retains only its public target key and link across navigation.
        # This HttpOnly cookie contains an opaque key to an archive-only grant.
        visit = self.server.issue(self.server.archive_visits, replace(grant, archive_only=True), 900)
        name = f"PalaArchive_{self._target_key(grant.device)}_{grant.archive_link}"
        cookie = f"{name}={visit}; Path={API}; Max-Age=900; HttpOnly; SameSite=Strict"
        self._json(200, {"ok": True}, cookie=cookie)

    def _archive_visit(self):
        target = self.headers.get("X-Pala-Archive-Target", "")
        link = self.headers.get("X-Pala-Archive-Transport", "")
        if (not self._header("X-Pala-Archive-Target", target) or not re.fullmatch(r"[a-f0-9]{64}", target)
                or not self._header("X-Pala-Archive-Transport", link) or link not in ("USB", "BLE")):
            self._error(403, SettingsMessage.ErrRefreshDeviceIdentity)
            return
        name = f"PalaArchive_{target}_{link}="
        values = [part.strip()[len(name):] for header in self.headers.get_all("Cookie", [])
                  for part in header.split(";") if part.strip().startswith(name)]
        token = values[0] if len(values) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{43}", values[0]) else None
        grant = self.server.lookup(self.server.archive_visits, token)
        if grant is None:
            self._error(403, SettingsMessage.ErrPasswordRequired if link == "BLE" else SettingsMessage.ErrRefreshPage)
            return
        if grant.archive_link != link or self._target_key(grant.device) != target or self.server.archive is None:
            self._error(403, SettingsMessage.ErrRefreshDeviceIdentity)
            return
        try:
            self.server.archive.verify(grant.device, link, grant.session, self._cancelled)
        except SettingsError as error:
            self._error(409, error.cause)
            return
        except (OSError, ValueError, RuntimeError):
            self._error(503, SettingsMessage.ErrSettingsUnavailable)
            return
        nonce = self.server.issue(self.server.nonces, grant, 900)
        self._json(200, {"ok": True, "capabilities": {"archive": True}, "targetKey": target,
                         "transport": link, "device": {"language": grant.language}, "csrf": nonce})

    def _archive_request(self, data, grant):
        target = data["_target"]
        options = {"session": grant.session if grant.archive_link == "BLE" else data.get("session"),
                   "transport": grant.archive_link, "cancelled": self._cancelled}
        try:
            if data["op"] == "archive.list":
                result = self.server.archive.listing(target, legacy=data.get("legacy"), month=data.get("month"),
                                                     cursor=data.get("cursor"), **options)
            else:
                file = self.server.archive.file(target, data.get("id"), data.get("kind"), **options)
                token = self.server.issue(self.server.files, file, FILE_IDLE_SECONDS)
                result = {"ok": True, "url": "/archive/file/" + token}
        except SettingsError as error:
            result = {"ok": False, "error": error.cause}
        except (OSError, ValueError, RuntimeError):
            result = {"ok": False, "error": SettingsMessage.ErrSettingsUnavailable}
        self._json(200, result)

    def _archive_file(self):
        path = re.fullmatch(r"/archive/file/([A-Za-z0-9_-]{43})(\?download=1)?", self.path)
        file = self.server.lookup(self.server.files, path[1]) if path else None
        if file is None or self.server.archive is None:
            self._error(404, SettingsMessage.ErrRefreshPage)
            return
        from note_archive import range_bounds

        ranges = self.headers.get_all("Range", [])
        try:
            start, length = range_bounds(ranges, file.size)
            valid_range = True
        except ValueError:
            start = length = 0
            valid_range = False
        # Even an empty or unsatisfiable range must recheck the device and file.
        chunks = self.server.archive.chunks(file, start, length, cancelled=self._cancelled)
        try:
            first = next(chunks, b"")
        except ConnectionAbortedError:
            return
        except SettingsError as error:
            self._error(409, error.cause)
            return
        except (OSError, ValueError, RuntimeError):
            self._error(503, SettingsMessage.ErrSettingsUnavailable)
            return
        try:
            if not valid_range:
                self._headers(416, "text/plain", 0)
                self.send_header("Content-Range", f"bytes */{file.size}")
                self.end_headers()
                return
            mime = "audio/wav" if file.kind == "wav" else "text/plain; charset=utf-8"
            self._headers(206 if ranges else 200, mime, length)
            self.send_header("Accept-Ranges", "bytes")
            if ranges:
                self.send_header("Content-Range", f"bytes {start}-{start + length - 1}/{file.size}")
            disposition = "attachment" if path[2] else "inline"
            self.send_header("Content-Disposition", f'{disposition}; filename="note-{file.id}.{file.kind}"')
            self.server.file_used(path[1], file)
            self.end_headers()
            self.wfile.write(first)
            for batch in chunks:
                self.server.file_used(path[1], file)
                self.wfile.write(batch)
        except (OSError, ValueError, RuntimeError):
            # A short HTTP body signals a disconnected Note or an incomplete transfer.
            self.close_connection = True
        finally:
            chunks.close()

    def _reject_post(self):
        # Closing a Windows TCP socket with unread request bytes can reset the reply.
        sizes = self.headers.get_all("Content-Length", [])
        if (len(sizes) == 1 and re.fullmatch(r"[1-9][0-9]{0,3}", sizes[0])
                and int(sizes[0]) <= MAX_BODY and not self.headers.get_all("Transfer-Encoding")):
            with contextlib.suppress(OSError):
                self.rfile.read(int(sizes[0]))
        self._error(403, SettingsMessage.ErrRefreshPage)

    def do_POST(self):
        csrf = self.headers.get_all("X-Pala-CSRF", [])
        if (not self._same_site() or not self._header("Origin", self.server.origin)
                or not self._header("X-Pala-Settings", "1") or len(csrf) != 1
                or re.fullmatch(r"[A-Za-z0-9_-]{43}", csrf[0]) is None):
            self._reject_post()
            return
        grant = self.server.lookup(self.server.nonces, csrf[0])
        if grant is None:
            self._reject_post()
            return
        if self.path != API:
            self._error(404, SettingsMessage.ErrUnknownOperation)
            return
        sizes = self.headers.get_all("Content-Length", [])
        types = self.headers.get_all("Content-Type", [])
        if (len(sizes) != 1 or re.fullmatch(r"[1-9][0-9]{0,3}", sizes[0]) is None
                or int(sizes[0]) > MAX_BODY or self.headers.get_all("Transfer-Encoding")
                or len(types) != 1 or types[0].split(";", 1)[0].strip().lower() != "application/json"):
            self._error(400, SettingsMessage.ErrInvalidRequest)
            return
        try:
            raw = self.rfile.read(int(sizes[0]))
            if len(raw) != int(sizes[0]):
                raise ValueError
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data.get("op"), str):
                raise ValueError
        except (ValueError, UnicodeError, OSError, RecursionError):
            self._error(400, SettingsMessage.ErrInvalidRequest)
            return
        data["_target"] = grant.device
        self._note_session(data)
        if data["op"] in ("archive.file", "archive.list", "archive.open"):
            if grant.archive_link is None or self.server.archive is None:
                self._error(403, SettingsMessage.ErrRefreshDeviceIdentity)
            elif data["op"] == "archive.open":
                if grant.archive_only:
                    self._error(403, SettingsMessage.ErrRefreshPage)
                    return
                self._open_archive(grant)
            else:
                self._archive_request(data, grant)
        elif grant.archive_only:
            self._error(403, SettingsMessage.ErrRefreshPage)
        else:
            self._dispatch(data)

    def _dispatch(self, data, *, include_csrf=False):
        try:
            result = self.server.route(data)
        except SettingsError as error:
            result = {"ok": False, "error": error.cause}
        except (OSError, ValueError, RuntimeError):
            result = {"ok": False, "error": SettingsMessage.ErrSettingsUnavailable}
        public = dict(result)
        device = public.pop("_selectedDevice", None)
        if include_csrf:
            archive_allowed = (bool(device) and self.server.archive is not None and public.get("ok") is True
                               and self.server.archive.supports(public.get("transport"))
                               and public.get("capabilities", {}).get("archive") is True)
            if not archive_allowed and "archive" in public.get("capabilities", {}):
                public["capabilities"] = dict(public["capabilities"])
                public["capabilities"].pop("archive")
            link = public.get("transport") if archive_allowed else None
            settings_link = public.get("transport") if self.server.presence and device and public.get("ok") else None
            if settings_link:
                public["capabilities"] = {**public.get("capabilities", {}), "connectionStatus": True}
            grant = PageGrant(device, link, public.get("device", {}).get("language", "en"),
                              data.get("session") if link == "BLE" else None, settings_link=settings_link)
            public["csrf"] = self.server.issue(self.server.nonces, grant, 900)
            if isinstance(device, str) and device:
                public["targetKey"] = self._target_key(device)
        self._json(200, public)


class SettingsError(RuntimeError):
    """A settings error safe to return to the local browser."""

    @property
    def cause(self):
        return self.args[0] if self.args and isinstance(self.args[0], SettingsMessage) else str(self)


@contextlib.contextmanager
def serve_settings(state, owner, route, *, archive=None, presence=None):
    """Run one browser endpoint for the life of its managed watcher."""
    if re.fullmatch(r"[0-9a-f]{32}", owner or "") is None:
        raise ValueError("The managed settings owner is invalid.")
    path = state / DISCOVERY
    with SettingsHTTPServer(route, settings_page(), archive=archive, presence=presence) as server:
        worker = threading.Thread(target=server.serve_forever, name="pala-settings", daemon=True)
        worker.start()
        try:
            atomic_write(path, {"Owner": owner, "Pid": os.getpid(), "Url": server.origin + "/settings"})
            yield
        finally:
            server.shutdown()
            worker.join()
            try:
                if read_object(path).get("Owner") == owner:
                    path.unlink(missing_ok=True)
            except (OSError, ValueError):
                pass
