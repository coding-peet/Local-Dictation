"""Run the installer entry point with a synthetic serial port and flash command."""
import json
from pathlib import Path
import queue
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

import setup_window as installer
from usb_sync import UsbSyncError


SERIAL = "010203040506"
PORT = "COM24"
TOKEN = "fixture-device-token"
PALA = (0x303A, 0x1001)


class InlineThread:
    def __init__(self, *, target, daemon):
        self.target = target

    def start(self):
        self.target()


class InstallerFirmwareGuardTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.state = root / "state"
        self.state.mkdir()
        source = root / "project"
        for folder in ("pala_note", "certs"):
            (source / folder).mkdir(parents=True)
        for file in ("pala_note/config.h", "platformio.ini", "partitions_pala_8MB.csv"):
            (source / file).write_bytes((installer.ROOT / file).read_bytes())
        self.enterContext(patch.object(installer, "ROOT", source))
        self.enterContext(patch.object(installer, "STATE", self.state))
        self.enterContext(patch("serial.tools.list_ports.comports", side_effect=lambda: [self.port]))
        self.enterContext(patch("usb_sync._open_link"))
        self.health = self.enterContext(patch("usb_sync.paired_config"))
        self.real_blank = installer.verify_blank_board
        self.blank = self.enterContext(patch.object(installer, "verify_blank_board", return_value=True))
        self.enterContext(patch.object(installer.time, "sleep"))
        self.confirm = self.enterContext(patch.object(installer.messagebox, "askyesno", return_value=True))
        self.error = self.enterContext(patch.object(installer.messagebox, "showerror"))
        self.enterContext(patch.object(installer.threading, "Thread", InlineThread))
        self.port = SimpleNamespace(vid=PALA[0], pid=PALA[1], device=PORT, serial_number="01:02:03:04:05:06")
        self.target = installer.ANDROID
        self.commands = []
        self.after_build = lambda: None
        self.wizard = SimpleNamespace(
            profile=Mock(get=lambda: self.target), port=Mock(get=lambda: PORT), busy=False,
            profiles=[installer.STOCK, installer.ANDROID], messages=queue.Queue(), shopping_list="Nákup",
            fields={i: Mock(get=lambda v=value: v) for i, value in enumerate(
                ("192.168.10.2", str(source / "platformio.ini"), "48", "17", "primary", ""))},
            stream=self.stream)

    def paired(self, version):
        (self.state / "config.json").write_text(json.dumps({"device_tokens": {SERIAL: TOKEN}}))
        self.health.return_value = {"ok": True, "transport": "USB", "device": {"firmware": version}}

    def stream(self, cmd, project):
        self.commands.append(cmd)
        if len(self.commands) == 1:
            self.after_build()

    def run_wizard(self, upload=True, *, replace=False):
        self.wizard.busy = False
        installer.Installer.run(self.wizard, upload, replace=replace)

    def test_existing_diagnostic_keeps_its_image_after_profile_changes_in_ui(self):
        self.paired("v2.0.0-stage3-trial2-diag8")
        self.after_build = lambda: setattr(self, "target", installer.STOCK)
        with patch.object(installer, "pair", return_value=TOKEN):
            self.run_wizard()
        cmd = [sys.executable, "-m", "platformio", "run", "-e", "pala_note_stage3_diagnostic"]
        self.assertEqual(self.commands, [cmd, cmd + ["-t", "nobuild", "-t", "upload", "--upload-port", PORT]])
        self.blank.assert_not_called()
        self.assertEqual(self.health.call_count, 3)
        self.assertIn("pala_note_stage3_diagnostic", self.confirm.call_args.args[1])
        self.assertEqual(self.health.call_args.args[1:], (TOKEN, {"op": "get"}))

    def stage3_source(self, version):
        (installer.ROOT / "pala_note/config.h").write_text(
            '#define PALA_NOTE_VERSION "2.0.0-stage3-trial2-diag12"\n'
            '#define PALA_NOTE_VERSION "2.0.0-stage3-trial2"\n'
            f'#define PALA_NOTE_VERSION "{version}"\n', encoding="utf-8")

    def test_final_stage3_accepts_rc_and_final_aliases_without_changing_families(self):
        for final in ("2.0.0", "2.0.0-stage3"):
            with self.subTest(final=final):
                self.stage3_source(final)
                self.assertEqual(installer.build_version(installer.ROOT, "pala_note_stage3"), "v" + final)
                for version, target in (("v2.0.0-rc93", "pala_note_stage3"),
                                        ("v2.0.0-stage3-rc20", "pala_note_stage3"),
                                        ("v2.0.0", "pala_note_stage3"),
                                        ("2.0.0-stage3", "pala_note_stage3"),
                                        ("v2.0.0-stage3-trial2", "pala_note_stage3_trial"),
                                        ("v2.0.0-stage3-trial2-diag9", "pala_note_stage3_diagnostic")):
                    self.assertEqual(installer.select_installed_target(installer.ANDROID, version), target)
                for profile in (installer.STOCK, installer.APPLE):
                    with self.assertRaises(ValueError):
                        installer.select_installed_target(profile, final)
                for version in ("v2.0.1", "2.0.0-stage3-trial3", "2.0.0-stage3-trial2-diag13"):
                    with self.assertRaises(ValueError):
                        installer.select_installed_target(installer.ANDROID, version)

    def test_refuses_downgrades_unreadable_or_unknown_paired_family_before_mutation(self):
        self.stage3_source("2.0.0-stage3-rc20")
        cases = ((installer.STOCK, "v2.0.0-stage3-rc6"),
                 (installer.ANDROID, "v2.0.0-stage3-rc21"),
                 (installer.ANDROID, "v2.0.0"),
                 (installer.ANDROID, "2.0.0-stage3"),
                 (installer.ANDROID, "v2.0.0-recorder-msc3"),
                 (installer.ANDROID, None))
        for profile, version in cases:
            with self.subTest(version=version, profile=profile), patch.object(installer, "pair") as pair:
                self.paired(version)
                self.target = profile
                self.run_wizard()
                pair.assert_not_called()
        self.assertEqual(self.error.call_count, len(cases))
        self.assertEqual(self.commands, [])
        self.confirm.assert_not_called()

    def test_stops_before_upload_when_another_board_takes_the_port(self):
        self.paired("v2.0.0-stage3-rc6")
        self.after_build = lambda: setattr(self.port, "serial_number", "badcafe12345")
        with patch.object(installer, "pair", return_value=TOKEN):
            self.run_wizard()
        self.assertEqual(len(self.commands), 1)
        self.assertNotIn("upload", self.commands[0])

    def test_unrecognized_existing_board_cannot_be_flashed_as_new(self):
        self.target = installer.STOCK
        self.blank.return_value = False
        self.run_wizard()
        self.blank.assert_called_once_with(PORT)
        self.assertEqual(self.commands, [])

    def test_explicit_nonblank_first_provisioning_is_scoped_to_serial_and_target(self):
        self.target = installer.STOCK
        self.blank.return_value = False
        self.confirm.return_value = False
        self.run_wizard(replace=True)
        self.assertEqual(self.commands, [])
        self.confirm.return_value = True
        self.run_wizard(replace=True)
        self.assertIn(SERIAL, self.confirm.call_args.args[1])
        self.assertIn("pala_note_2", self.confirm.call_args.args[1])
        self.assertIn("neprázdna", self.confirm.call_args.args[1])
        self.assertEqual(len(self.commands), 2)
        self.assertEqual(self.commands[-1][-4:], ["-t", "upload", "--upload-port", PORT])
        self.commands.clear()
        self.target = installer.ANDROID
        self.paired("v2.0.0-stage3-rc6")
        self.run_wizard(replace=True)
        self.assertFalse(self.commands)

    def test_two_windows_cannot_overwrite_the_same_build(self):
        self.paired("v2.0.0-stage3-rc6")
        with sqlite3.connect(self.state / "installer.lock.sqlite") as held:
            held.execute("BEGIN IMMEDIATE")
            with patch.object(installer, "pair") as pair:
                self.run_wizard()
                pair.assert_not_called()
        held.close()
        self.assertEqual(self.commands, [])

    def test_fresh_build_then_upload_activates_only_its_exact_credential(self):
        def cert(state, host, stem, san):
            for name in ("cert.pem", "key.pem"):
                (state / (stem + name)).write_text("fixture")

        def health(*args):
            if self.commands and "upload" in self.commands[-1]:
                version = installer.build_version(installer.ROOT, "pala_note_stage3")
                return {"ok": True, "transport": "USB", "device": {"firmware": version}}
            raise UsbSyncError("No matching running firmware")
        self.health.side_effect = health
        config = self.state / "config.json"
        with patch("pair.certificate", cert), patch("pair.ipv4_interfaces", return_value=[]), \
                patch("pair.network_for_address", return_value="192.168.10.0/24"):
            self.run_wizard(upload=False)
            staged = json.loads(config.read_text())
            self.assertNotIn(SERIAL, staged["device_tokens"])
            pending = staged["installer_pending"][SERIAL]
            with self.assertRaises(ValueError):
                installer.activate_installer_pair(self.state, SERIAL, pending["target"], "wrong")
            self.run_wizard()
        self.assertEqual(len(self.commands), 3)
        self.assertEqual(self.blank.call_count, 2)
        active = json.loads(config.read_text())
        self.assertEqual(active["device_tokens"][SERIAL], pending["token"])
        self.assertNotIn(SERIAL, active["installer_pending"])

    def test_replacement_does_not_activate_a_token_rejected_by_existing_nvs(self):
        def cert(state, host, stem, san):
            for name in ("cert.pem", "key.pem"):
                (state / (stem + name)).write_text("fixture")

        self.blank.return_value = False
        self.health.side_effect = UsbSyncError("Previous Bridge retained in NVS")
        with patch("pair.certificate", cert), patch("pair.ipv4_interfaces", return_value=[]), \
                patch("pair.network_for_address", return_value="192.168.10.0/24"):
            self.run_wizard(replace=True)
        self.assertIn("upload", self.commands[-1])
        config = json.loads((self.state / "config.json").read_text())
        self.assertNotIn(SERIAL, config["device_tokens"])
        self.assertIn(SERIAL, config["installer_pending"])
        self.assertIn("nepotvrdil", self.wizard.messages.get())

    def test_authenticated_old_images_after_upload_do_not_activate_the_pair(self):
        def cert(state, host, stem, san):
            for name in ("cert.pem", "key.pem"):
                (state / (stem + name)).write_text("fixture")

        versions = iter(("v2.0.0-rc93", "v2.0.0-stage3-rc5") * 2)
        def health(*args):
            if self.commands and "upload" in self.commands[-1]:
                return {"ok": True, "transport": "USB", "device": {"firmware": next(versions)}}
            raise UsbSyncError("Not flashed yet")
        self.health.side_effect = health
        self.blank.return_value = False
        with patch("pair.certificate", cert), patch("pair.ipv4_interfaces", return_value=[]), \
                patch("pair.network_for_address", return_value="192.168.10.0/24"):
            self.run_wizard(replace=True)
        self.assertIn("upload", self.commands[-1])
        config = json.loads((self.state / "config.json").read_text())
        self.assertNotIn(SERIAL, config["device_tokens"])
        self.assertIn(SERIAL, config["installer_pending"])
        self.assertEqual(list(versions), [])
        self.assertNotIn("Firmvér nahratý.", self.wizard.messages.get())

    def test_blank_check_uses_only_verify_flash_and_an_erased_image(self):
        script = self.state / "platformio/packages/tool-esptoolpy/esptool.py"
        script.parent.mkdir(parents=True)
        script.touch()
        def verify(command, **kwargs):
            self.assertEqual(command[-5:-1], ["verify_flash", "--diff", "no", "0x0"])
            self.assertEqual(Path(command[-1]).read_bytes(), b"\xff" * (8 * 1024 * 1024))
            return SimpleNamespace(returncode=1, stdout=b"verify FAILED (digest mismatch)", stderr=b"")
        with patch.object(installer.subprocess, "run", side_effect=verify):
            self.assertFalse(self.real_blank(PORT))
        with patch.object(installer.subprocess, "run", return_value=SimpleNamespace(
                returncode=1, stdout=b"", stderr=b"connection timeout")), self.assertRaises(ValueError):
            self.real_blank(PORT)
