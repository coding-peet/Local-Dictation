"""Bounded local speech synthesis and model management."""
import asyncio
import base64
import io
import logging
import time
import json
from importlib.util import find_spec
from pathlib import Path
import subprocess
import threading
import wave

from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from .workers import run_worker


MAX_TEXT = 500
MAX_REQUEST_BYTES = 8192
SYNTHESIS_TIMEOUT = 35
logger = logging.getLogger(__name__)


class PiperCpuSpeech:
    def __init__(self, profile):
        configured = json.loads(Path(profile).read_text(encoding="utf-8-sig"))
        self.runtime = Path(configured["python"])
        self.model = Path(configured["model"])
        self.adapter = (Path(__file__).resolve().parents[2] / "devices" / "kubo-note"
                        / "mac-bridge" / "speech_piper.py")
        if (not self.runtime.is_absolute() or not self.runtime.is_file()
                or not self.model.is_absolute() or self.model.name != "sk_SK-lili-medium.onnx"
                or not self.model.is_file() or not self.model.with_suffix(".onnx.json").is_file()):
            raise ValueError("The local Piper runtime and Slovak Lili model are required.")

    def __call__(self, text, speed=1.0):
        args = [str(self.model), "--stdout"]
        if speed != 1.0:
            args.append(str(speed))
        return render_wav(self.runtime, self.adapter, args, text, SYNTHESIS_TIMEOUT)


