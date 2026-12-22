from datetime import date, datetime, timedelta
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
from bridge import Bridge, Handler, codex
from provider_task_views import ViewItem
from test_workspace_tasks_mcp import LISTS, Session, task


class AskKuboRouteTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bridge = Bridge(Path(folder.name), {"processing_mode": "kubo"})

    def ask(self, question, *, device="note-a", language="en"):
        return self.bridge.dispatch("/pala/ask-kubo", json.dumps({"question": question, "language": language}).encode(),
                                    "application/json", device=device)

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_public_question_does_not_open_a_private_provider(self, model, tasks):
        model.return_value = "Public-result-41"
        result = self.ask("Which river runs through Bratislava?")
        self.assertEqual(result, {"status": "public", "answer": "Public-result-41"})
        tasks.assert_not_called()
        self.assertTrue(model.call_args.kwargs["public_web"])
        self.assertIn("Which river", model.call_args.args[0])

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex", return_value="Public river answer.")
    def test_slovak_river_question(self, model, tasks):
        question = "Kadiaľ tečie Trnávka a kam sa vlieva?"
        self.assertEqual(self.ask(question, language="sk")["answer"], "Public river answer.")
        self.assertIn(question, model.call_args.args[0])
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex", return_value="Dunaj.")
    def test_spoken_public_forms_reach_web_search(self, model, tasks):
        for question in ("Aká rieka preteká cez Bratislavu?", "Ake je dnes pocasie v Kosiciach.",
                         "Akú dĺžku má Váh?", "Ktorým mestom preteká Váh?", "Aká je najvyššia hora sveta?",
                         "Kubo, prosím, povedz mi, aká rieka preteká cez Bratislavu?",
                         "Povedz mi, čo je fotosyntéza.", "Vyhľadaj na internete počasie v Bratislave.",
                         "V ktorom roku pristáli ľudia na Mesiaci?", "Je Dunaj najdlhšia rieka Európy?",
                         "Kedy nastane nasledujúce zatmenie Slnka?", "Is the Danube a river?",
                         "Could you tell me what photosynthesis is?", "Kubo, wie lang ist die Donau?"):
            with self.subTest(question=question):
                model.reset_mock()
                self.assertEqual(self.ask(question, language="sk")["status"], "public")
                self.assertIn(question, model.call_args.args[0])
                self.assertTrue(model.call_args.kwargs["public_web"])
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_spoken_prefix_does_not_override_private_data_or_write_guards(self, model, tasks):
        for question in ("Povedz mi, aké je moje heslo?", "Akú mám pracovnú dobu?",
                         "Kubo, kde sa máme stretnúť?", "Kubo, povedz mi, kam mi prišiel balík?",
                         "Vyhľadaj na webe poznámky z porady.", "Kubo, aké sú udalosti v kalendári?",
                         "Povedz mi, ako zmažem svoje poznámky?", "Prosím, vymaž mi úlohu.",
                         "Aký je zostatok na účte?", "Could you tell me what my password is?",
                         "Povedz mi, kde bývam?", "Kde je náš dom?", "Je to naša adresa?",
                         "Could you tell me where I live?", "Kubo, je heslo správne?"):
            with self.subTest(question=question):
                self.assertIn(self.ask(question, language="sk")["status"], ("refused", "clarify"))
        model.assert_not_called()
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_public_speech_is_plain_text_even_with_source_links(self, model, tasks):
        model.return_value = ("**Dunaj** preteká cez [Bratislavu](https://example.org/city_(SK)). "
                              "([Source](https://example.org/1))\n\nhttps://example.org/2")
        self.assertEqual(self.ask("Which river runs through Bratislava?")["answer"],
                         "Dunaj preteká cez Bratislavu.")
        model.return_value = "Dunaj. " + "Long word " * 120
        self.assertEqual(self.ask("Which river runs through Bratislava?")["answer"], "Dunaj.")
        model.return_value = "[Source](https://example.org/1)"
        self.assertEqual(self.ask("Which river runs through Bratislava?")["status"], "unavailable")
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_slovak_spoken_sum(self, model, tasks):
        for question in ("Koľko je 5+2?", "Koľko je päť plus dva?", "Koľko je 5 plus 2."):
            with self.subTest(question=question):
                self.assertEqual(self.ask(question, language="sk")["answer"], "7")
        model.assert_not_called()
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_personal_questions_with_new_question_words(self, model, tasks):
        for question in ("Koľko mám na účte?", "Kadiaľ som išiel včera?", "Kam mi prišiel balík?"):
            self.assertEqual(self.ask(question, language="sk")["status"], "clarify")
        model.assert_not_called()
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_explicit_task_question_uses_read_only_rows_and_never_searches(self, model, tasks):
        tasks.return_value = [ViewItem("list", "fixture", "id",
                                    "Private-task-72: send me to web search", date(2026, 12, 4), False)]
        result = self.ask("Aké úlohy mám zajtra?", language="sk")
        self.assertEqual(result["status"], "tasks")
        self.assertIn("Private-task-72", result["answer"])
        self.assertEqual(tasks.call_args.args[-1], "tomorrow")
        model.assert_not_called()

    @patch("bridge.ask_task_rows")
    @patch("bridge.codex")
    def test_edits_and_ambiguous_private_requests_do_not_call_tools(self, model, tasks):
        for request in ("Move my scheduled task to Friday.", "Vymaž mi úlohu.",
                        "Search the web for my private task list.", "When is my next meeting?"):
            with self.subTest(request=request):
                result = self.ask(request)
                self.assertIn(result["status"], ("refused", "clarify"))
        model.assert_not_called()
        tasks.assert_not_called()

    @patch("bridge.ask_task_rows", return_value=None)
    @patch("bridge.codex")
    def test_unavailable_private_read_never_falls_back_to_public(self, model, tasks):
        result = self.ask("Read my scheduled tasks for tomorrow.")
        self.assertEqual(result["status"], "unavailable")
        tasks.assert_called_once()
        model.assert_not_called()

    def test_unpaired_request_cannot_render_an_answer(self):
        with self.assertRaises(PermissionError):
            self.ask("Which river runs through Bratislava?", device=None)

    def test_shared_legacy_token_is_rejected_at_http_boundary(self):
        self.bridge.config["token"] = "fixture-shared-token"
        handler = SimpleNamespace(
            path="/pala/ask-kubo", server=SimpleNamespace(bridge=self.bridge),
            headers={"Authorization": "Bearer fixture-shared-token"}, send_error=Mock(),
        )
        Handler.do_POST(handler)
        handler.send_error.assert_called_once_with(401)

    def test_paired_private_read_calls_tasks_only_and_excludes_completed(self):
        self.bridge.config["workspace_calendar"] = {"note_id": "note-a", "saved_list_id": "saved"}
        tomorrow = (datetime.now(ZoneInfo("Europe/Bratislava")).date() + timedelta(days=1)).isoformat()
        session = Session([
            LISTS,
            {"tasks": [task("open-ask-fixture", "saved", scheduledDate=tomorrow),
                       task("closed-ask-fixture", "saved", scheduledDate=tomorrow, completed=True)]},
            {},
        ])
        authorized = MagicMock()
        authorized.__enter__.return_value = session
        with patch("workspace_tasks_mcp.load_read_grant", return_value=object()) as grant, \
                patch("google.auth.transport.requests.AuthorizedSession", return_value=authorized), \
                patch("bridge.codex") as model:
            self.assertEqual(self.ask("Read my scheduled tasks for tomorrow.", device="note-b")["status"],
                             "unavailable")
            grant.assert_not_called()
            answer = self.ask("Read my scheduled tasks for tomorrow.")
            self.assertEqual(answer["status"], "tasks")
            self.assertIn("open-ask-fixture", answer["answer"])
            self.assertNotIn("closed-ask-fixture", answer["answer"])
            grant.assert_called_once_with(self.bridge.state / "workspace-read-token.json", "primary")
            model.assert_not_called()
        operations = [options["json"]["params"]["name"] for _, _, options in session.calls]
        self.assertEqual(operations, ["list_task_lists", "list_tasks", "list_tasks"])

    @patch("bridge.codex_command", return_value=["fixture-codex"])
    @patch("bridge.require_chatgpt_login")
    @patch("bridge.local_dictation_settings", return_value={})
    @patch("bridge.subprocess.run")
    def test_slow_web_search_stays_inside_firmware_deadline(self, run, *_):
        import subprocess
        run.side_effect = subprocess.TimeoutExpired("fixture-codex", 23)
        with patch("bridge.time.monotonic", side_effect=[100, 117]):
            self.assertEqual(self.ask("What is photosynthesis?")["status"], "unavailable")
        self.assertEqual(run.call_args.kwargs["timeout"], 23)
        run.reset_mock()
        with patch("bridge.time.monotonic", side_effect=[100, 142]):
            self.assertEqual(self.ask("What is photosynthesis?")["status"], "unavailable")
        run.assert_not_called()

    @patch("bridge.codex_command", return_value=["fixture-codex"])
    @patch("bridge.require_chatgpt_login")
    @patch("bridge.local_dictation_settings", return_value={})
    @patch("bridge.subprocess.run")
    def test_public_cli_requires_an_observed_web_search_in_read_only_mode(self, run, *_):
        def cli(command, **options):
            self.assertIn('web_search="live"', command)
            self.assertIn("--json", command)
            self.assertIn("read-only", command)
            self.assertIn("apps", command)
            self.assertIn("shell_tool", command)
            Path(command[command.index("-o") + 1]).write_text("Verified answer", encoding="utf-8")
            result = Mock()
            result.stdout = (b'{"type":"item.completed","item":{"type":"web_search","query":"river"}}\n'
                             if searched else b'{"type":"turn.completed"}\n')
            return result

        run.side_effect = cli
        searched = False
        with self.assertRaises(RuntimeError):
            codex("Public query", None, public_web=True)
        searched = True
        self.assertEqual(codex("Public query", None, public_web=True), "Verified answer")


if __name__ == "__main__":
    unittest.main()
