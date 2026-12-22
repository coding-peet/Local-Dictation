"""Exercise the production link adapters with independent peers and synthetic Workspace rows."""
import asyncio
from datetime import datetime, timezone
import http.client
import io
import json
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))

from bluetooth_sync import BleLink
from bridge import Handler
from bridge_discovery import BridgeServer, bridge_name, make_tls_context
from test_bluetooth_sync import GattPeer
import test_discovery
from test_usb_sync import PREFIX, TOKEN
from test_workspace_refresh_parity import PairedWorkspaceNote
import usb_sync
from usb_sync import BufferedSerial, sync_requested_workspace
from provider_task_views import TaskViewSnapshot, ViewItem
from workspace_calendar_feed import WORKSPACE_REFRESH_HEADER, WorkspaceCalendarFeed
from workspace_sync import PairedWorkspaceSnapshot

NOTE = "fixture-note"


class SerialPeer(PairedWorkspaceNote):
    @property
    def in_waiting(self):
        return len(self.outbox.getbuffer()) - self.outbox.tell()

    def read(self, size):
        return self.outbox.read(min(size, 17))


class RestartedHandshakePeer(SerialPeer):
    def __init__(self, faults):
        super().__init__()
        self.faults = iter(faults)

    def write(self, frame):
        if frame.startswith(PREFIX + b"AUTH "):
            fault = next(self.faults, None)
            if fault:
                self.assert_frame(frame)
                self.calls.append(("AUTH", []))
                if fault == "expired":
                    self.reply("ERROR AUTH")
                else:
                    self.outbox = io.BytesIO()
                return len(frame)
        return super().write(frame)


class InterruptedSerialPeer(SerialPeer):
    def __init__(self, fault):
        super().__init__()
        self.fault = fault
        self.lost = False
        self.deferred = b""

    def write(self, frame):
        if frame == b"\n":
            return len(frame)
        if frame.startswith(PREFIX + b"WORKSPACE-BEGIN "):
            self.received.clear()
        if frame.startswith(PREFIX + b"WORKSPACE-PUT 96 ") and (not self.lost or self.fault == "persistent"):
            self.lost = True
            if self.fault == "late-ack":
                super().write(frame)
                self.deferred = PREFIX + b"OK\n"
            elif self.fault == "torn-chunk":
                self.deferred = PREFIX + b"ERROR SAVE\n"
            elif self.fault == "superseded":
                self.request += 2
            self.outbox = io.BytesIO()
            return len(frame)
        written = super().write(frame)
        if self.deferred and frame.startswith(PREFIX + b"WORKSPACE-REQUEST\n"):
            self.outbox = io.BytesIO(self.deferred + self.outbox.getvalue())
            self.deferred = b""
        return written


class TornLinePeer(SerialPeer):
    """Keep the Note's partial USB input and queued replies across host writes."""

    def __init__(self, short_write):
        super().__init__()
        self.short_write = short_write
        self.pending = b""
        self.active = False

    def reply(self, text):
        unread = self.outbox.read()
        super().reply(text)
        self.outbox = io.BytesIO(unread + self.outbox.getvalue())

    def write(self, data):
        if data.startswith(PREFIX + b"WORKSPACE-PUT 96 "):
            # Even a truncated PUT can produce a late OK once the LF arrives.
            self.pending = data[:-3]
            return len(self.pending) if self.short_write else len(data)
        frame, self.pending = self.pending + data, b""
        if PREFIX in frame[len(PREFIX):]:
            self.reply("ERROR SAVE")  # CLOSE was swallowed by the incomplete PUT.
        elif frame.startswith(PREFIX + b"HELLO ") and self.active:
            self.reply("ERROR BUSY")
        else:
            if frame.startswith(PREFIX + b"WORKSPACE-BEGIN "):
                self.received.clear()
            super().write(frame)
            if frame.startswith(PREFIX + b"AUTH "):
                self.active = True
            elif frame == PREFIX + b"CLOSE\n":
                self.active = False
        return len(data)


