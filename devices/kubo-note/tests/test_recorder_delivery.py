import asyncio
import json
from contextlib import contextmanager
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch
from pathlib import Path

BRIDGE = Path(__file__).resolve().parents[1] / "mac-bridge"
sys.path.insert(0, str(BRIDGE))

from bridge import Bridge
from recorder_delivery import plan_digest, settle_task_actions
from test_sync_replay import InterruptedNote, DEVICE
from test_usb_sync import PREFIX, TOKEN, sample_wav
import usb_sync


class RecorderDeliveryTest(unittest.TestCase):
    def test_workspace_scope_allows_audio_outside_the_delivery_pilot(self):
        def queue(_link, command):
            if command == "WORK-NEXT 0":
                return ["WORK", "42", "AUDIO"]
            return ["EMPTY"]

        for binding in ({"note_id": DEVICE, "first_note": 50}, {"note_id": "other-note", "first_note": 1}):
            for link_name in ("usb", "ble"):
                with self.subTest(binding=binding, link=link_name):
                    link = SimpleNamespace(transport=link_name, recorder_intake=True, recorder_owner=True)
                    bridge = Mock(config={"workspace_tasks_delivery": binding}, state=Path("."))
                    stop = threading.Event()
                    with patch("usb_sync._exchange", side_effect=queue), \
                            patch("usb_sync.sync_one", return_value=usb_sync.SyncedNote(42, 48, "processing")) as sync:
                        self.assertEqual(usb_sync._drain_recorder_work(link, TOKEN, bridge, DEVICE, stop, None),
                                         (True, False))
                    self.assertEqual(sync.call_args.kwargs["note"], 42)
                    self.assertIs(sync.call_args.kwargs["intake_segment"], bridge.intake_segment)

    def test_empty_legacy_recorder_audio_gets_a_terminal_receipt(self):
        wav = sample_wav()
        for link_name in ("usb", "ble"):
            with self.subTest(link=link_name):
                link = SimpleNamespace(transport=link_name, recorder_owner=True)
                recognize = Mock(return_value={"text": " "})
                with patch("usb_sync._exchange", return_value=["NOTE", "42", str(len(wav))]), \
                        patch("usb_sync._download_audio", return_value=wav), \
                        patch("usb_sync._expect_ok") as send:
                    result = usb_sync.sync_one(link, (TOKEN,), recognize, note=42, session_open=True)
                self.assertEqual(result, usb_sync.SyncedNote(42, len(wav), "no-speech"))
                self.assertEqual(send.call_args_list, [call(link, "NO-SPEECH")])

    def test_truncated_legacy_wav_cannot_get_a_no_speech_receipt(self):
        link = SimpleNamespace(recorder_owner=True)
        recognize = Mock(return_value={"text": ""})
        wav = sample_wav()
        with patch("usb_sync._exchange", return_value=["NOTE", "42", str(len(wav))]), \
                patch("usb_sync._download_audio", return_value=wav[:-1]), \
                patch("usb_sync._expect_ok") as send:
            with self.assertRaises(usb_sync.RecorderContentError):
                usb_sync.sync_one(link, (TOKEN,), recognize, note=42, session_open=True)
        recognize.assert_not_called()
        send.assert_not_called()

    def test_older_recorder_firmware_keeps_legacy_audio_without_a_terminal_receipt(self):
        link = SimpleNamespace(recorder_owner=True)
        wav = sample_wav()
        unsupported = usb_sync.UsbSyncError("Kubo Note reported PART.",
                                            diagnostic=usb_sync.UsbFailure("firmware", FirmwareCode="PART"))
        with patch("usb_sync._exchange", return_value=["NOTE", "42", str(len(wav))]), \
                patch("usb_sync._download_audio", return_value=wav), \
                patch("usb_sync._expect_ok", side_effect=unsupported):
            with self.assertRaises(usb_sync.RecorderContentError):
                usb_sync.sync_one(link, (TOKEN,), Mock(return_value={"text": ""}), note=42, session_open=True)

    def test_spoken_shopping_normalizes_ham_and_preserves_distinct_variants(self):
        from recorder_delivery import shopping_products
        self.assertEqual(shopping_products(["šunka", "šunku", "ŠUNKA", "údená šunka", "slanina"]),
                         ["šunka", "údená šunka", "slanina"])

    def test_long_caption_uses_configured_model_and_the_entire_note(self):
        from recorder_delivery import note_title
        details = "Dlhý úvod bez predmetu poznámky. Hlavná požiadavka je opraviť názov v zozname."
        with patch("bridge.codex", return_value='{"title":"Oprava názvu poznámky v zozname"}') as model:
            self.assertEqual(note_title(details), "Oprava názvu poznámky v zozname")
            self.assertIn(details, model.call_args.args[0])

    def test_reopened_plan_reuses_ai_caption_from_other_bridge(self):
        from recorder_delivery import prepare_delivery
        api = Mock()
        api.tasklists.return_value.get.return_value.execute.return_value = {"id": "account"}
        cfg = {"processing_mode": "kubo", "google_routes": {"general": {"id": "list", "title": "General"}}}
        body = "Toto je dlhý úvod bez predmetu poznámky. Hlavná požiadavka je opraviť názov v zozname."
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second, \
                patch("recorder_delivery._api") as connect, patch("recorder_delivery._verify_task_list"), \
                patch("recorder_delivery.note_title", return_value="Oprava názvu poznámky v zozname") as caption:
            connect.return_value.__enter__.return_value = api
            with prepare_delivery(Path(first), cfg, "note", 42, None, body, plan="") as plan:
                self.assertEqual(plan.title, caption.return_value)
                saved, digest = plan.plan, plan.digest
            with prepare_delivery(Path(second), cfg, "note", 42, None, body, plan=saved) as resumed:
                self.assertEqual((resumed.title, resumed.digest), (caption.return_value, digest))
                self.assertEqual(resumed.actions[0][1], body)
            caption.assert_called_once_with(body)

    def test_explicit_calendar_reminder_uses_a_frozen_calendar_plan(self):
        from datetime import datetime, timedelta, timezone
        from pala_google import classify_transcript
        from recorder_delivery import prepare_delivery

        text = ("Udalosť do kalendára aj s upozornením na 12. decembra, "
                "7 hodín 10 minút, obsah poznámky skontroluj batérie.")
        captured = datetime.now(timezone.utc).isoformat()
        date = (datetime.now(timezone.utc) + timedelta(days=2)).date()
        start = f"{date}T07:10"
        end = f"{date}T07:40"
        result = json.dumps({"kind": "event", "title": "Skontroluj batérie", "due": start,
                             "end": end, "minutes": 0, "yearless": False,
                             "originalTimeText": "12. decembra, 7 hodín 10 minút"})
        config = {"destination": "google", "calendar": "primary", "processing_mode": "kubo"}
        credentials = Mock(refresh_token="test-calendar-account", account="")
        with tempfile.TemporaryDirectory() as folder, \
                patch("bridge.codex", return_value=result) as model, \
                patch("google_store.google_credentials", return_value=credentials), \
                patch("google_store.verified_calendar", return_value=("fixture@example.test", "fixture@example.test")), \
                patch("google_store.apply_google") as calendar, \
                patch("recorder_delivery._api") as tasks:
            self.assertEqual(classify_transcript(text)[0], "calendar")
            with prepare_delivery(Path(folder), config, DEVICE, 42, captured, text, plan="") as first:
                saved, digest = first.plan, first.digest
                self.assertEqual(first.kind, "calendar")
                self.assertTrue(first.settle("write"))
            with prepare_delivery(Path(folder), config, DEVICE, 42, captured, text, plan=saved) as resumed:
                self.assertEqual(resumed.digest, digest)
                self.assertTrue(resumed.settle("reconcile"))
            model.assert_called_once()
            tasks.assert_not_called()
            self.assertEqual([call.kwargs["write"] for call in calendar.call_args_list], [True, False])
            self.assertEqual([call.args[2]["due"] for call in calendar.call_args_list], [start, start])
            self.assertEqual([call.args[2]["minutes"] for call in calendar.call_args_list], [0, 0])

    def test_home_last_delivery_uses_confirmed_recorder_settlement_once(self):
        from datetime import datetime, timezone
        from pala_google import DeliveryQueue, home_dashboard_payload
        from recorder_delivery import dispatch_work

        received = datetime(2026, 11, 30, 21, 11, tzinfo=timezone.utc).timestamp()
        plan = Mock(digest="abc", plan="V2")
        plan.settle.side_effect = [False, True, True]

        @contextmanager
        def planned(*args, **kwargs):
            yield plan

        request = {"note": 42, "text": "Test note", "mode": "write", "digest": "abc"}
        config = {"processing_mode": "transcribe"}
        with tempfile.TemporaryDirectory() as folder, patch(
                "recorder_delivery.prepare_delivery", new=planned):
            state = Path(folder)
            queue = DeliveryQueue(state)
            def settle(second, mode="write"):
                with patch("pala_google.time.time", return_value=second):
                    return dispatch_work(state, config, "/pala/recorder-apply", DEVICE,
                                         {**request, "mode": mode})["confirmed"]
            self.assertFalse(settle(received - 5))
            self.assertEqual(home_dashboard_payload(state, config, DEVICE, queue=queue), "h2,-1,0,-")
            self.assertTrue(settle(received))
            self.assertTrue(settle(received + 80, "reconcile"))
            self.assertEqual(home_dashboard_payload(state, config, DEVICE, queue=queue),
                             "h2,-1,0,22:11")
            self.assertEqual(home_dashboard_payload(state, config, "another", queue=queue), "h2,-1,0,-")

    def test_other_account_list_or_text_cannot_reuse_a_claim(self):
        def digest(account="account", target="target", text="dictation"):
            return plan_digest("MAC", 1073743000, "2026-11-25T10:00:00Z", text, account, target, "general")
        self.assertEqual(digest(), digest())
        self.assertEqual(len(digest()), 64)
        self.assertNotEqual(digest(), digest(account="different account"))
        self.assertNotEqual(digest(), digest(target="different list"))
        self.assertNotEqual(digest(), digest(text="different text"))

    def test_other_bridge_reads_after_the_first_provider_reply_was_lost(self):
        remote = {}
        writes = []
        actions = [("action", "dictation")]
        def write(key, text):
            writes.append(key)
            remote[key] = text
            raise TimeoutError("reply lost after commit")
        with self.assertRaises(TimeoutError):
            settle_task_actions(actions, "write", write, remote.get)
        self.assertTrue(settle_task_actions(actions, "reconcile", write, remote.get))
        self.assertEqual(writes, ["action"])

    def test_absent_provider_marker_after_uncertain_write_is_pending(self):
        writes = []
        self.assertFalse(settle_task_actions([("action", "dictation")], "reconcile",
                                           lambda k, v: writes.append(k), lambda k: None))
        self.assertEqual(writes, [])


