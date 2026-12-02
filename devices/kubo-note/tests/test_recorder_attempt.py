import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))


class AttemptTests(unittest.TestCase):
    def test_operator_and_peer_cannot_acquire_existing_grant_from_empty_journal(self):
        from recorder_delivery import Delivery, attempt_owner
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as other:
            plan = Delivery("a" * 64, "tasks", "list", [], None, Path(first))
            token = attempt_owner(Path(first), "note", 9, plan)
            self.assertRegex(token, r"^[0-9a-f]{32}$")
            self.assertEqual(attempt_owner(Path(first), "note", 9, plan), token)
            self.assertNotEqual(attempt_owner(Path(other), "note", 9, plan), token)

    def test_expired_calendar_retry_can_ack_existing_event_without_an_insert(self):
        from recorder_delivery import CalendarDelivery
        plan = CalendarDelivery("a" * 64, "V2", {"due": "2000-01-01T10:00", "end": "2000-01-01T11:00"},
                                {"timezone": "UTC"}, None, None)
        with patch("google_store.apply_google") as apply:
            self.assertTrue(plan.settle("write"))
            self.assertIs(apply.call_args.kwargs["write"], False)
            apply.side_effect = RuntimeError("no event")
            self.assertFalse(plan.settle("write"))
            self.assertIs(apply.call_args.kwargs["write"], False)

    def test_valid_oauth_credentials_do_not_rewrite_token(self):
        from google_store import google_credentials
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            token = state / "google-token.json"
            token.write_text("unchanged")
            creds = Mock(expired=False, valid=True)
            with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=creds):
                self.assertIs(google_credentials(state), creds)
            self.assertEqual(token.read_text(), "unchanged")
