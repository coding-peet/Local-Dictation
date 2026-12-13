"""TypeWhisper compatibility listener. Only Local Dictation owns ASR weights."""
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

import psutil
from server import Handler, LocalServer, FAST_MODEL_ID, PRECISE_MODEL_ID, MAX_UPLOAD

HOST = "127.0.0.1"
ROOT = Path(__file__).resolve().parents[1]
KEY = Path(os.getenv("LOCAL_DICTATION_HOME", r"C:\AI\LocalDictation")) / "api-keys/typewhisper.key"
MODELS = {"kinit-turbo": FAST_MODEL_ID, "whisper-large": PRECISE_MODEL_ID}


def encode(fields, audio):
    model = fields.get("model")
    model = MODELS.get(model, model)
    language = (fields.get("language") or "").strip().lower()
    language = {"slovak": "sk", "english": "en", "": "auto"}.get(language, language)
    fmt = fields.get("response_format", "json")
    if model not in MODELS.values() or language not in ("sk", "en", "auto"):
        raise ValueError("Select a supported model and language.")
    if model == FAST_MODEL_ID:
        if language == "en":
            raise ValueError("The fast Slovak profile does not support English.")
        language = "sk"
    if fmt not in ("json", "text", "verbose_json"):
        raise ValueError("Unsupported response format.")
    boundary = secrets.token_hex(16)
    form = {"model": model, "language": language, "response_format": fmt,
            "prompt": fields.get("prompt", "")}
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
             for k, v in form.items()]
    parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio"\r\n\r\n'.encode(),
                  audio, f'\r\n--{boundary}--\r\n'.encode()])
    body = b"".join(parts)
    if len(body) > MAX_UPLOAD:
        raise ValueError("Upload exceeds 26 MiB.")
    return body, "multipart/form-data; boundary=" + boundary


def trusted_peer(sock):
    # Check the connected socket, not a PID claimed by an HTTP response.
    peer, local = sock.getpeername(), sock.getsockname()
    try:
        connections = psutil.net_connections("tcp")
    except psutil.Error as exc:
        raise OSError("Cannot verify Local Dictation socket.") from exc
    for entry in connections:
        if entry.laddr == peer and entry.raddr == local and entry.pid:
            try:
                process = psutil.Process(entry.pid)
                args = process.cmdline()
                same_user = process.username() == psutil.Process().username()
                executable = process.name().lower()
            except psutil.Error as exc:
                raise OSError("Cannot verify Local Dictation process.") from exc
            expected = ROOT / "server/api_main.py"
            if (same_user and executable == "python.exe" and
                    len(args) > 2 and args[1] == "-B" and Path(args[2]).resolve() == expected):
                return entry.pid
    raise OSError("Unrecognized Local Dictation process.")


class Backend:
    port = 48125

    def __init__(self, key=KEY):
        self.key = key

    def token(self):
        token = self.key.read_text(encoding="ascii").strip()
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        registry = json.loads(self.key.with_name("registry.json").read_text(encoding="utf-8"))
        if not isinstance(registry, dict) or registry.get(digest) != ["transcription"]:
            raise PermissionError("TypeWhisper requires a dedicated transcription grant.")
        return token

    def request(self, body=None, content_type=None):
        with closing(HTTPConnection(HOST, self.port, timeout=3)) as conn:
            conn.connect()
            # A reconnect would send the grant and audio to an unverified peer.
            conn.auto_open = False
            owner = trusted_peer(conn.sock)
            if body is None:
                conn.request("GET", "/health")
            else:
                conn.sock.settimeout(600)
                token = self.token()
                if not 32 <= len(token) <= 128 or not token.replace("_","a").replace("-","a").isalnum():
                    raise OSError("Invalid application key.")
                conn.request("POST", "/v1/audio/transcriptions", body,
                             {"Authorization": "Bearer " + token, "Content-Type": content_type})
            response = conn.getresponse()
            data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise OSError("Oversized API response.")
            if body is None:
                state = json.loads(data)
                if (not isinstance(state, dict) or response.status != 200 or state.get("service") != "local-dictation"
                        or state.get("process_id") != owner or not isinstance(state.get("capabilities"), dict)
                        or not state["capabilities"].get("application_keys")):
                    raise OSError("Wrong backend.")
                return state
            return response.status, data