class RecorderNote(InterruptedNote):
    def __init__(self, cut, *, modern=False, record_on_done=False):
        super().__init__(cut)
        self.record_on_done = record_on_done
        self.modern = modern
        self.plans = {}
        self.claimed = {}
        self.delivered = []

    def write(self, raw):
        if self.offline:
            raise OSError("link gone")
        command, *args = raw[len(PREFIX):].decode().strip().split()
        if command == "WORK-PROTOCOL":
            self.reply("WORK2" if self.modern else "WORK1")
        elif command == "WORK-PLAN":
            note = int(args[0])
            if len(args) == 2:
                self.plans.setdefault(note, args[1])
            self.reply("PLAN " + self.plans.get(note, "-"))
        elif command == "WORK-NEXT":
            note = next((n for n in self.queue if n > int(args[0]) and n not in self.delivered), None)
            if note is None:
                self.reply("EMPTY RECHECK")
            else:
                self.reply(f"WORK {note} {'TEXT' if note in self.files else 'AUDIO'}")
        elif command == "WORK-CLAIM":
            note, digest = int(args[0]), args[1]
            assert note in self.files
            if note not in self.claimed:
                self.claimed[note] = digest
                self.reply("CLAIMED")
            else:
                self.reply("RECONCILE" if self.claimed[note] == digest else "CONFLICT")
        elif command == "WORK-DONE":
            note, digest = int(args[0]), args[1]
            assert self.claimed[note] == digest
            if note not in self.delivered:
                self.delivered.append(note)
            if self.cut == "DONE":
                if self.record_on_done:
                    self.queue.append(43)
                    self.offline = True
                self.cut = None
                raise OSError("Note committed delivery but its response was lost")
            self.reply(f"DELIVERED {note}")
        else:
            return super().write(raw)
        return len(raw)


