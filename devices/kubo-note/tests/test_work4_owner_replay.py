"""Replay the USB worker against native SD grants and isolated provider state."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import test_google_tasks as fake_google
from test_usb_sync import FakePala, PREFIX, TOKEN
from bridge import Bridge
import google_tasks
import usb_sync


DEVICE = "paired-note"
TEXT = "Pridaj do nákupného zoznamu mlieko a chlieb"


def compile_card(output):
    source = Path(__file__).with_name("work4_card.cpp").resolve()
    exe = output / ("card.exe" if os.name == "nt" else "card")
    compiler = shutil.which("c++") or shutil.which("clang++")
    if compiler:
        cmd = [compiler, "-std=c++17", str(source), "-o", str(exe)]
    elif os.name == "nt":
        cmd = ["cl", "/nologo", "/std:c++17", "/EHsc", "/utf-8", str(source), "/Fe:card.exe"]
        if not shutil.which("cl"):
            vs = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/2022/BuildTools/VC/Auxiliary/Build/vcvars64.bat"
            if not vs.is_file():
                raise unittest.SkipTest("The host C++ compiler is unavailable")
            launcher = output / "compile.cmd"
            launcher.write_text('@set VSCMD_SKIP_SENDTELEMETRY=1\n'
                                r'@set "PATH=%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem;%SystemRoot%\System32\WindowsPowerShell\v1.0"'
                                + f'\n@call "{vs}" >nul\n@if errorlevel 1 exit /b 1\n@'
                                + subprocess.list2cmdline(cmd) + '\n')
            cmd = ["cmd", "/d", "/c", "compile.cmd"]
    else:
        raise unittest.SkipTest("The host C++ compiler is unavailable")
    subprocess.run(cmd, cwd=output, check=True, timeout=90)
    try:
        # Without a command the helper exits immediately without touching any markers.
        check = subprocess.run([exe], cwd=output, timeout=10)
    except PermissionError as error:
        raise unittest.SkipTest("Set TMPDIR to an executable host-test build directory") from error
    if check.returncode != 1:
        raise RuntimeError("The recorder SD fixture did not start as expected")
    return exe


class Work4Card(FakePala):
    def __init__(self, card, exe):
        super().__init__()
        self.directory, self.exe = card, exe
        self.saved_text = TEXT.encode()
        self.drop_grant = False
        self.grants = []

    def write(self, raw):
        command, *args = raw[len(PREFIX):].decode().strip().split()
        if command == "WORK-PROTOCOL":
            self.reply({("INTAKE",): "WORK3", ("INTAKE", "OWNER"): "WORK4"}[tuple(args)])
        elif command == "WORK-NEXT":
            pending = int(args[0]) < 42 and not (self.directory / "42.delivery").exists()
            self.reply("WORK 42 TEXT" if pending else "EMPTY RECHECK")
        elif command in ("WORK-PLAN", "WORK-CLAIM", "WORK-DONE"):
            response = subprocess.run([self.exe, command, *args], cwd=self.directory, check=True,
                                      text=True, capture_output=True, timeout=10).stdout
            if command == "WORK-CLAIM":
                self.grants.append(response)
                if self.drop_grant:
                    self.drop_grant = False
                    raise OSError("USB disconnected before the grant reply")
            self.reply(response)
        else:
            return super().write(raw)
        return len(raw)


class Work4ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.exe = compile_card(Path(build.name))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        card, self.first, self.other = (root / key for key in ("card", "a", "b"))
        for directory in (card, self.first, self.other):
            directory.mkdir()
        self.card = Work4Card(card, self.exe)
        self.provider = fake_google.GoogleTasksDeliveryTests()
        self.provider.setUp()
        cfg = {"id": self.provider.list_id, "title": "Nákup"}
        self.config = {"processing_mode": "kubo", "google_routes": {"shopping": cfg}}
        def task_list(tasklist):
            request = Mock()
            request.execute.return_value = {"id": "account"} if tasklist == "@default" else cfg
            return request
        self.provider.api.tasklists.return_value.get.side_effect = task_list
        api = self.enterContext(patch("recorder_delivery._api"))
        api.return_value.__enter__.return_value = self.provider.api

    def drain(self, state):
        usb_sync._drain_link(self.card, TOKEN, Bridge(state, self.config), threading.Event(), device=DEVICE)

    def verify_resume(self, already_written):
        receipt = self.card.directory / "42.delivery"
        self.assertEqual(self.provider.tasks.insert.call_count, already_written)
        self.assertFalse(receipt.exists())
        self.drain(self.other)
        self.assertEqual(self.card.grants[-1], "RECONCILE")
        self.assertEqual(self.provider.tasks.insert.call_count, already_written)
        self.assertFalse(receipt.exists())
        self.drain(self.first)
        self.assertEqual(self.card.grants[-1], "CLAIMED")
        self.assertTrue(receipt.is_file())
        self.drain(self.first)
        self.assertEqual(self.provider.tasks.insert.call_count, 2)
        self.provider.tasks.patch.assert_not_called()
        self.assertCountEqual([row["title"] for row in self.provider.rows.values()], ["mlieko", "chlieb"])

    def test_owner_resumes_grant_whose_first_reply_was_lost(self):
        self.card.drop_grant = True
        with self.assertRaises(OSError):
            self.drain(self.first)
        self.assertEqual(self.card.grants, ["CLAIMED"])
        self.verify_resume(0)

    def test_owner_resumes_between_two_purchase_actions(self):
        class PowerCut(BaseException):
            pass

        def cut_before_second(state, api, list_id, title, action_key, mode):
            if title == "chlieb":
                raise PowerCut()
            return google_tasks.settle_clean_purchase(state, api, list_id, title, action_key, mode)

        with patch("recorder_delivery.settle_clean_purchase", cut_before_second), self.assertRaises(PowerCut):
            self.drain(self.first)
        self.verify_resume(1)

    def test_wifi_apply_refuses_owner_from_different_bridge(self):
        def post(state, route, doc):
            return Bridge(state, self.config).dispatch("/pala/recorder-" + route, json.dumps(doc).encode(),
                                                       "application/json", device=DEVICE)
        doc = {"note": 42, "text": TEXT, "plan": "", "ownerProtocol": True}
        plan = post(self.first, "plan", doc)
        other = post(self.other, "plan", doc)
        self.assertEqual(plan["digest"], other["digest"])
        self.assertNotEqual(plan["owner"], other["owner"])
        request = {**doc, **plan, "mode": "write"}
        self.assertFalse(post(self.other, "apply", request)["confirmed"])
        self.assertFalse(post(self.first, "apply", {**request, "owner": other["owner"]})["confirmed"])
        self.provider.tasks.insert.assert_not_called()
        self.assertTrue(post(self.first, "apply", request)["confirmed"])
        self.assertTrue(post(self.first, "apply", request)["confirmed"])
        self.assertEqual(self.provider.tasks.insert.call_count, 2)
        self.provider.tasks.patch.assert_not_called()