class CompatibilityHandler(Handler):
    def log_message(self, *args):
        pass  # No request targets, audio, prompts or tokens in logs.

    def error(self, status, message):
        super().error(status, message)
        if self.command != "POST":
            return
        # Closing with unread upload bytes can reset the connection on Windows
        # before the client receives a rejection. Bound both wait and traffic.
        self.close_connection = True
        try:
            self.connection.shutdown(socket.SHUT_WR)
            deadline = time.monotonic() + 0.25
            remaining = MAX_UPLOAD
            while remaining and (wait := deadline - time.monotonic()) > 0:
                self.connection.settimeout(wait)
                chunk = self.connection.recv(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            pass  # The response was already sent.

    def allowed(self):
        if self.headers.get_all("Origin") or len(self.headers.get_all("Host", [])) != 1:
            self.error(403, "Native loopback clients only.")
            return False
        return super().allowed()

    def do_GET(self):
        if not self.allowed():
            return
        path = urlsplit(self.path).path.rstrip("/")
        if path == "/v1/models":
            self.reply(200, {"object": "list", "data": [
                {"id": m, "object": "model", "created": 0, "owned_by": m.split("/")[0]}
                for m in MODELS.values()]})
        elif path == "/health":
            try:
                state = self.server.engine.request()
                self.server.engine.token()
            except (OSError, HTTPException, ValueError, KeyError):
                state = {}
            runtime = state.get("runtime") or {}
            metadata = {k: runtime[k] for k in ("runtime_ready", "runtime_warmup_seconds",
                        "cuda_initialized", "model", "device", "dtype", "profiles",
                        "cuda_allocated_mib", "cuda_reserved_mib") if k in runtime}
            self.reply(200, {**metadata, "service": "palanote-asr", "pid": os.getpid(),
                "ready": bool(state.get("ready")),
                "busy": self.server.gate.locked() or state.get("busy", False),
                "backend_pid": state.get("process_id"), "model_loaded": False,
                "cpu_cached_models": [], "cpu_cached_weight_mib": 0,
                "memory_policy": "shared_local_dictation", "completed": self.server.completed,
                "last_inference_seconds": self.server.last_seconds})
        else:
            self.error(404, "Endpoint not found.")

    def do_POST(self):
        if not self.allowed():
            return
        if urlsplit(self.path).path.rstrip("/") != "/v1/audio/transcriptions":
            return self.error(404, "Only transcription is supported.")
        if not self.server.gate.acquire(False):
            return self.error(409, "A transcription is already running.")
        try:
            if len(self.headers.get_all("Content-Length", [])) != 1:
                raise ValueError("Send one Content-Length.")
            fields, audio = self.read_upload()
            body, content_type = encode(fields, audio)
            started = time.monotonic()
            status, data = self.server.engine.request(body, content_type)
            if status != 200:
                return self.error(status if status in (400, 401, 403, 409, 413, 500) else 503,
                                  "Local Dictation rejected the transcription.")
            plain = fields.get("response_format") == "text"
            result = data.decode() if plain else json.loads(data)
            self.server.completed += 1
            self.server.last_seconds = round(time.monotonic() - started, 3)
            self.reply(200, result, ("text/plain" if plain else "application/json") + "; charset=utf-8")
        except PermissionError:
            self.error(403, "TypeWhisper transcription grant unavailable.")
        except ValueError:
            self.error(400, "Invalid audio form, model, language or response format.")
        except (OSError, HTTPException):
            self.error(503, "Local Dictation unavailable. Retry when ready.")
        finally:
            self.server.gate.release()


def listener(port, backend):
    server = LocalServer((HOST, port), backend)
    server.RequestHandlerClass = CompatibilityHandler
    return server


def start_backend():
    subprocess.run(["powershell.exe", "-NoProfile", "-File", str(ROOT / "scripts/Start-CandidateServer.ps1")],
                   cwd=ROOT, timeout=30, check=True, creationflags=subprocess.CREATE_NO_WINDOW)


def supervise(backend, stop, launch=start_backend, interval=5):
    # Only a refused connection can trigger launch. Never restart a busy or slow owner.
    delay = interval
    while not stop.is_set():
        try:
            backend.request()
            delay = interval
        except ConnectionRefusedError:
            try:
                launch()
            except (OSError, subprocess.SubprocessError):
                pass
            delay = min(delay * 2, 60)
        except (OSError, HTTPException, KeyError, ValueError):
            pass
        stop.wait(delay)


def serve(port, backend, manage=False):
    with listener(port, backend) as server:
        stop = threading.Event()
        if manage:
            threading.Thread(target=supervise, args=(backend, stop), daemon=True).start()
        try:
            server.serve_forever()
        finally:
            stop.set()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--manage-backend", action="store_true")
    args = parser.parse_args()
    if args.port == 48125 or not KEY.is_file():
        parser.error("Use a separate port and provision a private transcription key first.")
    backend = Backend()
    backend.token()
    serve(args.port, backend, args.manage_backend)
