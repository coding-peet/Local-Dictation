"""Curated speech model catalog backed by the existing local CPU runtime."""
import hashlib
import io
import wave
from pathlib import Path
import tempfile
import threading
import time
from urllib.request import urlopen

from .speech import PiperCpuSpeech, SYNTHESIS_TIMEOUT
from .speech_stream import PAUSE, WarmSupertonic, split_for_playback


MODEL_REVISION = "3cadd1ee6394adea1bd021217a0e650ede09a323"
MODEL_URL = f"https://huggingface.co/Supertone/supertonic-3/resolve/{MODEL_REVISION}/"
HELPER_URL = ("https://raw.githubusercontent.com/supertone-oss-archive/supertonic/"
              "1e9799e964ea4c0dad7cde993b65c3c813a7b373/py/helper.py")
FILES = {
    "onnx/duration_predictor.onnx": (3700147, "c3eb91414d5ff8a7a239b7fe9e34e7e2bf8a8140d8375ffb14718b1c639325db"),
    "onnx/text_encoder.onnx": (36416150, "c7befd5ea8c3119769e8a6c1486c4edc6a3bc8365c67621c881bbb774b9902ff"),
    "onnx/tts.json": (8253, "28575b0793c92607a0f0a292550df9bd17709a79"),
    "onnx/unicode_indexer.json": (277676, "3aaf4d33024aff0be455633c24b3636b3a810150"),
    "onnx/vector_estimator.onnx": (256534781, "883ac868ea0275ef0e991524dc64f16b3c0376efd7c320af6b53f5b780d7c61c"),
    "onnx/vocoder.onnx": (101424195, "085de76dd8e8d5836d6ca66826601f615939218f90e519f70ee8a36ed2a4c4ba"),
    "voice_styles/F1.json": (292046, "421365f307ed1535d8da16845031d0e9fa3e60c5"),
    "voice_styles/F2.json": (292423, "b09a3a433df8a4856d1d7d64736a56ddf37a4ea3"),
    "voice_styles/F3.json": (290794, "a366f94c77c4b440404071f1a52bed3ccf83a5ff"),
    "voice_styles/F4.json": (291808, "39c78a52795320c6101b7eaf984c0e2352fbdc18"),
    "voice_styles/F5.json": (291479, "06983f8816ad00a8eeb7efd37a33d457587e16f8"),
    "voice_styles/M1.json": (291748, "bddfff85a7c4c140c11620bd7005d86681dccdac"),
    "voice_styles/M2.json": (292055, "602ff6c4d6d48cdb71c37461f7c175d71fe8b34b"),
    "voice_styles/M3.json": (290198, "000b60436b77619b933fdc33628ad737595e6794"),
    "voice_styles/M4.json": (291522, "aae253ae81185fa06a6469c3f1cdff04ed121ddf"),
    "voice_styles/M5.json": (291469, "0536b252698830f8536c077edcb94e1ce4768ab6"),
    "helper.py": (None, "b14b1da8a018aa4db6ca8cbb927c32590bfc889b49116ea344c56e8351d94279"),
}
LANGUAGES = "ar bg cs da de el en es et fi fr hi hr hu id it ja ko lt lv nl pl pt ro ru sk sl sv tr uk vi".split()
VOICES = [f"{group}{number}" for group in ("F", "M") for number in range(1, 6)]


class SpeechModelBusy(ValueError):
    pass


