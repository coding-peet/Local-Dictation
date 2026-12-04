import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

NOTE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NOTE / "mac-bridge"))

import bridge
import bridge_preferences
import note_web
import setup_window
from pala_google import DeliveryQueue
from recorder_delivery import Delivery, settle_recorder_delivery


class ClientRegressionTests(unittest.TestCase):
    def test_installer_targets_and_apple_prerequisites(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertNotIn(setup_window.APPLE, setup_window.available_profiles(root, root, "darwin"))
            self.assertEqual(setup_window.firmware_target(setup_window.ANDROID), "pala_note_stage3")
            self.assertEqual(setup_window.firmware_target(setup_window.STOCK), "pala_note_2")
            self.assertEqual(setup_window.firmware_target(setup_window.APPLE), "pala_note_2")
            scripts = root / "mac-bridge"
            scripts.mkdir()
            (scripts / "apple_note.js").touch()
            (scripts / "build-helper.sh").touch()
            self.assertIn(setup_window.APPLE, setup_window.available_profiles(root, root, "darwin"))
            self.assertNotIn(setup_window.APPLE, setup_window.available_profiles(root, root, "win32"))

    def test_android_snapshot_only_publishes_to_its_pair(self):
        sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
        jar = Path(sdk) / "platforms/android-35/android.jar" if sdk else None
        if not jar or not jar.is_file():
            self.skipTest("Android SDK 35 is unavailable")
        jdk = os.environ.get("JAVA_HOME")
        search_path = str(Path(jdk) / "bin") if jdk else None
        compiler = shutil.which("javac", path=search_path)
        java = shutil.which("java", path=search_path)
        if not compiler or not java:
            self.skipTest("JDK is unavailable")
        sources = list((NOTE / "samsung/app/src/main/java/local/palanote/phone").glob("*.java"))
        with tempfile.TemporaryDirectory() as output:
            subprocess.run([compiler, "-encoding", "UTF-8", "-classpath", str(jar), "-d", output,
                            *map(str, sources), str(NOTE / "tests/PhoneCacheTest.java")], check=True, timeout=60)
            subprocess.run([java, "-classpath", os.pathsep.join((output, str(jar))),
                            "local.palanote.phone.PhoneCacheTest"], check=True, timeout=30)

    def test_partial_desktop_save_preserves_new_bridge_name(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            legacy = {"PalaBridgeName": "Original", "PalaWeatherLocation": "Trnava, SK"}
            self.enterContext(patch.object(bridge_preferences, "STATE", state))
            self.enterContext(patch.object(bridge_preferences, "legacy_settings", return_value=legacy))
            note_web.save_bridge_name(state, "Desk", legacy)
            result = bridge_preferences.dispatch({"op": "bridge.save", "changes": {"weatherLocation": "Zilina, SK"}})
            self.assertEqual(result["bridge"], {"name": "Desk", "weatherLocation": "Zilina, SK",
                                               "holidayCountry": "SK"})
            with self.assertRaises(ValueError):
                bridge_preferences.dispatch({"op": "bridge.save", "changes": {"unknown": "bad"}})

    def test_phone_combines_legacy_and_confirmed_recordings_once(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            service = bridge.Bridge(state, {"destination": "google"})
            (state / "phone-token").write_text("fixture")
            with service.database() as db:
                db.execute("INSERT INTO actions VALUES (?, ?, 'done')",
                           ("old", json.dumps({"kind": "shopping", "title": "Bread"})))
            queue = DeliveryQueue(state)
            purchase = Delivery("test", "shopping", "list", [("work1-test-0", "Milk")], None, state, purchase=True)
            with patch("recorder_delivery.settle_clean_purchase", return_value=True):
                for _ in range(2):
                    self.assertTrue(settle_recorder_delivery(state, "fixture", 100, purchase, "reconcile"))
            queue.record_recorder_delivery("fixture", 101)
            req = SimpleNamespace(server=SimpleNamespace(bridge=service), path="/pala/shopping",
                                  headers={"Authorization": "Bearer fixture"}, send_error=Mock(), send_json=Mock())
            bridge.Handler.do_GET(req)
            req.send_json.assert_called_once_with(200, [{"id": "old", "title": "Bread"},
                                                        {"id": "work1-test-0", "title": "Milk"}])

if __name__ == "__main__":
    unittest.main()
