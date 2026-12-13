"""Synthetic tests. No production listener, credentials or model runtime."""
import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import typewhisper_gateway as gateway
from test_server import multipart


class GatewayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.key = Path(tmp.name) / "typewhisper.key"
        self.key.write_text("a" * 40)
        self.registry = self.key.with_name("registry.json")
        self.digest = hashlib.sha256(self.key.read_bytes()).hexdigest()
        self.registry.write_text(json.dumps({self.digest: ["transcription"]}))
        self.backend = gateway.Backend(self.key)
        self.backend.request = Mock(return_value={"process_id": 77, "ready": True})
        self.server = gateway.listener(0, self.backend)
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, args=(.01,), daemon=True).start()
        self.addCleanup(self.server.shutdown)

    def call(self, path="/health", data=None, headers=None):
        conn = http.client.HTTPConnection(gateway.HOST, self.server.server_port, timeout=4)
        try:
            conn.request("GET" if data is None else "POST", path, data,
                         headers or {"Content-Type": "multipart/form-data; boundary=asr-test"})
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def post(self, **kw):
        return self.call("/v1/audio/transcriptions", multipart(**kw))

    def test_scoped_identity_and_revocation(self):
        self.assertTrue(json.loads(self.call()[1])["ready"])
        for scopes in ([], ["speech"], ["transcription", "models"]):
            self.registry.write_text(json.dumps({self.digest: scopes}))
            self.assertFalse(json.loads(self.call()[1])["ready"])
            with self.assertRaises(PermissionError):
                self.backend.token()

    def test_protocol(self):
        self.assertEqual(len(json.loads(self.call("/v1/models")[1])["data"]), 2)
        for fmt, result in (("text", b"one"), ("json", b'{"text": "one"}'),
                            ("verbose_json", b'{"text": "one", "segments": []}')):
            self.backend.request.return_value = (200, result)
            self.assertEqual(self.post(model="kinit-turbo", fmt=fmt), (200, result))
            self.assertIn(gateway.FAST_MODEL_ID.encode(), self.backend.request.call_args.args[0])
        self.backend.request.return_value = (200, b"two")
        self.assertEqual(self.post(model="whisper-large", language="english", fmt="text")[0], 200)
        self.assertIn(gateway.PRECISE_MODEL_ID.encode(), self.backend.request.call_args.args[0])

    def test_no_scope_expansion(self):
        for path in ("/v1/audio/speech", "/v1/models/test", "/v1/audio/sessions"):
            self.assertEqual(self.call(path, b"x")[0], 404)
        self.assertEqual(self.call(headers={"Origin":"http://localhost"})[0], 403)
        self.assertEqual(self.post(model="unknown")[0], 400)
        self.assertEqual(self.post(language="en")[0], 400)
        self.backend.request.assert_not_called()

    def test_busy_and_backend_loss_no_retry(self):
        with self.server.gate:
            self.assertEqual(self.post()[0], 409)
        self.backend.request.side_effect = [(409,b""), ConnectionResetError(), (200,b"ok")]
        self.assertEqual(self.post()[0], 409)
        self.assertEqual(self.post()[0], 503)
        self.assertEqual(self.post(fmt="text"), (200,b"ok"))
        self.assertEqual(self.backend.request.call_count, 3)

    def test_untrusted_peer_never_receives_key(self):
        backend = gateway.Backend(self.key)
        with patch.object(gateway, "HTTPConnection") as conn, \
                patch.object(gateway, "trusted_peer", side_effect=OSError()):
            with self.assertRaises(OSError):
                backend.request(b"audio", "multipart/form-data")
            conn.return_value.request.assert_not_called()

    def test_start_race_and_crash_recovery(self):
        with self.assertRaises(OSError):
            gateway.listener(self.server.server_port, self.backend)
        stop = threading.Event()
        launch = Mock()
        responses = iter([ConnectionRefusedError(), {"ready":False}, {"busy":True},
                          TimeoutError(), OSError(), ConnectionRefusedError(), {"ready":True}])
        def probe():
            item = next(responses)
            if isinstance(item, Exception):
                raise item
            if item.get("ready"):
                stop.set()
            return item
        self.backend.request.side_effect = probe
        gateway.supervise(self.backend, stop, launch, .001)
        self.assertEqual(launch.call_count, 2)
