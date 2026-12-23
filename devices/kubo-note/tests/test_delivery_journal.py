"""Exercise the paired diagnostic reader and advisory Bridge reporting without user data."""
import asyncio
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mac-bridge"))
import usb_sync
from bluetooth_sync import BleLink
from test_bluetooth_sync import GattPeer
from test_usb_sync import FakePala, PREFIX, TOKEN


class JournalNote(FakePala):
    def __init__(self, rows):
        super().__init__()
        self.rows = iter(rows)
        self.cursors = []

    def write(self, frame):
        if frame.startswith(PREFIX + b"JOURNAL "):
            self.cursors.append(int(frame.split()[-1]))
            self.reply(next(self.rows, "JOURNAL-END"))
            return len(frame)
        return super().write(frame)


class JournalTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_only_usb_and_encrypted_bluetooth_have_identical_results(self):
        async def read(ble):
            note = JournalNote(["JOURNAL-ROW 10 1800000000 42 wifi delivery account_unavailable",
                                "JOURNAL-ROW 9 0 0 ble home saved"])

            def exchange(frame):
                note.write(frame)
                note.read_until()
                return note.read_until()

            link = note
            if ble:
                peer = GattPeer(TOKEN, bytes(range(16)), command=exchange)
                link = BleLink(peer, asyncio.get_running_loop())
                await link.initialize(TOKEN)
            rows = await asyncio.to_thread(usb_sync.read_delivery_journal, link, TOKEN)
            self.assertEqual(note.cursors, [0, 10, 9])
            self.assertEqual([call for call, _ in note.calls], ["HELLO", "AUTH", "CLOSE"])
            self.assertEqual(rows[0]["reason"], "account_unavailable")
            self.assertIsNone(rows[1]["utc"])
            self.assertIsNone(rows[1]["note"])
            return rows

        self.assertEqual(await read(False), await read(True))

    def test_reader_rejects_untrusted_values_and_repeated_cursor_before_printing(self):
        row = "JOURNAL-ROW 2 0 42 usb transcript saved"
        for damaged in (row.replace("saved", "private"), row.replace("usb", "secret"),
                        row.replace("transcript", "private"), row.replace("42", "4294967295"), row):
            note = JournalNote([row, damaged])
            with self.assertRaisesRegex(usb_sync.UsbSyncError, "^Invalid Note diagnostic entry"):
                usb_sync.read_delivery_journal(note, TOKEN)
            self.assertEqual(note.calls[-1][0], "CLOSE")

    def test_usb_journal_reopens_after_delivery_without_repeating_the_read(self):
        # A recorder returning to Home can be silent past the normal retry.
        for visible_at, succeeds in ((3.93, True), (6.0, False)):
            with self.subTest(visible_at=visible_at):
                note = JournalNote(["JOURNAL-ROW 2 0 42 usb delivery delivered"])
                link = usb_sync.BufferedSerial(note)
                now = 0.0

                def delayed_read(terminator, limit):
                    nonlocal now
                    now += 0.01
                    return b"" if now < visible_at else note.read_until(terminator, limit)

                with patch.object(link, "read_until", delayed_read), patch.object(
                        usb_sync, "time", SimpleNamespace(monotonic=lambda: now)):
                    if succeeds:
                        rows = usb_sync.read_delivery_journal(link, TOKEN)
                        self.assertEqual([(r["note"], r["reason"]) for r in rows], [(42, "delivered")])
                    else:
                        with self.assertRaises(usb_sync.UsbReplyTimeout):
                            usb_sync.read_delivery_journal(link, TOKEN)
                commands = [verb for verb, _ in note.calls]
                self.assertEqual(commands, ["HELLO", "HELLO"] + (["AUTH", "CLOSE"] if succeeds else []))
                self.assertEqual(note.cursors, [0, 2] if succeeds else [])

    def test_unwatched_usb_journal_does_not_retry_a_rejected_auth(self):
        class RejectedNote(JournalNote):
            def write(self, frame):
                size = super().write(frame)
                if frame.startswith(PREFIX + b"AUTH "):
                    self.reply("ERROR AUTH")
                return size

        note = RejectedNote([])
        link = usb_sync.BufferedSerial(note)
        with patch.object(link, "read_until", note.read_until):
            with self.assertRaises(usb_sync.UsbSyncError):
                usb_sync.read_delivery_journal(link, TOKEN)
        self.assertEqual([verb for verb, _ in note.calls], ["HELLO", "AUTH"])
        self.assertEqual(note.cursors, [])

    def test_lost_usb_row_reuses_the_cursor_and_discards_only_its_late_duplicate(self):
        row = lambda seq: f"JOURNAL-ROW {seq} 0 42 ble delivery account_unavailable".split()
        replies = iter([row(4), usb_sync.UsbReplyTimeout("late"), row(3), row(3), row(2), ["JOURNAL-END"]])
        cursors = []

        def exchange(_port, command, **options):
            if command == "CLOSE":
                return ["OK"]
            cursors.append(command)
            while True:
                result = next(replies)
                if isinstance(result, Exception):
                    raise result
                accept = options.get("accept_reply")
                if not accept or accept(result):
                    return result

        with patch.object(usb_sync, "_paired_session"), patch.object(usb_sync, "_exchange", side_effect=exchange):
            rows = usb_sync.read_delivery_journal(usb_sync.BufferedSerial(None), TOKEN)
        self.assertEqual([item["sequence"] for item in rows], [4, 3, 2])
        self.assertEqual(cursors, ["JOURNAL 0", "JOURNAL 4", "JOURNAL 4", "JOURNAL 3", "JOURNAL 2"])

    def test_journal_retries_are_bounded_and_do_not_repeat_ble_commands(self):
        for link, count in ((usb_sync.BufferedSerial(None), 3), (object(), 1)):
            with self.subTest(count=count), patch.object(usb_sync, "_paired_session"), \
                    patch.object(usb_sync, "_expect_ok"), \
                    patch.object(usb_sync, "_exchange", side_effect=usb_sync.UsbReplyTimeout("lost")) as exchange:
                with self.assertRaises(usb_sync.UsbReplyTimeout):
                    usb_sync.read_delivery_journal(link, TOKEN)
                self.assertEqual(exchange.call_count, count)

    def test_one_read_is_bounded_even_if_a_peer_keeps_returning_rows(self):
        note = JournalNote(f"JOURNAL-ROW {seq} 0 42 wifi delivery retry" for seq in range(100, 0, -1))
        self.assertEqual(len(usb_sync.read_delivery_journal(note, TOKEN)), 32)
        self.assertEqual(len(note.cursors), 32)

    def test_defer_allows_fixed_reasons_only_and_handles_older_note(self):
        link = SimpleNamespace(recorder_owner=True)
        unsupported = usb_sync.UsbSyncError("Kubo Note reported COMMAND.",
                                             diagnostic=usb_sync.UsbFailure("firmware", FirmwareCode="COMMAND"))
        with patch.object(usb_sync, "_expect_ok", side_effect=[None, unsupported]) as send:
            usb_sync._report_deferred(link, 42, "private service reply")
            usb_sync._report_deferred(link, 42, "processing_disabled")
            usb_sync._report_deferred(link, 42, "receipt_pending")
        self.assertEqual([call.args[1] for call in send.call_args_list],
                         ["WORK-DEFER 42 destination_unavailable", "WORK-DEFER 42 processing_disabled"])
