"""Connections verifies the paired Workspace selection before installing a read-only grant."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
import bridge_preferences as cli
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from test_workspace_tasks_mcp import Response, Session

SCOPES = ["https://www.googleapis.com/auth/tasks.readonly",
          "https://www.googleapis.com/auth/calendar.events.readonly"]


class WorkspaceConnectionsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name)
        self.enterContext(patch.object(cli, "STATE", self.state))
        self.config = {"workspace_calendar": {"note_id": "aa:bb:01:02:03:04", "saved_list_id": "stable-id"},
                       "device_tokens": {"AABB01020304": "test-pairing"}}
        self.config_path = self.state / "config.json"
        self.config_path.write_text(json.dumps(self.config))
        self.token = self.state / "workspace-read-token.json"
        self.token.write_text("previous")
        self.client = self.state / "workspace-tasks-client.json"
        self.client.write_text("{}")
        self.credentials = Credentials("test-access", refresh_token="test-refresh",
                                       token_uri="https://oauth2.googleapis.com/token", client_id="test-id",
                                       client_secret="test-secret", scopes=SCOPES, granted_scopes=SCOPES)
        self.flow = self.enterContext(patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file"))
        self.login = self.flow.return_value.run_local_server
        self.login.return_value = self.credentials
        self.session = self.enterContext(patch("google.auth.transport.requests.AuthorizedSession"))

    def read_replies(self, replies):
        session = Session(replies)
        self.session.return_value = nullcontext(session)
        return session

    def sign_in(self):
        return cli.dispatch({"op": "bridge.processing.google.login", "provider": "workspace"})

    def check(self):
        return cli.dispatch({"op": "bridge.workspace.check"})["status"]

    def test_exact_consent_and_real_configured_list_and_calendar_reads_before_install(self):
        session = self.read_replies([{"taskLists": [{"id": "stable-id", "title": "private list"}]},
                                     {"tasks": [{"id": "t1", "title": "private task"}]}, {"events": []}])
        reply = self.sign_in()
        self.assertEqual(reply["workspaceStatus"], "Saved items and Agenda access verified.")
        self.assertTrue(reply["processing"]["workspaceLoginConfigured"])
        self.assertNotIn("private", json.dumps(reply))
        self.assertEqual(self.flow.call_args.args, (str(self.client), tuple(SCOPES)))
        self.assertTrue(self.flow.call_args.kwargs["autogenerate_code_verifier"])
        options = self.login.call_args.kwargs
        self.assertEqual(options["include_granted_scopes"], "false")
        self.assertEqual(options["access_type"], "offline")
        self.assertIn("select_account", options["prompt"])
        self.assertEqual(options["host"], "127.0.0.1")
        self.assertIsNone(options["authorization_prompt_message"])
        params = [call[2]["json"]["params"] for call in session.calls]
        self.assertEqual([p["name"] for p in params], ["list_task_lists", "list_tasks", "list_events"])
        self.assertEqual(params[1]["arguments"]["filter"]["taskListId"], "stable-id")
        self.assertEqual(params[2]["arguments"]["calendarId"], "primary")
        saved = json.loads(self.token.read_bytes())
        self.assertEqual(saved["refresh_token"], "test-refresh")
        self.assertNotIn("token", saved)
        self.assertFalse((self.state / "google-token.json").exists())
        self.assertFalse((self.state / "google-tasks-token.json").exists())

    def test_check_bounds_data_reads_and_finds_list_beyond_default_catalog_size(self):
        self.token.write_text(self.credentials.to_json(strip=("token", "expiry")))
        many = [{"id": f"other-{i}"} for i in range(100)]
        session = self.read_replies([{"taskLists": many, "hasMoreItems": True},
                                     {"taskLists": [*many, {"id": "stable-id"}]},
                                     {"tasks": [{"id": "one", "taskListId": "stable-id"}], "nextPageToken": "more"},
                                     {"events": [], "nextPageToken": "more"}])
        self.assertEqual(self.check(), "Saved items and Agenda access verified.")
        params = [call[2]["json"]["params"] for call in session.calls]
        self.assertEqual([p["name"] for p in params], ["list_task_lists", "list_task_lists", "list_tasks", "list_events"])
        self.assertGreaterEqual(params[1]["arguments"]["pageSize"], 101)
        self.assertEqual(params[2]["arguments"]["pageSize"], 1)
        self.assertEqual(params[3]["arguments"]["pageSize"], 1)

    def test_ambiguous_default_alias_cannot_authorize_another_accounts_list(self):
        self.config["workspace_calendar"]["saved_list_id"] = "~default"
        self.config_path.write_text(json.dumps(self.config))
        with self.assertRaisesRegex(cli.GoogleSignInError, "account-specific"):
            self.sign_in()
        self.login.assert_not_called()
        self.assertEqual(self.token.read_text(), "previous")

    def test_a_delivery_probe_does_not_open_another_providers_grant(self):
        from unittest.mock import MagicMock
        for provider, other in (("tasks", "calendar"), ("calendar", "tasks")):
            for filename in ("google-tasks-token.json", "google-token.json"):
                (self.state / filename).write_text("{}")
            with self.subTest(provider=provider), patch("pala_google._api", return_value=nullcontext(MagicMock())) as api:
                reply = cli.dispatch({"op": "bridge.processing.google.check", "provider": provider})
                self.assertIn("verified", reply["status"])
                self.assertIs(reply["verified"], True)
                self.assertNotIn(other, reply["status"].lower())
                self.assertEqual([c.args[1] for c in api.call_args_list], [provider])

    def test_brief_windows_sharing_violation_finishes_after_single_consent(self):
        import note_web

        self.read_replies([{"taskLists": [{"id": "stable-id"}]}, {}, {}])
        replace = note_web.os.replace
        calls = 0

        def busy_once(source, target):
            nonlocal calls
            calls += 1
            if calls == 1:
                error = PermissionError("fixture reader temporarily holds the old grant")
                error.winerror = 32
                raise error
            return replace(source, target)

        with patch.object(note_web.os, "replace", busy_once):
            reply = self.sign_in()
        self.assertEqual(reply["workspaceStatus"], "Saved items and Agenda access verified.")
        self.assertEqual(self.login.call_count, 1)
        self.assertEqual(json.loads(self.token.read_bytes())["refresh_token"], "test-refresh")

    def test_cancel_or_overbroad_grant_preserves_previous_file_without_reading_data(self):
        for interrupt in (True, False):
            with self.subTest(interrupt=interrupt):
                self.login.side_effect = RuntimeError("private diagnostic") if interrupt else None
                if not interrupt:
                    self.credentials._granted_scopes = [*SCOPES, "https://www.googleapis.com/auth/tasks"]
                with self.assertRaises(cli.GoogleSignInError) as error:
                    self.sign_in()
                self.assertNotIn("private", str(error.exception))
                self.assertEqual(self.token.read_text(), "previous")
                self.session.assert_not_called()

    def test_denied_refresh_of_new_consent_cannot_replace_the_previous_grant(self):
        import requests
        from test_stage3_workspace_contract import ScriptedHttp

        def reject_refresh(request):
            self.assertEqual(request.url, "https://oauth2.googleapis.com/token")
            return 400, {"error": "invalid_grant"}

        exchanges = ScriptedHttp(reject_refresh)
        with patch("google.auth.transport.requests.AuthorizedSession", AuthorizedSession), \
                patch.object(requests.adapters.HTTPAdapter, "send", exchanges.send), \
                self.assertRaisesRegex(cli.GoogleSignInError, "refused"):
            self.sign_in()
        self.assertEqual(self.token.read_text(), "previous")
        self.assertEqual(len(exchanges.requests), 1)
        self.assertNotIn("test-access", str(exchanges.requests[0].body))

    def test_other_account_or_refused_calendar_keeps_previous_grant(self):
        for replies in ([{"taskLists": []}, {"events": []}],
                        [{"taskLists": [{"id": "stable-id"}]}, {}, Response({}, 403)]):
            with self.subTest(replies=replies):
                self.read_replies(replies)
                with self.assertRaises(cli.GoogleSignInError):
                    self.sign_in()
                self.assertEqual(self.token.read_text(), "previous")

    def test_unpaired_or_changed_selection_cannot_install_or_verify_a_grant(self):
        self.config["device_tokens"] = {"other": "test"}
        self.config_path.write_text(json.dumps(self.config))
        with self.assertRaisesRegex(cli.GoogleSignInError, "paired Note"):
            self.sign_in()
        self.login.assert_not_called()
        self.assertIn("paired Note", self.check())
        self.config["device_tokens"] = {"AABB01020304": "test"}
        self.config_path.write_text(json.dumps(self.config))
        def switch_selection(**_):
            self.config["workspace_calendar"]["saved_list_id"] = "different"
            self.config_path.write_text(json.dumps(self.config))
            return self.credentials
        self.login.side_effect = switch_selection
        self.read_replies([{"taskLists": [{"id": "stable-id"}]}, {}, {}])
        with self.assertRaises(cli.GoogleSignInError):
            self.sign_in()
        self.assertEqual(self.token.read_text(), "previous")

    def test_workspace_check_separates_missing_invalid_and_offline_grants(self):
        self.token.unlink()
        self.assertIs(cli.dispatch({"op": "bridge.workspace.check"})["verified"], False)
        for raw in ("invalid json", json.dumps({"scopes": SCOPES[:1]})):
            self.token.write_text(raw)
            self.assertIs(cli.dispatch({"op": "bridge.workspace.check"})["verified"], False)
        self.token.write_text(self.credentials.to_json(strip=("token", "expiry")))
        for replies, verified in (([{"taskLists": [{"id": "stable-id"}]}, {}, {}], True),
                                  ([{"taskLists": [{"id": "stable-id"}]}, {}, Response({}, 403)], False),
                                  ([Response({}, 503)], None),
                                  ([{"taskLists": []}, {}], None)):
            with self.subTest(verified=verified):
                self.read_replies(replies)
                reply = cli.dispatch({"op": "bridge.workspace.check"})
                self.assertIs(reply["verified"], verified)
                self.assertNotIn("stable-id", json.dumps(reply))
        self.login.assert_not_called()

    def test_check_uses_only_read_grant_reports_empty_list_and_refused_calendar_independently_of_delivery(self):
        self.token.write_text(self.credentials.to_json(strip=("token", "expiry")))
        for replies, expected in (([{"taskLists": [{"id": "stable-id"}]}, {}, {}], "access verified"),
                                  ([{"taskLists": [{"id": "stable-id"}]}, {}, Response({}, 403)], "refused"),
                                  ([{"taskLists": []}, {}], "list"),
                                  ([{"taskLists": [{"id": "stable-id"}]}, {}, {"events": [{}]}], "could not"),
                                  ([Response({}, 503)], "could not")):
            with self.subTest(expected=expected):
                self.read_replies(replies)
                self.assertIn(expected, self.check())
        self.login.assert_not_called()
