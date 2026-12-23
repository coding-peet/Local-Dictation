import json
import os
from pathlib import Path
import socketserver
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
import bridge


class BridgeBindingTests(unittest.TestCase):
    def test_listener_binds_without_waiting_for_reverse_dns(self):
        server = object.__new__(bridge.BridgeServer)
        server.server_address = ("192.0.2.1", 0)

        def bind(listener):
            listener.server_address = ("192.0.2.1", 8443)

        with patch.object(socketserver.TCPServer, "server_bind", autospec=True, side_effect=bind) as tcp_bind, \
                patch("socket.getfqdn", return_value="lookup.invalid") as reverse_dns:
            server.server_bind()
        tcp_bind.assert_called_once_with(server)
        reverse_dns.assert_not_called()
        self.assertEqual((server.server_name, server.server_port), ("192.0.2.1", 8443))


@unittest.skipUnless(os.name == "nt", "Windows Bridge profile lock")
class BridgeRuntimeTests(unittest.TestCase):
    def test_status_transitions_survive_a_brief_windows_reader(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(bridge, "STATE", Path(directory)):
            path = bridge.STATE / "bridge-runtime.json"
            path.write_text('{"State": "previous"}', encoding="utf-8")
            replace = os.replace
            blocked = []

            def contend_once(source, target):
                state = json.loads(source.read_text(encoding="utf-8"))["State"]
                if state not in blocked:
                    blocked.append(state)
                    # A real Windows reader holds the old file only for the first attempt.
                    with path.open("rb"):
                        return replace(source, target)
                return replace(source, target)

            def fake_server(config, stop, report):
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["State"], "starting")
                report("running", listeners=["192.0.2.1"])
                state = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(state["State"], "running")
                self.assertEqual(state["Listeners"], ["192.0.2.1"])

            with patch.object(bridge, "serve_configured_bridge", fake_server), patch("os.replace", contend_once):
                bridge.run_bridge({}, None)
            self.assertEqual(blocked, ["starting", "running", "stopped"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["State"], "stopped")
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_persistent_reader_preserves_prior_status_and_does_not_prevent_shutdown(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(bridge, "STATE", Path(directory)):
            path = bridge.STATE / "bridge-runtime.json"
            path.write_text('{"State": "previous"}', encoding="utf-8")
            with path.open("rb"), patch.object(bridge, "serve_configured_bridge") as serve:
                bridge.run_bridge({}, None)
                serve.assert_called_once()
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["State"], "previous")
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_crash_leaves_stale_status_but_releases_the_profile_lock(self):
        # The Windows environment launcher may have a different PID. Match
        # the managed owner so stale running status cannot qualify a restart.
        program = """
import os
import sys
from pathlib import Path
import bridge

bridge.STATE = Path(sys.argv[1])
def fake_server(config, stop, report):
    report("running")
    if sys.argv[2] == "first":
        os._exit(22)
bridge.serve_configured_bridge = fake_server
bridge.run_bridge({}, None)
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bridge-runtime.json"
            for owner, code, expected in (("first", 22, "running"), ("second", 0, "stopped")):
                env = {**os.environ, "PYTHONPATH": str(Path(bridge.__file__).parent),
                       "PALA_BRIDGE_MANAGED_OWNER": owner}
                child = subprocess.run([sys.executable, "-B", "-c", program, directory, owner],
                                       env=env, input=b"", capture_output=True, timeout=8)
                self.assertEqual(child.returncode, code)
                state = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual((state["Owner"], state["State"]), (owner, expected))

    def test_managed_status_and_single_instance_until_control_pipe_closes(self):
        program = """
import sys
from pathlib import Path
import bridge

bridge.STATE = Path(sys.argv[1])
stop = bridge.managed_stop_event(sys.stdin.buffer)
def fake_server(config, stop, report):
    report("running")
    stop.wait(15)
bridge.serve_configured_bridge = fake_server
bridge.run_bridge({}, stop)
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bridge-runtime.json"
            args = [sys.executable, "-B", "-c", program, directory]
            env = {**os.environ, "PYTHONPATH": str(Path(bridge.__file__).parent),
                   "PALA_BRIDGE_MANAGED_OWNER": "synthetic-owner"}
            with subprocess.Popen(args, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) as first:
                try:
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline and first.poll() is None:
                        if path.exists():
                            with path.open(encoding="utf-8") as stream:
                                state = json.load(stream)
                            if state["State"] == "running":
                                break
                        time.sleep(0.05)
                    else:
                        self.fail("The managed Bridge did not report running.")
                    self.assertEqual(state["Owner"], "synthetic-owner")
                    self.assertEqual(state["Listeners"], [])
                    rival = subprocess.run(args, env=env, input=b"", capture_output=True, timeout=8)
                    self.assertNotEqual(rival.returncode, 0)
                    self.assertIn(b"already running", rival.stderr)
                finally:
                    first.communicate(input=b"", timeout=12)
                self.assertEqual(first.returncode, 0)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["State"], "stopped")
            restarted = subprocess.run(args, env=env, input=b"", capture_output=True, timeout=8)
            self.assertEqual(restarted.returncode, 0)