class WorkspaceLinkTests(unittest.TestCase):
    def test_watched_usb_recovers_an_expired_challenge_before_clock_only_once(self):
        for failures in (1, 2):
            with self.subTest(failures=failures):
                note = RestartedHandshakePeer(["expired"] * failures)
                link = BufferedSerial(note)
                link.watched = True
                if failures == 1:
                    # The legacy fixture declines CLOCK. It must still be sent once.
                    self.assertFalse(usb_sync.transfer_paired_clock(link, (TOKEN,)))
                else:
                    with self.assertRaisesRegex(usb_sync.UsbSyncError, "reported AUTH"):
                        usb_sync.transfer_paired_clock(link, (TOKEN,))
                commands = [verb for verb, _ in note.calls]
                self.assertEqual(commands, ["HELLO", "AUTH"] * 2 + (["CLOCK", "CLOSE"] if failures == 1 else []))
                self.assertEqual(len({args[0] for verb, args in note.calls if verb == "HELLO"}), 2)

    def test_usb_manual_refresh_renegotiates_once_after_a_lost_or_expired_auth(self):
        for fault in ("expired", "lost-ack"):
            with self.subTest(fault=fault):
                note = RestartedHandshakePeer([fault])
                ticks = iter(step / 200 for step in range(10000))
                with patch("usb_sync.time.monotonic", side_effect=ticks.__next__):
                    self.assertTrue(usb_sync.manual_home_request(BufferedSerial(note), TOKEN))
                hellos = [args[0] for verb, args in note.calls if verb == "HELLO"]
                self.assertEqual(len(set(hellos)), 2)
                self.assertEqual([verb for verb, _ in note.calls].count("HOME-REQUEST"), 1)

    def test_only_manual_usb_waits_for_the_late_post_refresh_challenge(self):
        # The bench first answered 3.93 s after CLOSE. Keep the shorter
        # deadline for other polls sharing the transport lock with BLE.
        for manual, visible_at, succeeds in ((True, 3.93, True), (False, 3.93, False), (True, 6, False)):
            with self.subTest(manual=manual, visible_at=visible_at):
                note = SerialPeer()
                link = BufferedSerial(note)
                link.watched = True
                read = link.read_until
                now = 0.0

                def delayed_read(terminator, limit):
                    nonlocal now
                    if now < visible_at:
                        now += 0.05
                        return b""
                    return read(terminator, limit)

                def clock():
                    nonlocal now
                    now += 0.0001
                    return now

                with patch.object(link, "read_until", delayed_read), patch("usb_sync.time.monotonic", clock):
                    if succeeds:
                        self.assertTrue(usb_sync.manual_home_request(link, TOKEN))
                    else:
                        with self.assertRaises(usb_sync.UsbReplyTimeout):
                            usb_sync._paired_session(link, (TOKEN,), manual_refresh=manual)
                verbs = [verb for verb, _ in note.calls]
                self.assertEqual(verbs.count("HELLO"), 2)
                self.assertEqual(verbs.count("AUTH"), int(succeeds))
                self.assertEqual(verbs.count("HOME-REQUEST"), int(succeeds))

    def test_usb_manual_refresh_does_not_retry_an_unverified_challenge(self):
        note = SerialPeer()
        ticks = iter(step / 200 for step in range(10000))
        with patch("usb_sync.time.monotonic", side_effect=ticks.__next__):
            with self.assertRaisesRegex(usb_sync.UsbSyncError, "not paired"):
                usb_sync.manual_home_request(BufferedSerial(note), "different-pairing-token")
        self.assertEqual([verb for verb, _ in note.calls], ["HELLO"])

    def test_usb_manual_refresh_stops_after_a_second_auth_failure(self):
        note = RestartedHandshakePeer(["expired", "expired"])
        with self.assertRaises(usb_sync.UsbSyncError):
            usb_sync.manual_home_request(BufferedSerial(note), TOKEN)
        self.assertEqual([verb for verb, _ in note.calls], ["HELLO", "AUTH", "HELLO", "AUTH"])

    def test_usb_recovers_the_same_refresh_when_a_workspace_block_has_no_ack(self):
        payload = json.dumps({
            "status": "online",
            "rows": [{"title": "Fresh agenda item", "start": "2026-12-10"}],
            "saved": {"rows": [{"title": "Fresh saved item"} for _ in range(10)]},
        }).encode()
        expect_ok = usb_sync._expect_ok

        def short_put_timeout(port, command, **options):
            if command.startswith("WORKSPACE-PUT "):
                options["reply_timeout"] = .01
            return expect_ok(port, command, **options)

        for fault in ("lost-chunk", "late-ack", "torn-chunk", "superseded", "persistent"):
            with self.subTest(fault=fault), patch.object(usb_sync, "_expect_ok", short_put_timeout):
                source_calls = []
                note = InterruptedSerialPeer(fault)

                def read():
                    source_calls.append(True)
                    return payload

                if fault in ("superseded", "persistent"):
                    with self.assertRaises(usb_sync.UsbReplyTimeout):
                        sync_requested_workspace(BufferedSerial(note), TOKEN, read)
                    self.assertIsNone(note.saved)
                else:
                    self.assertEqual(sync_requested_workspace(BufferedSerial(note), TOKEN, read), "online")
                    self.assertEqual(note.saved, payload)
                self.assertEqual(len(source_calls), 1)
                begins = [args for verb, args in note.calls if verb == "WORKSPACE-BEGIN"]
                self.assertEqual(len(begins), 1 if fault == "superseded" else 2)
                self.assertTrue(all(begin == begins[0] for begin in begins))
                commits = [args for verb, args in note.calls if verb == "WORKSPACE-COMMIT"]
                self.assertEqual(len(commits), int(fault not in ("superseded", "persistent")))

    def test_usb_closes_after_the_last_torn_put_before_the_next_hello(self):
        for short_write in (False, True):
            ticks = iter(step / 200 for step in range(10000))
            with self.subTest(short_write=short_write), patch("usb_sync.time.monotonic", side_effect=ticks.__next__):
                note = TornLinePeer(short_write)
                link = BufferedSerial(note)
                with self.assertRaises(usb_sync.UsbSyncError) as caught:
                    sync_requested_workspace(link, TOKEN, lambda: b"x" * 256)
                self.assertEqual(caught.exception.diagnostic.Category, "short-write" if short_write else "timeout")
                self.assertIsNone(note.saved)
                self.assertTrue(usb_sync.manual_home_request(link, TOKEN))
                commands = [verb for verb, _ in note.calls]
                self.assertEqual(commands.count("WORKSPACE-BEGIN"), 1 if short_write else 2)
                self.assertNotIn("WORKSPACE-COMMIT", commands)
                first_close = commands.index("CLOSE")
                self.assertEqual(commands[first_close - 1:first_close + 2], ["WORKSPACE-REQUEST", "CLOSE", "HELLO"])
                self.assertFalse(note.active or link.buffer or note.in_waiting)

    def test_late_put_ack_cannot_authorize_a_restart_without_a_signed_request(self):
        class MissingReply(TornLinePeer):
            def write(self, data):
                if self.received and data == PREFIX + b"WORKSPACE-REQUEST\n":
                    return len(data)  # Leave only the preceding OK in the receive queue.
                return super().write(data)

        ticks = iter(step / 200 for step in range(10000))
        note = MissingReply(short_write=False)
        with patch("usb_sync.time.monotonic", side_effect=ticks.__next__), self.assertRaises(usb_sync.UsbReplyTimeout):
            sync_requested_workspace(BufferedSerial(note), TOKEN, lambda: b"x" * 256)
        self.assertEqual(sum(verb == "WORKSPACE-BEGIN" for verb, _ in note.calls), 1)
        self.assertFalse(note.active)
        self.assertIsNone(note.saved)

    def test_non_usb_timeout_never_sends_serial_recovery_bytes(self):
        note = InterruptedSerialPeer("lost-chunk")
        note.write_chunk = 96
        ticks = iter(step / 200 for step in range(10000))
        with patch("usb_sync.time.monotonic", side_effect=ticks.__next__), patch.object(
                note, "write", wraps=note.write) as write, self.assertRaises(usb_sync.UsbReplyTimeout):
            sync_requested_workspace(note, TOKEN, lambda: b"x" * 256)
        self.assertNotIn(b"\n", [call.args[0] for call in write.call_args_list])
        self.assertEqual(sum(verb == "WORKSPACE-BEGIN" for verb, _ in note.calls), 1)
        self.assertIsNone(note.saved)

    def usb(self, source, receipt):
        note = SerialPeer(receipt_status=receipt)
        self.assertEqual(sync_requested_workspace(BufferedSerial(note), TOKEN, lambda: source.read(NOTE)), receipt)
        return self.received(note, receipt)

    def received(self, note, receipt):
        self.assertEqual(note.generation, "17")
        if receipt == "online":
            self.assertEqual(note.saved, bytes(note.received))
        else:
            self.assertIsNone(note.saved)
        return json.loads(note.received)

    def ble(self, source, receipt):
        async def run():
            note = PairedWorkspaceNote(receipt_status=receipt)

            def exchange(frame):
                note.write(frame)
                note.read_until()  # The device emits an unrelated log line before its response.
                return note.read_until()

            peer = GattPeer(TOKEN, bytes(range(16)), mtu=23, command=exchange)
            link = BleLink(peer, asyncio.get_running_loop())
            await link.initialize(TOKEN)
            self.assertEqual(await asyncio.to_thread(sync_requested_workspace, link, TOKEN, lambda: source.read(NOTE)),
                             receipt)
            self.assertTrue(all(len(fragment) <= 20 for fragment in peer.chunks))
            return self.received(note, receipt)

        return asyncio.run(run())

    def wifi(self, source, receipt):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder)
            config = test_discovery.DiscoveryTests.pair(state, "fixture-note")
            profile = SimpleNamespace(config=config, state=state, workspace_calendar=source)
            tls = make_tls_context(state, config, legacy=False)
            trust = ssl.create_default_context(cafile=str(state / "discovery-cert.pem"))
            with BridgeServer(("127.0.0.1", 0), Handler, profile, tls) as server:
                server.timeout = 5
                worker = threading.Thread(target=server.handle_request)
                worker.start()
                try:
                    with socket.create_connection(server.server_address, timeout=10) as raw:
                        with trust.wrap_socket(raw, server_hostname=bridge_name(config)) as conn:
                            token = config["device_tokens"]["fixture-note"]
                            conn.sendall((f"GET /pala/workspace-calendar?v=2 HTTP/1.1\r\n"
                                          f"Host: {bridge_name(config)}\r\nAuthorization: Bearer {token}\r\n"
                                          f"{WORKSPACE_REFRESH_HEADER}: 1\r\nConnection: close\r\n\r\n").encode())
                            with http.client.HTTPResponse(conn) as reply:
                                reply.begin()
                                self.assertEqual(reply.status, 200)
                                return json.load(reply)
                finally:
                    worker.join(timeout=5)

    def test_usb_first_manual_request_overlapping_a_background_read(self):
        self.check_availability(self.usb)

    def test_ble_first_manual_request_overlapping_a_background_read(self):
        self.check_availability(self.ble)

    def test_wifi_first_manual_request_overlapping_a_background_read(self):
        self.check_availability(self.wifi)

    def check_availability(self, adapter):
        for available in (True, False):
            with self.subTest(available=available):
                self.check_overlap(adapter, available)

    def check_overlap(self, adapter, available):
        started, release = threading.Event(), threading.Event()
        days = []
        now = datetime.now(timezone.utc)
        rows = tuple(ViewItem("list", "Notes", str(i), f"Saved item {i}", now.date(), False) for i in range(14))

        def read(views, selection):
            days.append(selection.calendar_start)
            started.set()
            if len(days) == 1 and release.wait(30):
                return TaskViewSnapshot("online", now, rows, rows[:1], saved_list_title="Notes")
            return TaskViewSnapshot("unavailable")

        source = PairedWorkspaceSnapshot(Path("unused"), {"workspace_calendar": {"note_id": NOTE}})
        feed = WorkspaceCalendarFeed(NOTE, "list", SimpleNamespace(account_id=lambda: "account", refresh=read), "UTC")
        timeout = 1 if available else .05
        with patch("workspace_sync.configured_calendar_feed", return_value=feed), \
                patch("workspace_calendar_feed.WORKSPACE_REFRESH_SECONDS", timeout), \
                patch("workspace_sync.WORKSPACE_REFRESH_SECONDS", timeout):
            self.assertEqual(source.payload_for(NOTE), {"status": "unavailable"})
            self.assertTrue(started.wait(2))
            pending = feed._reading
            wait = pending.wait

            def manual_wait(seconds):
                if available:
                    release.set()
                return wait(seconds)

            try:
                with patch.object(pending, "wait", manual_wait):
                    payload = adapter(source, "online" if available else "offline")
                if available:
                    self.assertEqual(payload.get("status"), "online")
                    self.assertEqual([row["title"] for row in payload["rows"]], ["Saved item 0"])
                    self.assertEqual([row["title"] for row in payload["saved"]["rows"]],
                                     [f"Saved item {i}" for i in range(14)])
                else:
                    self.assertEqual(payload, {"status": "unavailable"})
                self.assertEqual(days, [now.date()])
            finally:
                release.set()
                self.assertTrue(wait(2))
