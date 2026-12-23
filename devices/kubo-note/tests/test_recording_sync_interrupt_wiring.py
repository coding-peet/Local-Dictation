from pathlib import Path
import unittest

SKETCH = Path(__file__).resolve().parents[1] / "pala_note"
MAIN = (SKETCH / "pala_note.ino").read_text(encoding="utf8")
USB = (SKETCH / "src/app/usb_sync.cpp").read_text(encoding="utf8")


def between(text, start, end):
    return text.split(start, 1)[1].split(end, 1)[0]


class RecordingSyncInterruptWiring(unittest.TestCase):
    def test_idle_usb_panel_closes_after_expiry_or_drained_queue(self):
        # Both routes can finish without owning a Wi-Fi backlog session.
        loop = MAIN.split("void loop() {", 1)[1]
        cleanup = between(loop, "if (!bluetoothOpen) handleBackgroundBrain(sleep);",
                          "// A panel refresh or Wi-Fi probe")
        for guard in ("backlogScreen.link == BacklogLink::Usb", "!recordingSync.running()",
                      "!waitingManualSync", "!manualHomeRefreshRequest()", "!backlogRequested",
                      "!backlogSyncActive", "!usbSyncActive()", "!bluetoothOpen"):
            self.assertIn(guard, cleanup)
            self.assertLess(cleanup.index(guard), cleanup.index("renderReadyHome();"))
        self.assertIn("RecordingWindow microphone;", cleanup)

    def test_interrupted_workspace_yields_to_normal_input_and_usb_polling(self):
        close = between(USB, 'else if (command == "CLOSE"', 'else if (command == "WORKSPACE-REQUEST"')
        self.assertLess(close.index("workspaceUpload.body.length()"), close.index("resetSession();"))
        self.assertLess(close.index('reply("OK")'), close.index("workspaceRetry.closed("))
        self.assertIn("link == Link::Usb", close)
        self.assertIn("workspaceRetry.cancel()", between(USB, "void cancelUsbSync()", "int activeUsbOrBluetoothNote()"))
        loop = MAIN.split("void loop() {", 1)[1]
        wait = loop.index("usbWorkspaceRetryPending()")
        for first in ("recordBeforeResumingSync()", "pollUsbBacklog()", "pollBluetoothSync()", "handleIdle()"):
            self.assertLess(loop.index(first), wait)
        self.assertLess(wait, loop.index("pollManualHomeRefresh("))
        self.assertLess(wait, loop.index("handleBackgroundBrain("))
        guard = between(loop, "if (!bluetoothOpen && usbDataConnected && usbWorkspaceRetryPending()", "}")
        for check in ("!sleepInputPending()", "lastActivityMs < sleep.homeMs", "homeRefreshStartedAt", "return;"):
            self.assertIn(check, guard)
        self.assertNotIn("pollUsbBacklog()", guard)

    def test_idle_sleep_replaces_stale_sync_screen_before_drawing_the_lock(self):
        loop = MAIN.split("void loop() {", 1)[1]
        sleep_gate = between(loop, "!waitingManualSync && !agendaMaintenanceActive &&",
                             "retainSyncQueueRecovery();")
        self.assertIn("!noteSettingsRecentlyActive(millis(), sleep.companionMs)", sleep_gate)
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
        self.assertIn("if (queue.audio || queue.organization) return;", checks[0])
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

    def test_bluetooth_scan_that_leaves_work_reopens_within_current_schedule(self):
        work = between(USB, 'if (command == "WORK-NEXT"', 'if (command == "WORK-DEFER"')
        self.assertRegex(work, r"finishDrainedRecordingSync\(\);[\s\S]*"
                               r"bluetoothRecorderRecheck = recordingSyncAllowed\(\);")
        loop = MAIN.split("void loop() {", 1)[1]
        retry = between(loop, "if (!bluetoothOpen && takeBluetoothRecorderRecheck() && recordingSyncAllowed()) {", "}")
        self.assertIn("triedPreferredBluetooth = false", retry)
        self.assertIn("nextBackgroundAttemptAt = millis() + BACKGROUND_IDLE_MS", retry)
        self.assertNotIn("beginRecordingSync", retry)

    def test_stage3_transport_panels_refresh_only_on_changed_cached_queue_progress(self):
        progress = between(MAIN, "void readRecorderBacklogProgress(", "void showBacklogLink(")
        self.assertIn("noteIndex.size()", progress)
        self.assertNotIn("syncQueueCounts()", progress)
        connection = between(MAIN, "void showBacklogLink(", "void showBacklogStage(")
        stage = between(MAIN, "void showBacklogStage(", "bool recorderBacklogProgressChanged()")
        for panel in (connection, stage):
            self.assertIn("readRecorderBacklogProgress(completed, total)", panel)
        loop = MAIN.split("void loop() {", 1)[1]
        for link in ("Usb", "Bluetooth"):
            self.assertIn(f"backlogScreen.link == BacklogLink::{link} && recorderBacklogProgressChanged()", loop)

    def test_common_record_entry_resumes_the_actual_schedule_only(self):
        capture = between(MAIN, "void captureMemory(uint32_t recEdge) {", "void captureMemory() {")
        self.assertLess(capture.index("recordingSync.pauseForRecording()"), capture.index("saveHeldRecording(recEdge)"))
        self.assertIn("if (saveHeldRecording(recEdge)) afterRecordingSyncPending = true;", capture)
        self.assertIn("if (recordingSync.resumeAfterRecording(palaSyncTiming(), lastActivityMs))", capture)
        self.assertNotIn("SyncTiming::Manual", capture)
        loop = MAIN.split("void loop() {", 1)[1]
        self.assertLess(loop.index("handleIdle()"), loop.index("beginRecordingSync(SyncTiming::AfterRecording)"))
        self.assertIn("beginRecordingSync(SyncTiming::OnWake)", between(MAIN, "void setup() {", "void loop() {"))
