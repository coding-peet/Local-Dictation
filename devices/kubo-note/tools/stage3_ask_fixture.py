"""Serve deterministic Ask Kubo speech to the paired development Note."""

import argparse
from http import HTTPStatus
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import socket
import time
import wave

from bridge import Bridge, Handler, local_dictation_settings, paired_device, synthesize_note_speech
import bridge_discovery
from note_settings import EnrollmentStore
from stage2_bench import DEV

QUESTION = "Kadiaľ tečie Dunaj?"
ANSWER = (
    "Dunaj pramení v pohorí Schwarzwald v Nemecku. "
    "Potom preteká Rakúskom a pri Bratislave vteká na Slovensko. "
    "Pokračuje cez Maďarsko a popri ďalších štátoch juhovýchodnej Európy. "
    "V dolnom toku tvorí časť hranice medzi Rumunskom a Bulharskom. "
    "Nakoniec sa rozvetvuje do delty a vlieva sa do Čierneho mora."
)
TRANSCRIBE = "/v1/audio/transcriptions"
ASK = "/pala/ask-kubo"
SPEECH = "/v1/audio/speech"


class FixtureBridge(Bridge):
    def __init__(self, state, config, pcm):
        super().__init__(state, config)
        self.pcm = pcm

    def local_transcription_status(self):
        return HTTPStatus.OK

    def _recognize_upload(self, audio, *, timeout=None):
        with wave.open(BytesIO(audio)) as wav:
            length = wav.getnframes()
            if wav.getframerate() != 16000 or length < 8000 or len(wav.readframes(length)) != length * 2:
                raise ValueError("Expected a complete question WAV from the Note.")
        print(f"Received {length} question frames. Supplying fixture transcript.", flush=True)
        return {"text": QUESTION}

    def dispatch(self, route, body, content_type, *, device=None):
        if device != DEV:
            raise PermissionError("Development Note only.")
        if route == TRANSCRIBE and b'name="pala_note"' not in body:
            return self.transcribe(body, content_type, device=device)
        if route == ASK and json.loads(body).get("question") == QUESTION:
            print("Received Ask Kubo request. Supplying fixture answer.", flush=True)
            return {"answer": ANSWER}
        if route == SPEECH:
            request = json.loads(body)
            if request.get("input") == ANSWER and request.get("response_format") == "pcm":
                print("Streaming fixture speech to the Note.", flush=True)
                return self.pcm
        raise ValueError("Unexpected fixture request.")


class FixtureHandler(Handler):
    def _allow(self, routes):
        if paired_device(self.server.bridge, self.headers.get("Authorization", "")) != DEV:
            self.send_error(401)
            return False
        if self.path not in routes:
            self.send_error(404)
            return False
        return True

    def do_GET(self):
        if self._allow(("/pala/ready",)):
            super().do_GET()

    def do_POST(self):
        if self._allow((TRANSCRIBE, ASK, SPEECH)):
            super().do_POST()

    def log_message(self, *_):
        pass

    def log_error(self, format, *args):
        if format == "Spracovanie zlyhalo (%s)":
            print(f"Fixture request failed ({args[0]}).", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairing", type=Path, help="paired development profile with pinned TLS certificates")
    parser.add_argument("output", type=Path, help="trial evidence directory")
    parser.add_argument("--pcm", type=Path, help="prepared fixture speech in 24 kHz mono PCM16")
    parser.add_argument("--prepare", action="store_true", help="generate answer.pcm with local Piper and exit")
    args = parser.parse_args()

    args.output.mkdir(exist_ok=True)
    if args.prepare:
        pcm = synthesize_note_speech(local_dictation_settings(), "piper-lili",
                                     {"input": ANSWER, "response_format": "pcm", "speed": 1.08})
        with (args.output / "answer.pcm").open("xb") as output:
            output.write(pcm)
        return

    pcm = (args.pcm or args.output / "answer.pcm").read_bytes()
    if len(pcm) < 10 * 48000 or len(pcm) % 2:
        raise ValueError("Expected at least ten seconds of fixture PCM.")
    profile = json.loads((args.pairing / "qualification-profile.json").read_text(encoding="utf8"))
    peer = EnrollmentStore(args.pairing, profile).devices()[DEV]
    config = {field: profile[field] for field in ("host", "discovery_id")}
    config.update(token=secrets.token_hex(32), device_tokens={DEV: peer["token"]}, processing_mode="kubo")

    class FixtureState(type(Path())):
        def __truediv__(self, name):
            if name in ("cert.pem", "key.pem", "discovery-cert.pem", "discovery-key.pem"):
                return args.pairing / name
            return Path(str(self)) / name

    class ExclusiveServer(bridge_discovery.BridgeServer):
        allow_reuse_address = False
        allow_reuse_port = False

        def server_bind(self):
            if os.name == "nt":
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

    bridge_discovery.BridgeServer = ExclusiveServer
    state = FixtureState(args.output / "bridge-state")
    stop = args.output / "stop-bridge"
    state.mkdir()
    listener = bridge_discovery.Listener(config["host"], state, config, FixtureHandler,
                                         FixtureBridge(state, config, pcm))
    try:
        if listener.mdns is None:
            raise RuntimeError("Development Bridge did not advertise.")
        print("ISOLATED ASK BRIDGE READY", flush=True)
        deadline = time.monotonic() + 190
        while time.monotonic() < deadline and not stop.exists():
            time.sleep(.25)
    finally:
        listener.close()
        print("ISOLATED ASK BRIDGE STOPPED", flush=True)


if __name__ == "__main__":
    main()
