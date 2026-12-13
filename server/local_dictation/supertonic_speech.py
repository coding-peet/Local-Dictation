"""Run the verified Supertonic 3 release in the local speech environment."""
import base64
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import gcd
from pathlib import Path
import sys
import wave

import numpy as np
import onnxruntime
from scipy.signal import resample_poly


SAMPLE_RATE = 24000


class Supertonic:
    def __init__(self, model):
        helper_spec = spec_from_file_location("supertonic_onnx_helper", model / "helper.py")
        self.helper = module_from_spec(helper_spec)
        helper_spec.loader.exec_module(self.helper)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        directory = str(model / "onnx")
        self.engine = self.helper.TextToSpeech(
            self.helper.load_cfgs(directory), self.helper.load_text_processor(directory),
            *self.helper.load_onnx_all(directory, options, ["CPUExecutionProvider"]),
        )
        self.model = model
        self.voices = {}

    def render(self, text, language, voice, speed):
        if voice not in self.voices:
            self.voices[voice] = self.helper.load_voice_style([str(self.model / "voice_styles" / f"{voice}.json")])
        rate = self.engine.sample_rate
        pause = np.zeros(round(rate * 0.3), dtype=np.float32)
        parts = []
        for chunk in self.helper.chunk_text(text):
            values, seconds = self.engine(chunk, language, self.voices[voice], total_step=8, speed=speed)
            audio = values[0, :int(seconds.item() * rate)]
            if audio.size:
                if parts:
                    parts.append(pause)
                parts.append(audio)
        if not parts:
            raise ValueError("Supertonic produced no speech audio.")
        audio = np.concatenate(parts)
        if rate != SAMPLE_RATE:
            divisor = gcd(rate, SAMPLE_RATE)
            audio = resample_poly(audio, SAMPLE_RATE // divisor, rate // divisor)
        peak = np.max(np.abs(audio))
        if not np.isfinite(peak) or peak <= 1e-6:
            raise ValueError("Supertonic produced invalid speech audio.")
        # Fixed gain keeps the level consistent while future segments are still being generated.
        return np.rint(np.clip(audio, -1.0, 1.0) * (32767 * 0.70)).astype("<i2").tobytes()


def main(model, language, name, speed, text, output):
    pcm = Supertonic(model).render(text, language, name, speed)
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)


def worker(model):
    engine = Supertonic(model)
    for line in sys.stdin.buffer:
        try:
            pcm = engine.render(**json.loads(line))
            response = {"pcm": base64.b64encode(pcm).decode("ascii")}
        except Exception:
            response = {"error": "Speech synthesis failed."}
        print(json.dumps(response, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    directory, *args = sys.argv[1:]
    if args == ["--worker"]:
        worker(Path(directory))
    else:
        lang, voice, tempo = args
        main(Path(directory), lang, voice, float(tempo),
             sys.stdin.buffer.read().decode("utf-8"), sys.stdout.buffer)
