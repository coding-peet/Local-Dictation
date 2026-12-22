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


class CodexSignInTests(unittest.TestCase):
    def setUp(self):
        import bridge
        import bridge_preferences
        from unittest.mock import patch

        self.dispatch = bridge_preferences.dispatch
        self.command = self.enterContext(patch.object(bridge, "codex_command", return_value=["fixture-cli"]))
        self.run = self.enterContext(patch.object(bridge.subprocess, "run"))

    def check(self, code, stdout=b"", stderr=b""):
        self.run.return_value = subprocess.CompletedProcess([], code, stdout, stderr)
        self.run.reset_mock()
        result = self.dispatch({"op": "bridge.processing.codex.check"})
        self.run.assert_called_once_with(["fixture-cli", "login", "status"], capture_output=True,
                                         stdin=subprocess.DEVNULL, timeout=10,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(set(result), {"status", "verified"})
        self.assertTrue(result["status"])
        self.assertNotIn("private", json.dumps(result))
        return result["verified"]

    def test_explicit_chatgpt_login_on_either_stream(self):
        success = b"Logged in using ChatGPT\r\n"
        self.assertIs(self.check(0, success, b"private diagnostic"), True)
        self.assertIs(self.check(0, b"", success), True)

    def test_missing_chatgpt_login_is_distinct_from_an_uncertain_check(self):
        self.assertIs(self.check(1, b"", b"Not logged in\n"), False)
        self.assertIs(self.check(0, b"Logged in using an API key - private"), False)
        self.assertIsNone(self.check(1, b"", b"private CLI error"))
        self.assertIsNone(self.check(0, b"Warning: ChatGPT login may be required"))
        self.assertIsNone(self.check(0, b"Logged in using ChatGPT", b"Not logged in"))
        self.assertIsNone(self.check(1, b"Logged in using ChatGPT"))
        self.assertIsNone(self.check(0))

    def test_unavailable_cli_or_timeout_does_not_imply_sign_out(self):
        for error in (OSError("private"), subprocess.TimeoutExpired(["private"], 10)):
            self.run.side_effect = error
            self.assertIsNone(self.check(1))
        self.command.side_effect = RuntimeError("private missing CLI")
        self.run.reset_mock()
        result = self.dispatch({"op": "bridge.processing.codex.check"})
        self.assertIsNone(result["verified"])
        self.assertNotIn("private", json.dumps(result))
        self.run.assert_not_called()

    def test_legacy_desktop_cannot_mistake_a_failed_check_for_success(self):
        request = {"op": "bridge.processing.check"}
        self.run.return_value = subprocess.CompletedProcess([], 0, b"", b"Logged in using ChatGPT")
        self.assertEqual(self.dispatch(request), {})
        self.run.return_value = subprocess.CompletedProcess([], 1, b"", b"Not logged in")
        with self.assertRaises(ValueError) as raised:
            self.dispatch(request)
        self.assertIs(raised.exception.args[0], note_web.SettingsMessage.ErrCodexLoginRequired)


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

    def test_desktop_google_sign_in_uses_its_own_grant_and_refreshes_status(self):
        import bridge_preferences as cli
        import google_store
        from google_tasks import TASKS_SCOPE
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch.object(google_store, "google_credentials") as sign_in:
            for provider, scope, token in (
                    ("tasks", [TASKS_SCOPE], "google-tasks-token.json"),
                    ("calendar", None, "google-token.json")):
                with self.subTest(provider=provider):
                    (Path(folder) / token).write_text("{}", encoding="utf-8")
                    result = cli.dispatch({"op": "bridge.processing.google.login", "provider": provider})
                    sign_in.assert_called_once_with(Path(folder), interactive=True, scopes=scope,
                                                    token_name=token, reauthorize=True)
                    sign_in.reset_mock()
                    field = "tasksLoginConfigured" if provider == "tasks" else "calendarLoginConfigured"
                    self.assertTrue(result["processing"][field])

            with self.assertRaises(ValueError):
                cli.dispatch({"op": "bridge.processing.google.login", "provider": "unknown"})
            sign_in.assert_not_called()

    def test_failed_google_sign_in_reports_only_a_user_facing_error(self):
        import bridge_preferences as cli
        import google_store
        from unittest.mock import patch

        with patch.object(google_store, "google_credentials", side_effect=RuntimeError("private diagnostic")):
            with self.assertRaisesRegex(ValueError, "Google Tasks sign-in was not completed"):
                cli.dispatch({"op": "bridge.processing.google.login", "provider": "tasks"})

    def test_calendar_consent_guidance_requires_structured_evidence(self):
        import bridge_preferences as cli
        from google_store import CALENDAR_EVENTS_SCOPE, CALENDAR_LIST_READ_SCOPE
        from types import SimpleNamespace
        from unittest.mock import patch

        partial = Warning("private diagnostic")
        partial.new_scope = [CALENDAR_EVENTS_SCOPE]
        denied = RuntimeError("private diagnostic")
        denied.error = "access_denied"
        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch("google_store.google_credentials") as sign_in:
            for failure, granted, guidance in (
                    (partial, None, True), (denied, None, True),
                    (None, [CALENDAR_LIST_READ_SCOPE], True),
                    (RuntimeError("private diagnostic scope changed access_denied"), None, False)):
                with self.subTest(guidance=guidance, granted=granted):
                    sign_in.side_effect = failure
                    sign_in.return_value = SimpleNamespace(granted_scopes=granted)
                    with self.assertRaises(cli.GoogleSignInError) as caught:
                        cli.dispatch({"op": "bridge.processing.google.login", "provider": "calendar"})
                    message = str(caught.exception)
                    self.assertNotIn("private", message)
                    self.assertEqual("allow both permissions" in message, guidance)
            for granted in (None, [CALENDAR_LIST_READ_SCOPE, CALENDAR_EVENTS_SCOPE]):
                sign_in.side_effect = None
                sign_in.return_value = SimpleNamespace(granted_scopes=granted)
                self.assertIn("processing", cli.dispatch({"op": "bridge.processing.google.login", "provider": "calendar"}))

    def test_delivery_checks_distinguish_rejected_grants_from_uncertain_checks(self):
        import bridge_preferences as cli
        from contextlib import nullcontext
        from google.auth.exceptions import RefreshError
        from googleapiclient.errors import HttpError
        from httplib2 import Response
        from pala_google import DestinationUnavailable
        from unittest.mock import MagicMock, patch

        def unavailable(cause):
            failure = DestinationUnavailable("private diagnostic", reason_code="account_unavailable")
            failure.__cause__ = cause
            return failure

        def refused(reason):
            return HttpError(Response({"status": "403"}),
                             json.dumps({"error": {"message": "private", "errors": [{"reason": reason}]}}).encode())

        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch("pala_google._api") as open_api:
            for name in ("google-tasks-token.json", "google-token.json"):
                (Path(folder) / name).write_text("{}")
            rejected = RefreshError("private", {"error": "invalid_grant"})
            for failure, expected in ((None, True), (unavailable(rejected), False), (rejected, False),
                                      (unavailable(OSError("private")), None), (OSError("private"), None),
                                      (refused("forbidden"), False), (refused("rateLimitExceeded"), None)):
                with self.subTest(failure=type(failure).__name__, expected=expected):
                    for provider in ("calendar", None):
                        responses = [] if provider else [nullcontext(MagicMock())]
                        open_api.side_effect = responses + [failure or nullcontext(MagicMock())]
                        result = cli.dispatch({"op": "bridge.processing.google.check", "provider": provider})
                        self.assertIs(result["verified"], expected)
                        self.assertNotIn("private", json.dumps(result))
            open_api.side_effect = [OSError(), unavailable(rejected)]
            self.assertIs(cli.dispatch({"op": "bridge.processing.google.check"})["verified"], False)

    def test_desktop_google_check_reads_both_providers_and_reports_independent_status(self):
        from unittest.mock import MagicMock, patch

        import bridge_preferences as cli
        from google_tasks import TASKS_SCOPE
        from pala_google import DestinationUnavailable

        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch("pala_google._api") as open_api:
            tasks = MagicMock()
            tasks_access = MagicMock()
            tasks_access.__enter__.return_value = tasks
            open_api.side_effect = [
                tasks_access,
                DestinationUnavailable("private diagnostic", reason_code="account_unavailable"),
            ]
            state = Path(folder)
            for name in ("google-tasks-token.json", "google-token.json"):
                (state / name).write_text("{}", encoding="utf-8")
            result = cli.dispatch({"op": "bridge.processing.google.check"})
            self.assertEqual(result["status"], "Google Tasks sign-in verified. Google Calendar could not use the saved sign-in.")
            self.assertIs(result["verified"], False)
            self.assertEqual([call.args for call in open_api.call_args_list], [
                (state, "tasks", "v1", TASKS_SCOPE, "google-tasks-token.json"),
                (state, "calendar", "v3", "https://www.googleapis.com/auth/calendar.events.owned", "google-token.json"),
            ])
            tasks.tasklists.return_value.get.assert_called_once_with(tasklist="@default", fields="id")
            tasks.tasklists.return_value.get.return_value.execute.assert_called_once_with()

    def test_desktop_google_check_skips_missing_sign_in(self):
        from unittest.mock import patch

        import bridge_preferences as cli

        with tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)), \
                patch("pala_google._api") as open_api:
            result = cli.dispatch({"op": "bridge.processing.google.check"})
            self.assertEqual(result["status"], "Google Tasks sign-in required. Google Calendar sign-in required.")
            self.assertIs(result["verified"], False)
            open_api.assert_not_called()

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
