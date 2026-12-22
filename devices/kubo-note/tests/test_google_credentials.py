import multiprocessing
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))


def _load_in_worker(folder, both_loaded, refresh_count):
    from google_store import google_credentials

    first = True

    def load(path, scopes):
        nonlocal first
        valid = Path(path).read_text() == "fresh"
        if first:
            first = False
            both_loaded.wait(timeout=15)
        creds = Mock(valid=valid, expired=not valid, refresh_token="stub")

        def refresh(_request):
            with refresh_count.get_lock():
                refresh_count.value += 1
            creds.valid = True

        creds.refresh.side_effect = refresh
        creds.to_json.return_value = "fresh"
        return creds

    with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", side_effect=load):
        google_credentials(Path(folder))


class CredentialPersistenceTests(unittest.TestCase):
    def test_reconnect_markers_are_scoped_recoverable_and_private(self):
        from google.auth.exceptions import RefreshError
        from google_store import google_credentials

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            for name, service in (("google-token.json", "calendar"), ("google-tasks-token.json", "tasks")):
                token = state / name
                token.write_text("previous")
                marker = state / f"google-{service}-reconnect.required"
                creds = Mock(expired=True, refresh_token="stub", valid=False)
                with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=creds):
                    for code in ("temporarily_unavailable", "invalid_grant"):
                        creds.refresh.side_effect = RefreshError("private", {"error": code})
                        with self.assertRaises(RefreshError):
                            google_credentials(state, token_name=name)
                        self.assertEqual(marker.exists(), code == "invalid_grant")
                        self.assertEqual(token.read_text(), "previous")
                    self.assertEqual(marker.read_bytes(), b"")
                    creds.refresh.side_effect = lambda _: setattr(creds, "valid", True)
                    creds.to_json.return_value = "fresh"
                    google_credentials(state, token_name=name)
                    self.assertFalse(marker.exists())

    def test_only_the_active_read_grant_can_request_a_reconnect(self):
        from google_store import workspace_reconnect
        from workspace_calendar_feed import _read_grant_file

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "workspace-read-token.json"
            path.write_bytes(b"old")
            _, revision = _read_grant_file(path)
            marker = path.with_name("google-workspace-reconnect.required")
            workspace_reconnect(path, revision)
            self.assertEqual(marker.read_bytes(), b"")
            path.write_bytes(b"replacement")
            workspace_reconnect(path, None)
            workspace_reconnect(path, revision)
            self.assertFalse(marker.exists())

    def test_two_processes_only_refresh_once(self):
        ctx = multiprocessing.get_context("spawn")
        barrier, count = ctx.Barrier(2), ctx.Value("i", 0)
        with tempfile.TemporaryDirectory() as folder:
            token = Path(folder) / "google-token.json"
            token.write_text("expired")
            processes = [ctx.Process(target=_load_in_worker, args=(folder, barrier, count)) for _ in range(2)]
            for process in processes:
                process.start()
            for process in processes:
                process.join(20)
                if process.is_alive():
                    process.terminate()
                    process.join()
            self.assertEqual([p.exitcode for p in processes], [0, 0])
            self.assertEqual(count.value, 1)
            self.assertEqual(token.read_text(), "fresh")

    def test_explicit_login_recovers_revoked_refresh_grant_and_preserves_old_file_until_success(self):
        from google.auth.exceptions import RefreshError
        from google_store import google_credentials

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            token = state / "google-token.json"
            token.write_text("previous")
            expired = Mock(expired=True, refresh_token="denied", valid=False)
            expired.refresh.side_effect = RefreshError("invalid_grant: expired", {"error": "invalid_grant"})
            fresh = Mock(valid=True)
            fresh.to_json.return_value = "fresh grant"
            with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=expired), \
                    patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file") as create:
                login = create.return_value.run_local_server
                login.side_effect = [OSError("test login interrupted"), fresh]
                with self.assertRaises(OSError):
                    google_credentials(state, interactive=True)
                self.assertEqual(token.read_text(), "previous")
                self.assertIs(google_credentials(state, interactive=True), fresh)
                self.assertEqual(token.read_text(), "fresh grant")

    def test_incomplete_calendar_consent_preserves_existing_token_and_warning(self):
        import bridge_preferences as cli
        from google_store import CALENDAR_EVENTS_SCOPE

        with (tempfile.TemporaryDirectory() as folder, patch.object(cli, "STATE", Path(folder)),
              patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file") as create):
            token = Path(folder) / "google-token.json"
            marker = Path(folder) / "google-calendar-reconnect.required"
            marker.touch()
            token.write_text("previous")
            login = create.return_value.run_local_server
            login.return_value = Mock(valid=True, refresh_token="stub", granted_scopes=[CALENDAR_EVENTS_SCOPE])
            with self.assertRaisesRegex(cli.GoogleSignInError, "allow both permissions"):
                cli.sign_in_to_google("calendar")
            login.return_value.to_json.assert_not_called()
            self.assertEqual(token.read_text(), "previous")
            self.assertTrue(marker.exists())

    def test_desktop_reauthorization_replaces_the_grant_only_after_offline_access(self):
        from google_store import google_credentials

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            token = state / "google-token.json"
            token.write_text("previous")
            existing = Mock(valid=True)
            incomplete = Mock(valid=True, refresh_token=None)
            fresh = Mock(valid=True, refresh_token="new-refresh")
            fresh.to_json.return_value = "fresh grant"
            with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=existing), \
                    patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file") as create:
                login = create.return_value.run_local_server
                login.side_effect = [OSError("interrupted"), incomplete, fresh]
                with self.assertRaises(OSError):
                    google_credentials(state, interactive=True, reauthorize=True)
                self.assertEqual(token.read_text(), "previous")
                with self.assertRaisesRegex(RuntimeError, "offline access"):
                    google_credentials(state, interactive=True, reauthorize=True)
                self.assertEqual(token.read_text(), "previous")
                self.assertIs(google_credentials(state, interactive=True, reauthorize=True), fresh)
                self.assertEqual(token.read_text(), "fresh grant")
                login.assert_called_with(port=0, authorization_prompt_message=None,
                                         timeout_seconds=240, prompt="consent select_account")

    def test_background_or_transient_refresh_failure_never_launches_authorization(self):
        from google.auth.exceptions import RefreshError
        from google_store import google_credentials

        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            token = state / "google-token.json"
            token.write_text("previous")
            for interactive, code in ((False, "invalid_grant"), (True, "temporarily_unavailable")):
                creds = Mock(expired=True, refresh_token="test", valid=False)
                creds.refresh.side_effect = RefreshError(code, {"error": code})
                with self.subTest(interactive=interactive, code=code), \
                        patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=creds), \
                        patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file") as create, \
                        self.assertRaises(RefreshError):
                    google_credentials(state, interactive=interactive)
                create.assert_not_called()
                self.assertEqual(token.read_text(), "previous")

    def test_failed_replace_preserves_previous_token_and_removes_private_temporary_file(self):
        from google_store import google_credentials

        with tempfile.TemporaryDirectory() as folder:
            token = Path(folder) / "google-token.json"
            token.write_text("previous")
            creds = Mock(expired=True, refresh_token="stub", valid=False)
            creds.refresh.side_effect = lambda _: setattr(creds, "valid", True)
            creds.to_json.return_value = "new"
            with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=creds), \
                    patch("google_store.os.replace", side_effect=OSError("test replace error")), \
                    self.assertRaises(OSError):
                google_credentials(token.parent)
            self.assertEqual(token.read_text(), "previous")
            self.assertFalse(list(token.parent.glob("*.tmp")))
