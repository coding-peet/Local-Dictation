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

    def test_one_read_is_bounded_even_if_a_peer_keeps_returning_rows(self):
        note = JournalNote(f"JOURNAL-ROW {seq} 0 42 wifi delivery retry" for seq in range(100, 0, -1))
        self.assertEqual(len(usb_sync.read_delivery_journal(note, TOKEN)), 32)
        self.assertEqual(len(note.cursors), 32)

    def test_defer_allows_fixed_reasons_only_and_handles_older_note(self):
        link = SimpleNamespace(recorder_owner=True)
        unsupported = usb_sync.UsbSyncError("Pala reported COMMAND.",
                                             diagnostic=usb_sync.UsbFailure("firmware", FirmwareCode="COMMAND"))
        with patch.object(usb_sync, "_expect_ok", side_effect=[None, unsupported]) as send:
            usb_sync._report_deferred(link, 42, "private service reply")
            usb_sync._report_deferred(link, 42, "processing_disabled")
            usb_sync._report_deferred(link, 42, "receipt_pending")
        self.assertEqual([call.args[1] for call in send.call_args_list],
                         ["WORK-DEFER 42 destination_unavailable", "WORK-DEFER 42 processing_disabled"])