class SpeechModels:
    def __init__(self, profile, root):
        self.piper = PiperCpuSpeech(profile)
        self.root = root
        self.supertonic = root / "supertonic-3"
        self.activity = threading.Lock()
        self.installation = threading.Lock()
        self.worker = WarmSupertonic(self.piper.runtime, self.supertonic, SYNTHESIS_TIMEOUT)

    def installed(self):
        try:
            return all((self.supertonic / name).is_file()
                       and (size is None or (self.supertonic / name).stat().st_size == size)
                       for name, (size, _) in FILES.items())
        except OSError:
            return False

    def models(self):
        installed = self.installed()
        return [
            {"id": "piper-lili", "name": "Piper Lili", "languages": ["sk"],
             "voices": [{"id": "lili", "name": "Lili"}], "installed": True,
             "can_install": False, "can_remove": False, "download_bytes": 0},
            {"id": "supertonic-3", "name": "Supertonic 3", "languages": LANGUAGES,
             "voices": [{"id": name, "name": name} for name in VOICES], "installed": installed,
             "can_install": not installed and not self.supertonic.exists(),
             "can_remove": self.supertonic.exists(),
             "download_bytes": sum(size or 0 for size, _ in FILES.values())},
        ]

    def install(self, model_id):
        if model_id != "supertonic-3":
            raise ValueError("Choose an available speech model to download.")
        if not self.installation.acquire(blocking=False):
            raise SpeechModelBusy("A speech model change is already running.")
        try:
            if self.installed():
                return
            if self.supertonic.exists():
                raise ValueError("Remove the incomplete Supertonic 3 files before retrying.")
            self.root.mkdir(parents=True, exist_ok=True)
            deadline = time.monotonic() + 540
            with tempfile.TemporaryDirectory(prefix="download-", dir=self.root) as name:
                staging = Path(name) / self.supertonic.name
                for relative, (size, checksum) in FILES.items():
                    url = HELPER_URL if relative == "helper.py" else MODEL_URL + relative + "?download=true"
                    download(url, staging / relative, size, checksum, deadline)
                staging.rename(self.supertonic)
        finally:
            self.installation.release()

    def remove(self, model_id):
        if model_id != "supertonic-3":
            raise ValueError("Piper Lili is shared with the local speech service.")
        if not self.installation.acquire(blocking=False):
            raise SpeechModelBusy("A speech model change is already running.")
        try:
            if not self.activity.acquire(blocking=False):
                raise SpeechModelBusy("Stop speech playback or let synthesis finish before removing its model.")
            try:
                self.worker.close()
                if self.supertonic.exists():
                    with tempfile.TemporaryDirectory(prefix="remove-", dir=self.root) as name:
                        retired = Path(name) / self.supertonic.name
                        self.supertonic.rename(retired)
                    # TemporaryDirectory removes only the detached managed directory.
            finally:
                self.activity.release()
        finally:
            self.installation.release()

    def synthesize(self, text, model_id, language, voice, speed):
        with self.activity:
            if model_id == "piper-lili":
                if language not in ("sk", "sk-SK") or voice != "lili":
                    raise ValueError("Piper Lili supports the Slovak voice Lili.")
                return self.piper(text, speed)
            self.validate_supertonic(model_id, language, voice)
            audio = self.worker.render(text, language, voice, speed)
        output = io.BytesIO()
        with wave.open(output, "wb") as file:
            file.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            file.writeframes(audio)
        return output.getvalue()

    def validate_supertonic(self, model_id, language, voice):
        if model_id != "supertonic-3" or language not in LANGUAGES or voice not in VOICES:
            raise ValueError("Choose a supported Supertonic 3 language and voice.")
        if not self.installed():
            raise ValueError("Download Supertonic 3 in Models before using its voices.")
        helper = self.supertonic / "helper.py"
        if helper.stat().st_size > 65536 or hashlib.sha256(helper.read_bytes()).hexdigest() != FILES["helper.py"][1]:
            raise ValueError("Reinstall Supertonic 3. Its local helper failed integrity verification.")

    def stream(self, text, model_id, language, voice, speed):
        with self.activity:
            self.validate_supertonic(model_id, language, voice)
            for number, segment in enumerate(split_for_playback(text)):
                pcm = self.worker.render(segment, language, voice, speed)
                yield pcm if number == 0 else PAUSE + pcm


def download(url, destination, size, checksum, deadline):
    destination.parent.mkdir(parents=True, exist_ok=True)
    maximum = size if size is not None else 65536
    git_blob = len(checksum) == 40
    digest = hashlib.sha1(f"blob {size}\0".encode("ascii")) if git_blob else hashlib.sha256()
    actual = 0
    with urlopen(url, timeout=20) as remote, destination.open("xb") as file:
        while block := remote.read(1024 * 1024):
            actual += len(block)
            if actual > maximum or time.monotonic() > deadline:
                raise ValueError(f"Download exceeded its limit for {destination.name}.")
            digest.update(block)
            file.write(block)
    if (size is not None and actual != size) or digest.hexdigest() != checksum:
        raise ValueError(f"Download verification failed for {destination.name}.")
