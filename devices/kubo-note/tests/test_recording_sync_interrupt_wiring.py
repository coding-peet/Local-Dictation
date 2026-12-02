from pathlib import Path
import unittest

SKETCH = Path(__file__).resolve().parents[1] / "pala_note"
MAIN = (SKETCH / "pala_note.ino").read_text(encoding="utf8")
USB = (SKETCH / "src/app/usb_sync.cpp").read_text(encoding="utf8")


def between(text, start, end):
    return text.split(start, 1)[1].split(end, 1)[0]


class RecordingSyncInterruptWiring(unittest.TestCase):
    def test_idle_sleep_replaces_stale_sync_screen_before_drawing_the_lock(self):
        loop = MAIN.split("void loop() {", 1)[1]
        sleep_gate = between(loop, "!waitingManualSync && !agendaMaintenanceActive) {",
                             "retainSyncQueueRecovery();")
        self.assertRegex(sleep_gate, r"if\s*\([^{}]+\)\s*\{[^{}]*renderReadyHome\(\);[^{}]*return;")
        self.assertIn("backlogScreen.link != BacklogLink::Deferred", sleep_gate)
        self.assertIn("backlogScreen.manualConnecting", sleep_gate)

    def test_disconnects_status_and_advertising_without_fabricating_a_request(self):
        interrupt = between(MAIN, "bool recordBeforeResumingSync() {", "void requestBacklogSync() {")
        self.assertIn("!recordingSync.running()", interrupt)
        self.assertIn("!bluetoothHomeDeliveryOpen()", interrupt)
        self.assertIn("if (recordingSync.running() &&", interrupt)
        self.assertIn("interruptedSync.interrupted(transportNote, activeSyncNote)", interrupt)
        for close in ("cancelUsbSync();", "stopBluetoothSync();"):
            self.assertLess(interrupt.index("latchPriorityRecording("), interrupt.index(close))
            self.assertLess(interrupt.index(close), interrupt.index("captureMemory();"))
        self.assertNotIn("requestBacklogSync();", interrupt)
        self.assertNotIn("SyncTiming::Manual", interrupt)
        command = between(USB, 'if (!authenticated || (link == Link::Bluetooth && sessionPeer != peer)) { reply("ERROR AUTH"); return; }', "bool syncActive(")
        self.assertLess(command.index("RecordingWindow microphone"), command.index('command == "DELIVERY"'))
        advertise = between(MAIN, "bool startBacklogBluetooth(", "void handleBackgroundBrain(")
        self.assertNotIn("recordingSync.finish()", advertise)
        loop = MAIN.split("void loop() {", 1)[1]
        self.assertLess(loop.index("recordBeforeResumingSync()"), loop.index("pollUsbBacklog()"))
        self.assertIn("(bothButtonsUp() && upperButton.pressLatched))) stopBluetoothSync();", loop)

    def test_only_drained_or_paired_intake_sessions_finish_a_request(self):
        close = between(MAIN, "void finishDrainedRecordingSync() {", "void rememberRecordingSyncNote(")
        finish = close.index("recordingSync.finish()")
        for guard in ("!recordingSync.running()", "!noteCatalogReady()", "!syncQueueReady()",
                      "recordingRequestedDuringSync()"):
            self.assertLess(close.index(guard), finish)
        checks = between(close, "#if PALA_STAGE3", "#endif").split("#else")
        self.assertIn("if (queue.audio && recorderHasUnsubmittedAudio()) return;", checks[0])
        self.assertIn("if (queue.audio || (queue.organization && !PALA_RECORDER_FIRST)) return;", checks[1])
        self.assertLess(close.index("#endif"), finish)

        ble = between(USB, "void nextBluetoothWork()", "bool offerRecording(")
        empty_ble = between(ble, "else if (!note) {", '} else {')
        usb = between(USB, "void selectRecording(", "void exportTranscript(")
        empty_usb = between(usb, "if (selected) return;", "if (owner == Link::Bluetooth)")
        recorder = between(USB, "bool handleRecorderWork(", "void handleCommand(")
        empty_recorder = between(recorder, "if (!selected.note) {", '} else {')
        self.assertIn("if (intakeProtocol || syncQueueCounts().audio == 0)", empty_recorder)
        intake_close = between(USB, 'else if (command == "CLOSE"', 'else if (deliveryOnly)')
        self.assertIn("if (intakeProtocol && intakeSelected)", intake_close)
        allowed = [empty_ble, empty_usb, empty_recorder, intake_close]
        source = USB
        for block in allowed:
            self.assertIn("finishDrainedRecordingSync();", block)
            source = source.replace(block, "", 1)
        self.assertNotIn("finishDrainedRecordingSync();", source)

    def test_common_record_entry_resumes_the_actual_schedule_only(self):
        capture = between(MAIN, "void captureMemory(uint32_t recEdge) {", "void captureMemory() {")
        self.assertLess(capture.index("recordingSync.pauseForRecording()"), capture.index("saveHeldRecording(recEdge)"))
        self.assertIn("if (saveHeldRecording(recEdge)) afterRecordingSyncPending = true;", capture)
        self.assertIn("if (recordingSync.resumeAfterRecording(palaSyncTiming(), lastActivityMs))", capture)
        self.assertNotIn("SyncTiming::Manual", capture)
        loop = MAIN.split("void loop() {", 1)[1]
        self.assertLess(loop.index("handleIdle()"), loop.index("beginRecordingSync(SyncTiming::AfterRecording)"))
        self.assertIn("beginRecordingSync(SyncTiming::OnWake)", between(MAIN, "void setup() {", "void loop() {"))