class RecorderWifiTest(unittest.TestCase):
    def test_wifi_apply_is_a_single_attempt_after_the_device_grants_a_write(self):
        source = (BRIDGE.parent / "pala_note/src/app/network.cpp").read_text(encoding="utf8")
        delivery = source.split("static bool deliverRecorderText(", 1)[1].split("int processPendingNotes(", 1)[0]
        self.assertIn("postBackgroundJson(", delivery)
        self.assertNotIn("openAiJsonPost(", delivery)

    def test_accepted_wifi_status_check_cannot_fall_back_to_upload(self):
        network = (BRIDGE.parent / "pala_note/src/app/network.cpp").read_text(encoding="utf8")
        query = network.split('if (status["missing"] != true)', 1)[1].split("File f = SD_MMC.open", 1)[0]
        self.assertIn("if (parts->statusOnly) return false;", query)
        self.assertIn("transfer.statusOnly = previouslyAccepted;", network)
        select = network.split("int processPendingNotes(", 1)[1].split("if (!selected.note) {", 1)[0]
        self.assertIn("if (exactNoteOnly && !selected.note) break;", select)

    def test_wifi_reason_codes_keep_provider_details_private(self):
        from pala_google import DestinationUnavailable
        bridge = Bridge.__new__(Bridge)
        bridge.config = {"processing_mode": "transcribe"}
        with tempfile.TemporaryDirectory() as folder:
            bridge.state = Path(folder)
            def send(route, **fields):
                doc = {"note": 42, "text": "fixture", "reasonCodes": True, **fields}
                return bridge.dispatch("/pala/recorder-" + route, json.dumps(doc).encode(),
                                       "application/json", device=DEVICE)
            self.assertEqual(send("plan")["reason"], "processing_disabled")
            with patch("recorder_delivery.prepare_delivery",
                       side_effect=DestinationUnavailable("private provider details")):
                self.assertEqual(send("plan"), {"confirmed": False, "reason": "destination_unavailable"})
                self.assertEqual(send("plan", reasonCodes=False), {"confirmed": False})
            route = Mock(digest="a" * 64)
            with patch("recorder_delivery.prepare_delivery") as prepare:
                prepare.return_value.__enter__.return_value = route
                self.assertEqual(send("apply", digest="b" * 64)["reason"], "plan_conflict")
                route.settle.assert_not_called()
                route.settle.return_value = False
                self.assertEqual(send("apply", digest=route.digest, mode="reconcile")["reason"],
                                 "receipt_pending")
                route.settle.assert_called_once_with("reconcile")

    def test_home_count_refreshes_after_recorder_receipt_from_another_process(self):
        from pala_google import DeliveryQueue, GeneralTaskCount, home_dashboard_payload
        config = {"processing_mode": "kubo", "google_routes": {"general": {"id": "g", "title": "General"}}}
        def start_inline(*, target, args, **ignored):
            return Mock(start=lambda: target(*args))
        with tempfile.TemporaryDirectory() as folder, patch("pala_google.general_task_count", GeneralTaskCount()), \
                patch("pala_google.threading.Thread", side_effect=start_inline), \
                patch("pala_google.count_open_general_tasks", side_effect=[0, 1]) as read_count:
            # Run the cache worker synchronously without re-entering its lock.
            import threading
            from pala_google import general_task_count
            general_task_count.lock = threading.RLock()
            state = Path(folder)
            def dashboard():
                return home_dashboard_payload(state, config, DEVICE)
            self.assertTrue(dashboard().startswith("h2,0,"))
            DeliveryQueue(state).record_recorder_delivery(DEVICE, 42)
            self.assertTrue(dashboard().startswith("h2,1,"))
            self.assertTrue(dashboard().startswith("h2,1,"))
            self.assertEqual(read_count.call_count, 2)

    def test_manual_home_waits_for_replacement_of_stale_count_worker(self):
        from pala_google import DeliveryQueue, GeneralTaskCount, home_dashboard_payload
        target = {"id": "g", "title": "General"}
        config = {"processing_mode": "kubo", "google_routes": {"general": target}}
        workers = []
        def defer(*, target, args, **ignored):
            return Mock(start=lambda: workers.append(lambda: target(*args)))
        def advance(_seconds):
            if workers:
                workers.pop(0)()
        cache = GeneralTaskCount()
        with tempfile.TemporaryDirectory() as folder, patch("pala_google.general_task_count", cache), \
                patch("pala_google.threading.Thread", side_effect=defer), \
                patch("pala_google.count_open_general_tasks", side_effect=[0, 1]), \
                patch("pala_google.time.sleep", side_effect=advance):
            state = Path(folder)
            self.assertEqual(cache.get(state, target), -1)
            DeliveryQueue(state).record_recorder_delivery(DEVICE, 42)
            value = home_dashboard_payload(state, config, DEVICE, manual=True, wait_for_sources=1)
            self.assertTrue(value.startswith("h2,1,"))
            self.assertFalse(workers)

    def test_modern_wifi_reconciliation_checks_other_bridge_account_and_route(self):
        from recorder_delivery import dispatch_work
        cfg = {"processing_mode": "kubo", "google_routes": {"general": {"id": "list-a", "title": "Test"}}}
        other = {"processing_mode": "kubo", "google_routes": {"general": {"id": "list-b", "title": "Other"}}}
        api = Mock()
        account = api.tasklists.return_value.get.return_value.execute
        account.return_value = {"id": "account-a"}
        doc = {"note": 42, "text": "Bench note", "plan": ""}
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, \
                patch("recorder_delivery._api") as connect, patch("recorder_delivery._verify_task_list"), \
                patch("recorder_delivery.settle_clean_task") as task:
            connect.return_value.__enter__.return_value = api
            task.side_effect = ["written", None, "verified"]
            saved = dispatch_work(Path(a), cfg, "/pala/recorder-plan", DEVICE, doc)
            request = {**doc, **saved}
            def settle(folder, config, mode):
                return dispatch_work(Path(folder), config, "/pala/recorder-apply", DEVICE,
                                     {**request, "mode": mode})["confirmed"]
            self.assertTrue(settle(a, cfg, "write"))
            self.assertFalse(settle(b, cfg, "reconcile"))
            self.assertTrue(settle(b, cfg, "reconcile"))
            self.assertFalse(settle(b, other, "reconcile"))
            account.return_value = {"id": "account-b"}
            self.assertFalse(settle(b, cfg, "reconcile"))
            self.assertEqual([call.args[4] for call in task.call_args_list],
                             ["write", "reconcile", "reconcile"])

    def test_lost_wifi_provider_reply_reconciles_without_another_insert(self):
        delivered = set()
        modes = []
        digest = "c" * 64

        @contextmanager
        def plan(state, config, device, note, captured, text):
            self.assertEqual(device, DEVICE)
            self.assertEqual((note, captured, text), (42, None, "test note"))
            class Route:
                def settle(self, mode):
                    modes.append(mode)
                    if mode == "write":
                        assert not delivered
                        delivered.add(note)
                        raise TimeoutError("provider response lost after writing")
                    return note in delivered
            result = Route()
            result.digest = digest
            yield result

        doc = {"note": 42, "text": "test note"}
        with tempfile.TemporaryDirectory() as folder, patch("recorder_delivery.prepare_delivery", plan):
            root = Path(folder)
            before, after = root / "pc-a", root / "pc-b"
            before.mkdir()
            after.mkdir()
            first, second = Bridge(before, {}), Bridge(after, {})
            def post(bridge, stage, payload, device=DEVICE):
                return bridge.dispatch("/pala/recorder-" + stage, json.dumps(payload).encode(),
                                       "application/json", device=device)
            self.assertEqual(post(first, "plan", doc), {"digest": digest})
            with self.assertRaises(TimeoutError):
                post(first, "apply", {**doc, "digest": digest, "mode": "write"})
            self.assertEqual(post(second, "apply", {**doc, "digest": "d" * 64, "mode": "write"}),
                             {"confirmed": False})
            self.assertEqual(post(second, "apply", {**doc, "digest": digest, "mode": "reconcile"}),
                             {"confirmed": True, "digest": digest})
            with self.assertRaises(ValueError):
                post(second, "apply", {**doc, "digest": digest, "mode": "write"}, None)
        self.assertEqual(modes, ["write", "reconcile"])