def render_wav(runtime, adapter, args, text, timeout):
    audio = subprocess.run([str(runtime), "-I", "-B", str(adapter), *args],
                           input=text.encode("utf-8"), capture_output=True, check=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    with wave.open(io.BytesIO(audio), "rb") as wav:
        if (wav.getparams()[:3] != (1, 2, 24000) or not wav.getnframes()
                or len(wav.readframes(wav.getnframes())) != 2 * wav.getnframes()):
            raise ValueError("The voice produced an invalid WAV.")
    return audio


async def speech_json(request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_REQUEST_BYTES:
            raise OverflowError
        data.extend(chunk)
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError
    return value


def speech_auto_available():
    return find_spec("py3langid") is not None


def detect_speech_language(text, candidates):
    # Scores are log likelihoods. A close call or non-language input uses the
    # first preferred language that the active model supports.
    if len(candidates) == 1 or sum(char.isalpha() for char in text) < 3:
        return candidates[0]
    from py3langid import rank

    ranked = rank(text)
    if ranked[0][0] == "zxx":
        return candidates[0]
    matches = [(code, score) for code, score in ranked if code in candidates]
    if not matches:
        return candidates[0]
    if len(matches) > 1 and matches[0][1] - matches[1][1] < 2:
        return candidates[0]
    return matches[0][0]


def make_speech_language_endpoint(speech_models, error):
    async def language(request):
        try:
            options = await speech_json(request)
            if options.keys() - {"input", "model", "preferred_languages"}:
                raise ValueError
            text = options.get("input")
            model = options.get("model")
            preferred = options.get("preferred_languages", [])
            if (not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT or not isinstance(model, str)
                    or not isinstance(preferred, list) or len(preferred) > 100
                    or any(not isinstance(code, str) or len(code) not in (2, 3) or
                           not code.isascii() or not code.isalpha() or not code.islower() for code in preferred)
                    or len(set(preferred)) != len(preferred)):
                raise ValueError
            text.encode("utf-8")
        except OverflowError:
            return error("The speech request is too large.", 413)
        except (ValueError, UnicodeError):
            return error("Send valid text, a speech model and distinct preferred language codes.")

        model_info = next((item for item in speech_models.models() if item["id"] == model and item["installed"]), None)
        if model_info is None:
            return error("Choose an installed speech model.")
        supported = model_info["languages"]
        candidates = [code for code in preferred if code in supported] if preferred else supported
        if not candidates:
            return error("Keep at least one Auto language supported by the speech model.")
        try:
            chosen = await asyncio.to_thread(detect_speech_language, text.strip(), candidates)
        except ImportError:
            return error("Install the local speech language detector or choose a fixed language.", 503)
        return JSONResponse({"language": chosen}, headers={"Cache-Control": "no-store"})

    return language


def make_speech_endpoint(synthesize, error, speech_models, admission, streaming=False):

    async def speech(request):
        try:
            options = await speech_json(request)
            if options.keys() - {"input", "model", "language", "voice", "compute", "speed"}:
                raise ValueError
            text = options.get("input")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
                return error(f"Enter speech text of 1 to {MAX_TEXT} characters.")
            text.encode("utf-8")
            model = options.get("model", "piper-lili")
            language = options.get("language", "sk")
            voice = options.get("voice", "lili")
            speed = options.get("speed", 1.0)
            if (not all(isinstance(value, str) for value in (model, language, voice))
                    or type(speed) not in (int, float) or not 0.7 <= speed <= 1.5):
                raise ValueError
        except OverflowError:
            return error("The speech request is too large.", 413)
        except (ValueError, UnicodeError):
            return error("Send a valid JSON speech request.")
        if options.get("compute", "cpu") != "cpu":
            return error("The installed speech models support CPU synthesis.")
        if speech_models is None and (model != "piper-lili" or language not in ("sk", "sk-SK")
                                      or voice != "lili" or speed != 1.0):
            return error("This service supports Slovak Lili at standard speed.")
        if admission.locked():
            return error("Speech synthesis is already running.", 409)
        if streaming:
            if model != "supertonic-3":
                return error("Progressive playback requires Supertonic 3.")
            await admission.acquire()
            segments = speech_models.stream(text.strip(), model, language, voice, speed)
            return SpeechStreamResponse(segments, admission, language=language, model=model, voice=voice)
        async with admission:
            try:
                if speech_models is None:
                    render, args = synthesize, (text.strip(),)
                else:
                    render, args = speech_models.synthesize, (text.strip(), model, language, voice, speed)
                wav = await run_worker(render, *args, cancelled=threading.Event())
            except (TimeoutError, subprocess.TimeoutExpired):
                return error("Local speech synthesis timed out.", 504)
            except ValueError as invalid:
                return error(str(invalid))
            except (OSError, wave.Error, subprocess.SubprocessError):
                return error("Local speech synthesis failed.", 503)
        logger.info("Speech synthesis ready: language=%s model=%s voice=%s", language, model, voice)
        return Response(wav, media_type="audio/wav", headers={"X-Speech-Backend": "cpu", "Cache-Control": "no-store"})

    return speech


class SpeechStreamResponse(StreamingResponse):
    def __init__(self, segments, admission, *, language, model, voice):
        self.segments = segments
        self.admission = admission
        self.language = language
        self.model = model
        self.voice = voice
        super().__init__(self.frames(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})

    @staticmethod
    def frame(kind, **value):
        return json.dumps({"type": kind, **value}, separators=(",", ":")).encode("utf-8") + b"\n"

    async def frames(self):
        start = time.monotonic()
        try:
            count = 0
            while True:
                pcm = await run_worker(next, self.segments, None, cancelled=threading.Event())
                if pcm is None:
                    break
                count += 1
                if count == 1:
                    logger.info("Speech synthesis ready: language=%s model=%s voice=%s; first segment in %.3f s",
                                self.language, self.model, self.voice, time.monotonic() - start)
                yield self.frame("audio", pcm=base64.b64encode(pcm).decode("ascii"))
            logger.info("Supertonic stream complete: %d segments in %.3f s", count, time.monotonic() - start)
            yield self.frame("done")
        except (ValueError, OSError, subprocess.SubprocessError) as failure:
            message = str(failure) if isinstance(failure, ValueError) else "Local speech synthesis failed."
            yield self.frame("error", message=message)

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            try:
                await self.body_iterator.aclose()
            finally:
                try:
                    # A cancelled stream still closes the iterator and gives up its model lease.
                    self.segments.close()
                finally:
                    self.admission.release()


def model_routes(models, error):
    async def catalog(request):
        return JSONResponse({"data": await asyncio.to_thread(models.models)})

    def change(action):
        async def endpoint(request):
            from .speech_models import SpeechModelBusy
            try:
                data = await speech_json(request)
                if data.keys() != {"model_id"} or not isinstance(data["model_id"], str):
                    raise ValueError("Choose a speech model.")
            except OverflowError:
                return error("The speech request is too large.", 413)
            except (ValueError, UnicodeError):
                return error("Choose a speech model.")
            try:
                await run_worker(action, data["model_id"], cancelled=threading.Event())
            except SpeechModelBusy as busy:
                return error(str(busy), 409)
            except ValueError as invalid:
                return error(str(invalid))
            except OSError:
                return error("The speech model change failed. Check the connection and free disk space.", 503)
            return await catalog(request)
        return endpoint

    path = "/v1/models/speech"
    return [Route(path, catalog),
            Route(path + "/install", change(models.install), methods=["POST"]),
            Route(path + "/remove", change(models.remove), methods=["POST"])]
