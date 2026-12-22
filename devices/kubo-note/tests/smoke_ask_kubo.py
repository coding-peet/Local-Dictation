r"""Exercise the source Bridge with one synthetic Slovak question on Windows.

From the repository root in PowerShell, with Local Dictation running and idle

    . .\scripts\BuildStorage.ps1
    $run = Get-BuildRunPath -Project Kubo-Note
    py -B devices\kubo-note\tests\smoke_ask_kubo.py --run-dir $run

The default run simulates web search. Add --live-web to let Codex search
for the fixed public question "Aká rieka preteká cez Bratislavu?" once
Local Dictation transcribes the synthetic speech correctly.
Use a fresh run directory each time. No Note or microphone is required.
"""
import argparse
from array import array
from contextlib import nullcontext
import io
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch
import wave


QUESTION = "Aká rieka preteká cez Bratislavu?"
DEVICE = "synthetic-ask"


def question_upload(pcm):
    # The speech API returns 24 kHz mono PCM16. Emulate the Note's 16 kHz WAV
    # with a short silence on either side of the synthetic speech.
    samples = array("h", pcm)
    indices = (3 * n // 2 for n in range((len(samples) - 1) * 2 // 3))
    frames = array("h", ((samples[i] + samples[i + 1]) // 2 for i in indices))
    stream = io.BytesIO()
    with wave.open(stream, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(bytes(9600) + frames.tobytes() + bytes(9600))
    return (b'--synthetic\r\nContent-Disposition: form-data; name="file"; filename="note.wav"\r\n'
            b'Content-Type: audio/wav\r\n\r\n' + stream.getvalue() + b'\r\n--synthetic--\r\n')


def probe(directory, live_web):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
    import bridge

    if "Speech" not in bridge.local_dictation_settings():
        raise RuntimeError("Select a Read aloud voice in Local Dictation first.")
    fixture = bridge.Bridge(directory, {"processing_mode": "kubo"})
    if not fixture.local_transcription_ready():
        raise RuntimeError("Local Dictation is busy or unavailable.")

    def request(route, data, content_type="application/json"):
        start = time.monotonic()
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        response = fixture.dispatch(route, body, content_type, device=DEVICE)
        print(f"{route} completed in {time.monotonic() - start:.2f} s", flush=True)
        return response

    def speak(text):
        pcm = request("/v1/audio/speech", {"input": text, "response_format": "pcm"})
        if not isinstance(pcm, bytes) or len(pcm) % 2 or not any(pcm) or pcm.startswith(b"RIFF"):
            raise RuntimeError("Invalid PCM response.")
        return pcm

    result = request("/v1/audio/transcriptions", question_upload(speak(QUESTION)),
                     "multipart/form-data; boundary=synthetic")
    if result["text"].strip().rstrip("?.!").casefold() != QUESTION[:-1].casefold():
        raise RuntimeError("ASR differed from the fixed question. No web request was made.")

    # Only the constant goes to the public provider. Neither the raw ASR
    # result nor any recording, notes, tasks or real device token are reused.
    search = nullcontext() if live_web else patch.object(bridge, "codex", return_value="**Dunaj**.")
    with search:
        answer = request("/pala/ask-kubo", {"question": QUESTION, "language": "sk"})
    text = answer["answer"]
    if (answer["status"] != "public" or "dunaj" not in text.casefold() or
            any(marker in text.casefold() for marker in ("http", "www.", "**", "]("))):
        raise RuntimeError("Expected a plain spoken public answer identifying the Danube.")
    pcm = speak(text)
    print(f"PASS. Search {'live' if live_web else 'simulated'}. Answer audio {len(pcm) / 48000:.2f} s.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run-dir", type=Path, required=True, help="New directory from Get-BuildRunPath.")
    parser.add_argument("--live-web", action="store_true",
                        help="Send only the fixed public question to Codex after a matching transcription.")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("The Local Dictation speech and transcription API is required on Windows.")
    args.run_dir.mkdir(parents=True, exist_ok=False)
    tempfile.tempdir = str(args.run_dir.resolve())
    with tempfile.TemporaryDirectory() as state:
        probe(Path(state), args.live_web)


if __name__ == "__main__":
    main()