class RecorderWorkerTest(unittest.IsolatedAsyncioTestCase):
    async def run_cut(self, transport, cut, state, modern):
        from test_bluetooth_sync import GattPeer, BleLink

        card = RecorderNote(cut, modern=modern, record_on_done=True)
        stop = threading.Event()
        recognized = []
        writes = []
        remote = set()

        def recognize(audio):
            n = int.from_bytes(audio[-2:], "little")
            recognized.append(n)
            return {"text": f"Text from recording {n}"}

        @contextmanager
        def adapter(state, config, device, note, captured, text, *, plan=None):
            self.assertIn(plan, ("", "V2") if modern else (None,))
            assert text == f"Text from recording {note}"
            class Plan:
                plan = "V2"
                digest = plan_digest(device, note, captured, text, "same-account", "same-list", "general", plan)

                def settle(self, mode):
                    if mode == "write":
                        assert note not in remote
                        writes.append(note)
                        remote.add(note)
                        if cut == "PROVIDER" and note == 42:
                            card.queue.append(43)
                            card.offline = True
                            raise OSError("provider committed, bearer disconnected")
                    return note in remote

            yield Plan()

        async def connect(folder):
            card.offline = False
            bridge = Bridge(folder, {"processing_mode": "transcribe"})
            bridge.local_transcription_ready = lambda: True
            bridge.transcribe_local = recognize
            if transport == "USB":
                return await asyncio.to_thread(usb_sync._drain_link, card, TOKEN, bridge, stop, device=DEVICE)

            def exchange(frame):
                card.write(frame)
                card.read_until()
                return card.read_until()
            link = BleLink(GattPeer(TOKEN, b"B" * 16, mtu=247, command=exchange), asyncio.get_running_loop())
            await link.initialize(TOKEN)
            return await asyncio.to_thread(usb_sync.drain_bluetooth_backlog, link, TOKEN, bridge, DEVICE, stop)

        with patch("recorder_delivery.prepare_delivery", adapter):
            with self.assertRaises(OSError):
                await connect(state)
            self.assertEqual(recognized, [42])
            # A second PC has no ASR cache. Transfer to it only after text is on SD.
            if cut != "TEXT":
                state = state / "second"
                state.mkdir()
            await connect(state)
            await connect(state)
        self.assertEqual(card.commits, [42, 43])
        self.assertEqual(card.delivered, [42, 43])
        self.assertEqual(recognized, [42, 43])
        self.assertEqual(writes, [42, 43])

    async def test_ble_three_transcripts_survive_revoked_grant_then_deliver_once(self):
        from pala_google import DestinationUnavailable
        from test_bluetooth_sync import GattPeer, BleLink

        card = RecorderNote(None, modern=True)
        card.queue = [42, 43, 44]
        recognized, attempts, writes = [], [], []
        authorized = False

        def recognize(audio):
            note = int.from_bytes(audio[-2:], "little")
            recognized.append(note)
            return {"text": f"Test recording {note}"}

        @contextmanager
        def adapter(state, config, device, note, captured, text, *, plan=None):
            attempts.append(note)
            self.assertEqual(text, f"Test recording {note}")
            if not authorized:
                raise DestinationUnavailable("Rejected grant", reason_code="account_unavailable")

            def settle(mode):
                self.assertEqual(mode, "write")
                writes.append(note)
                return True

            yield SimpleNamespace(plan="V2", settle=settle,
                                  digest=plan_digest(device, note, captured, text, "account", "list", "general", plan))

        def exchange(frame):
            card.write(frame)
            card.read_until()
            return card.read_until()

        async def sync():
            link = BleLink(GattPeer(TOKEN, b"B" * 16, mtu=247, command=exchange), asyncio.get_running_loop())
            await link.initialize(TOKEN)
            await asyncio.to_thread(usb_sync.drain_bluetooth_backlog, link, TOKEN, bridge, DEVICE, threading.Event())

        with tempfile.TemporaryDirectory() as tmp, patch("recorder_delivery.prepare_delivery", adapter):
            bridge = Bridge(Path(tmp), {"processing_mode": "kubo"})
            bridge.local_transcription_ready = lambda: True
            bridge.transcribe_local = recognize
            await sync()
            self.assertEqual(card.commits, card.queue)
            self.assertEqual(attempts, card.queue)
            self.assertEqual((card.delivered, writes), ([], []))
            authorized = True
            await sync()
            await sync()
            self.assertEqual(recognized, [42, 43, 44])
            self.assertEqual(card.delivered, [42, 43, 44])
            self.assertEqual(writes, [42, 43, 44])

    async def test_reconnect_commits_a_then_b_over_usb_and_ble(self):
        for transport in ("USB", "BLE"):
            for cut in ("TEXT", "COMMIT", "PROVIDER", "DONE"):
                for modern in (False, True):
                    with self.subTest(transport=transport, cut=cut, modern=modern), tempfile.TemporaryDirectory() as tmp:
                        await self.run_cut(transport, cut, Path(tmp), modern)
