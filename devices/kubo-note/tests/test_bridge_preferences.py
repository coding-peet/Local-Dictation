"""Shared Bridge renaming preserves network identity and unrelated preferences."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
import note_web
import test_discovery
from bridge_discovery import bridge_name


class BridgeNameTests(unittest.TestCase):
    def test_name_only_update_preserves_weather_holidays_and_legacy_note_name(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            legacy = {"PalaBridgeName": "Note-2", "PalaWeatherLocation": "Trnava, SK"}
            expected = {"name": "Desk", "weatherLocation": "Trnava, SK", "holidayCountry": "SK"}
            self.assertEqual(note_web.save_bridge_name(state, " Desk ", legacy), expected)
            self.assertEqual(legacy["PalaBridgeName"], "Note-2")
            note_web.save_bridge_preferences(state, "Desk", "Wien, AT", "CZ")
            saved = note_web.save_bridge_name(state, "Home", legacy)
            self.assertEqual(saved, dict(name="Home", weatherLocation="Wien, AT", holidayCountry="CZ"))

    def test_renaming_two_bridges_preserves_pairing_hostname_and_certificate(self):
        with tempfile.TemporaryDirectory() as folder:
            states = [Path(folder) / "a", Path(folder) / "b"]
            identities = []
            for state, name in zip(states, ("Desk Bridge", "Home Bridge")):
                config = test_discovery.DiscoveryTests().pair(state, "device-a")
                before = {p.name: p.read_bytes() for p in state.iterdir() if p.is_file()}
                first = note_web.save_bridge_name(state, name, {})
                note_web.save_bridge_name(state, name + " 2", {})
                self.assertEqual(first["name"], name)
                self.assertEqual(note_web.bridge_preferences(state, {})["name"], name + " 2")
                for path, data in before.items():
                    self.assertEqual((state / path).read_bytes(), data, path)
                identities.append(bridge_name(config))
            self.assertNotEqual(*identities)

    def test_invalid_name_leaves_existing_preferences_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            note_web.save_bridge_preferences(state, "Desk", "Trnava, SK", "SK")
            before = (state / note_web.PREFERENCES).read_bytes()
            for value in ("", " " * 4, "a" * 25, "á" * 13, "bad\nname", None):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    note_web.save_bridge_name(state, value, {})
                self.assertEqual((state / note_web.PREFERENCES).read_bytes(), before)

    def test_desktop_round_trip_preserves_bridge_and_delivery_in_separate_saves(self):
        import bridge_preferences as cli
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch.object(cli, "legacy_settings", return_value={"PalaWeatherLocation": "Trnava, SK"}):
            self.assertEqual(cli.dispatch({"op": "get"})["bridge"]["holidayCountry"], "SK")
            cli.dispatch({"op": "bridge.save", "changes": {"name": "Workshop", "holidayCountry": "CZ"}})
            cli.dispatch({"op": "bridge.processing.save", "mode": "kubo", "taskList": "", "calendarId": "primary"})
            cli.dispatch({"op": "bridge.save", "changes": {"weatherLocation": "Brno, CZ"}})
            result = cli.dispatch({"op": "get"})
            self.assertEqual(result["bridge"], {
                "name": "Workshop", "weatherLocation": "Brno, CZ", "holidayCountry": "CZ"})
            self.assertEqual(result["processing"]["mode"], "kubo")
            self.assertEqual(result["processing"]["calendarId"], "primary")
            cli.dispatch({"op": "bridge.processing.save", "mode": "transcribe", "taskList": "", "calendarId": ""})
            self.assertEqual(cli.dispatch({"op": "get"})["processing"]["calendarId"], "primary")

    def test_desktop_command_is_bounded_and_uses_shared_validation(self):
        script = Path(note_web.__file__).with_name("bridge_preferences.py")
        with tempfile.TemporaryDirectory() as folder:
            program = (
                "import io,sys; from pathlib import Path; import bridge_preferences as cli; "
                "cli.STATE=Path(sys.argv[1]); "
                "cli.legacy_settings=lambda: {'PalaWeatherLocation':'Trnava, SK'}; cli.main()"
            )
            for payload, ok in (({"name": "Desk Bridge"}, True), ({"name": "x" * 25}, False)):
                result = subprocess.run([sys.executable, "-B", "-c", program, folder],
                                        input=json.dumps(payload), text=True, capture_output=True,
                                        env={**__import__("os").environ, "PYTHONPATH": str(script.parent)}, timeout=10)
                reply = json.loads(result.stdout)
                self.assertEqual(reply["ok"], ok)
                if ok:
                    self.assertEqual(reply["bridge"]["name"], "Desk Bridge")
            self.assertEqual(note_web.bridge_preferences(Path(folder), {})["weatherLocation"], "Trnava, SK")


if __name__ == "__main__":
    unittest.main()
