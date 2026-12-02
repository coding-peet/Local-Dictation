"""Regression for the Windows password dialog and the BLE event loop."""
import contextlib
import io
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import measure_archive


class BluetoothMeasurementTests(unittest.TestCase):
    def test_password_window_and_ble_worker_use_separate_threads(self):
        serial = "aabbcc112233"
        ui_thread = threading.get_ident()

        def password(window):
            self.assertTrue(window)
            self.assertEqual(threading.get_ident(), ui_thread)
            return "test password"

        async def scan(tag, token, args, supplied):
            self.assertNotEqual(threading.get_ident(), ui_thread)
            self.assertEqual(supplied, "test password")
            return {"transport": "BLE"}

        args = ["measure_archive.py", "--serial", serial, "--transport", "BLE", "--password-window"]
        with (
            patch.object(sys, "argv", args),
            patch.object(measure_archive, "read_object", return_value={}),
            patch.object(measure_archive, "EnrollmentStore") as store,
            patch.object(measure_archive, "note_password", side_effect=password),
            patch.object(measure_archive, "bench_ble", new=scan),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            store.return_value.tokens.return_value = {serial: "synthetic-token-for-test"}
            store.return_value.devices.return_value = {}
            measure_archive.main()

        self.assertEqual(json.loads(output.getvalue()), {"transport": "BLE"})
