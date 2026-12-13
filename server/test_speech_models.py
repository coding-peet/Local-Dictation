import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from starlette.testclient import TestClient

from local_dictation.application import create_app
from local_dictation.config import RuntimeConfig
from test_sessions import FakeEngine


class SpeechModelTests(unittest.TestCase):
    def test_auto_language_is_scoped_and_limited_to_supported_preferences(self):
        speech_key = "speech-" + "b" * 32
        asr_key = "asr-" + "a" * 32
        headers = {"Authorization": "Bearer " + speech_key}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "keys.json"
            registry.write_text(json.dumps({
                hashlib.sha256(speech_key.encode()).hexdigest(): ["speech"],
                hashlib.sha256(asr_key.encode()).hexdigest(): ["transcription"],
            }), encoding="utf-8")
            service = Mock()
            service.models.return_value = [
                {"id": "supertonic-3", "installed": True, "languages": ["cs", "en", "sk"]},
                {"id": "piper-lili", "installed": True, "languages": ["sk"]},
            ]
            app = create_app(RuntimeConfig(root, root), FakeEngine(), application_keys=registry, speech_models=service)
            with TestClient(app, base_url="http://127.0.0.1") as client:
                path = "/v1/audio/speech/language"
                payload = {"input": "Ahoj.", "model": "supertonic-3", "preferred_languages": ["de", "en", "sk"]}
                self.assertEqual(client.post(path, json=payload).status_code, 401)
                self.assertEqual(client.post(path, headers={"Authorization": "Bearer " + asr_key}, json=payload).status_code, 403)
                self.assertEqual(client.post(path, headers=headers, json=payload | {"preferred_languages": ["de"]}).status_code, 400)
                self.assertEqual(client.post(path, headers=headers, json=payload | {"preferred_languages": ["sk", "sk"]}).status_code, 400)
                self.assertEqual(client.post(path, headers=headers, json=payload | {"input": "42"}).json(), {"language": "en"})
                self.assertEqual(client.post(path, headers=headers, json=payload | {"model": "piper-lili"}).json(), {"language": "sk"})
                with patch("local_dictation.speech.detect_speech_language", return_value="sk") as detect:
                    self.assertEqual(client.post(path, headers=headers, json=payload).json(), {"language": "sk"})
                    detect.assert_called_once_with("Ahoj.", ["en", "sk"])
                    client.post(path, headers=headers, json=payload | {"preferred_languages": []})
                    detect.assert_called_with("Ahoj.", ["cs", "en", "sk"])
            service.synthesize.assert_not_called()

    def test_catalog_management_and_selected_speech_parameters(self):
        desktop_key = "desktop-" + "a" * 32
        speech_key = "speech-" + "b" * 32
        desktop = {"Authorization": "Bearer " + desktop_key}
        speech_access = {"Authorization": "Bearer " + speech_key}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "keys.json"
            registry.write_text(json.dumps({
                hashlib.sha256(desktop_key.encode()).hexdigest(): ["speech", "models"],
                hashlib.sha256(speech_key.encode()).hexdigest(): ["speech"],
            }), encoding="utf-8")
            service = Mock()
            service.models.return_value = [{"id": "supertonic-3", "installed": False}]
            service.synthesize.return_value = b"test WAV"
            app = create_app(RuntimeConfig(root, root), FakeEngine(), application_keys=registry,
                             speech=service, speech_models=service)
            with TestClient(app, base_url="http://127.0.0.1") as client:
                path = "/v1/models/speech"
                self.assertEqual(client.get(path, headers=speech_access).status_code, 403)
                self.assertEqual(client.get(path, headers=desktop).json()["data"], service.models.return_value)
                self.assertEqual(client.post(path + "/install", headers=desktop,
                                             json={"model_id": "supertonic-3"}).status_code, 200)
                service.install.assert_called_once_with("supertonic-3")
                payload = {
                    "input": "Ahoj.", "model": "supertonic-3", "language": "sk", "voice": "F1", "speed": 0.9,
                }
                with self.assertLogs("local_dictation.speech", level="INFO") as wav_logs:
                    response = client.post("/v1/audio/speech", headers=speech_access, json=payload)
                self.assert_playback_log(wav_logs.output, "sk", "supertonic-3", "F1", payload["input"])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, b"test WAV")
                service.synthesize.assert_called_once_with("Ahoj.", "supertonic-3", "sk", "F1", 0.9)
                service.stream.return_value = (chunk for chunk in (b"first", b"second"))
                with self.assertLogs("local_dictation.speech", level="INFO") as stream_logs:
                    response = client.post("/v1/audio/speech/stream", headers=speech_access,
                                           json=payload | {"language": "en", "voice": "M2"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([json.loads(line)["type"] for line in response.iter_lines()], ["audio", "audio", "done"])
                self.assert_playback_log(stream_logs.output, "en", "supertonic-3", "M2", payload["input"])
                self.assertEqual(client.post("/v1/audio/speech", headers=speech_access, json={
                    "input": "Ahoj.", "speed": True,
                }).status_code, 400)
                self.assertEqual(client.post(path + "/remove", headers=desktop,
                                             json={"model_id": "supertonic-3"}).status_code, 200)
                service.remove.assert_called_once_with("supertonic-3")

    def assert_playback_log(self, logs, language, model, voice, private_text):
        entries = [line for line in logs if "Speech synthesis ready" in line]
        self.assertEqual(len(entries), 1, logs)
        self.assertIn(f"language={language} model={model} voice={voice}", entries[0])
        self.assertNotIn(private_text, entries[0])
