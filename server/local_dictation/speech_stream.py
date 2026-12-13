"""Sentence boundaries and the resident Supertonic worker protocol."""
import base64
import json
from pathlib import Path
import re
import subprocess
import threading


SENTENCE_BREAK = re.compile(r'([.!?…。！？]+[“”’"»\)\]]*)\s+')
ABBREVIATION = re.compile(r'(?i)(?:\b(?:napr|resp|atď|pod|str|č|tzv|tzn|dr|ing|mr|mrs|ms|prof|etc)|\b[A-Z]|\d+)\.$')
MAX_SEGMENT_CHARS = 130
MAX_PACKET = 2 * 1024 * 1024
PAUSE = bytes(24000 * 2 * 3 // 10)


def split_for_playback(text):
    start = 0
    segments = []
    for boundary in SENTENCE_BREAK.finditer(text):
        end = boundary.end(1)
        if ABBREVIATION.search(text[start:end]):
            continue
        segments.append(text[start:end].strip())
        start = boundary.end()
    segments.append(text[start:].strip())

    result = []
    for segment in filter(None, segments):
        while len(segment) > MAX_SEGMENT_CHARS:
            end = segment.rfind(" ", 0, MAX_SEGMENT_CHARS + 1)
            end = end if end > 0 else MAX_SEGMENT_CHARS
            result.append(segment[:end])
            segment = segment[end:].lstrip()
        result.append(segment)
    return result


class WarmSupertonic:
    """One private, sequential subprocess. Its model stays resident until shutdown or removal."""

    def __init__(self, runtime, model, timeout):
        self.runtime = runtime
        self.model = model
        self.timeout = timeout
        self.process = None

    @property
    def ready(self):
        return self.process is not None and self.process.poll() is None

    def render(self, text, language, voice, speed):
        if not self.ready:
            self.close()
            adapter = Path(__file__).with_name("supertonic_speech.py")
            self.process = subprocess.Popen(
                [str(self.runtime), "-I", "-B", "-u", str(adapter), str(self.model), "--worker"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        process = self.process
        expired = threading.Event()

        def deadline():
            expired.set()
            if process.poll() is None:
                try:
                    process.kill()
                except OSError:
                    pass

        timer = threading.Timer(self.timeout, deadline)
        timer.daemon = True
        timer.start()
        try:
            request = dict(text=text, language=language, voice=voice, speed=speed)
            process.stdin.write(json.dumps(request).encode("utf-8") + b"\n")
            process.stdin.flush()
            line = process.stdout.readline(MAX_PACKET + 1)
            if expired.is_set():
                raise TimeoutError("Local speech synthesis timed out.")
            if len(line) > MAX_PACKET or not line.endswith(b"\n"):
                raise OSError("The local speech worker exited or returned an invalid frame.")
            packet = json.loads(line)
            if "error" in packet:
                raise OSError("The local speech worker could not synthesize this segment.")
            pcm = base64.b64decode(packet["pcm"], validate=True)
            if not pcm or len(pcm) % 2:
                raise ValueError("The local speech worker returned invalid PCM.")
            return pcm
        except (OSError, ValueError, KeyError) as failure:
            self.close()
            if expired.is_set():
                raise TimeoutError("Local speech synthesis timed out.") from failure
            raise
        finally:
            timer.cancel()
            timer.join()

    def close(self):
        process, self.process = self.process, None
        if process is None:
            return
        try:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
        finally:
            process.stdin.close()
            process.stdout.close()
