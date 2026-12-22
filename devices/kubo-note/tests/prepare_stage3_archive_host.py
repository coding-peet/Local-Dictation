"""Extract the current Note handlers verbatim for the host-side fixtures."""

import argparse
import re
from pathlib import Path


def handlers(source):
    first = "#if PALA_RECORDER_FIRST\nstatic bool streamArchiveText("
    end = "static bool positiveFormValue(const char* name, int& value) {"
    if source.count(first) != 1 or source.count(end) != 1:
        raise ValueError("Archive handler boundaries changed. Update the host harness.")
    start = source.index(first)
    stop = source.index(end, start)
    block = source[start:stop]
    if block.count("static void handleRecorderArchive()") != 1:
        raise ValueError("Archive handler moved. Update the host harness.")
    form = "#if PALA_STAGE3\nstatic void handleArchiveMonthDeletion("
    next_handler = "static void handleNoteDelete()"
    if source.count(form) != 1 or source.count(next_handler) != 1:
        raise ValueError("Archive confirmation boundaries changed. Update the host harness.")
    return block + source[source.index(form):source.index(next_handler)]


def wifi_intake(network, sketch):
    def extract(source, first, end):
        start = source.index(first)
        return source[start:source.index(end, start)]

    context = extract(network, "struct WifiRecordingParts {", "static bool transcribeTextOnce")
    reader = extract(network, "  auto readTranscript =", "  if (count) {\n#if !PALA_BRIDGE_DISCOVERY")
    missing = extract(network, '    if (status["missing"] != true)', "    useIntake =")
    runner = extract(network, "enum class WifiTranscription", "bool transcribe(const String&")
    # Redirect only the device mount to the test's isolated directory.
    runner = runner.replace('std::string("/sdcard")', 'fixtureMount')
    handoffs = extract(sketch, "std::vector<int> wifiHandoffs;", "#endif")
    waiting = extract(sketch, "bool manualRecordingRetry(int note) {", "#endif")
    shared_retry = extract(sketch[sketch.index("}  // namespace"):], "bool takeManualRecordingRetry(int note) {", "#endif")
    follow = extract(sketch, "bool pollAcceptedWifiWork(const IdleSleepPolicy& sleep) {", "\n#endif\n\nbool canFollowHomeDeliveryOverBluetooth()")
    advance = extract(sketch, "  if (processed == kWifiProcessingHandoff) {", "#endif")
    drained = extract(sketch, "void finishDrainedRecordingSync() {", "void rememberRecordingSyncNote(int note) {")
    return (
        context + "\nbool transcribeTextOnce(const String&, String& text, int, WifiRecordingParts* parts = nullptr) {\n"
        "  if (!parts) return false;\n"
        "  const auto part = parts->index, count = parts->count, crc = parts->crc;\n"
        + reader + "  const auto status = simulatedReply(part, count, crc);\n" + missing
        + '  ++uploads; return false;\n}\n'
        + runner + handoffs + waiting + shared_retry
        + "\nvoid advanceQueue(int visibleNote, int processed, bool transcribeOnly) {\n" + advance + "}\n" + follow + drained
    )


def silent_work(store):
    def span(first, end):
        start = store.index(first)
        return store[start:store.index(end, start)]

    # The native scenario uses a private ./sdcard directory instead of a device mount.
    processing = span("constexpr uint32_t recorderScanRetryMs", "// Unreadable jobs")
    processing += span("std::atomic<bool> processingActive", "#endif\n\nstd::string workPath(")
    replay = span("std::string workPath(", "int jobNumber(")
    scan = span("int jobNumber(", "\n}\n}\n") + "\n}\n"
    scan += span("void startRecorderWork()", "bool reserveRecorderWork(")
    scan = scan.replace("::mkdir(directory, 0777)", "makeWorkDirectory(directory)")
    reserve = span("bool reserveRecorderWork(", "bool visitRecorderWork(")
    visits = span("bool visitRecorderWork(", "#if PALA_STAGE3\nbool markRecorderProcessing(")
    status = span("bool markRecorderProcessing(", "#endif\n\nSyncQueueCounts recorderWorkCounts(")
    replay = replay.replace("  return base;", '  return "." + std::string(base);')
    replay = replay.replace('String("/sdcard")', 'String("./sdcard")')
    filing = store[store.index("recorder_work::Claim claimRecorderDelivery("):store.rindex("\n#endif")]
    home = (Path(__file__).resolve().parents[1] / "pala_note/src/app/home_delivery.cpp").read_text(encoding="utf-8")
    snapshot = home[home.index("namespace {"):home.index("void refreshHomeDeliveryAfterSubmission()")]
    app = Path(__file__).resolve().parents[1] / "pala_note/src/app"
    header = (app / "bridge_http_get.h").read_text(encoding="utf-8")
    get = (app / "bridge_http_get.cpp").read_text(encoding="utf-8")
    passive = header[header.index("struct BridgeGetHeader"):header.index("int pairedBridgeGet(")]
    passive += get[get.index("static bool readBridgeStatus("):get.index("int pairedBridgeGet(")]
    ui = (Path(__file__).resolve().parents[1] / "pala_note/src/app/ui.cpp").read_text(encoding="utf-8")
    row_start = ui.index("  constexpr int left = W / 4, right = 3 * W / 4;", ui.index("void showIdle("))
    row = ui[row_start:ui.index("  homeBridgeStatus.drawn(", row_start)]
    sketch = (app.parents[1] / "pala_note.ino").read_text(encoding="utf-8")
    header_start = sketch.index("  const BatteryReading battery = readBattery();", sketch.index("void renderReadyHome()"))
    header = sketch[header_start:sketch.index("  displayedHomeDay =", header_start)]
    manual = sketch[sketch.index("uint32_t homeRefreshStartedAt"):sketch.index("#if PALA_STAGE3\nbool wifiAudioAccepted")]
    manual += sketch[sketch.index("bool pollManualHomeRefresh("):sketch.index("void handleCompanion() {")]
    manual = manual.replace("day.substring(0, 4).toInt()", "std::stoi(day.substr(0, 4))")
    sleep_start = sketch.index("        // The lock overlays the last e-paper frame.")
    sleep_end = sketch.index("        enterUltraSleep();", sleep_start) + len("        enterUltraSleep();")
    manual += "\nvoid sleepAtIdleDeadline() {\n" + sketch[sleep_start:sleep_end] + "\n}\n"
    return ("namespace manual_poll {\n" + manual + "}\n" +
            snapshot + passive + processing + replay + scan + reserve + visits + status + filing +
            "\nvoid paintHomeHeader() {\n" + header + "}\n" +
            "\nvoid paintHomeRow() {\n  const auto counts = homeDeliveryCounts();\n" + row + "}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--recording-screen",type=Path)
    parser.add_argument("--wifi-intake", type=Path)
    parser.add_argument("--silent-work", type=Path)
    parser.add_argument("--display-pages", type=Path)
    parser.add_argument("--home-result", type=Path)
    parser.add_argument("--archive-settings-version", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    source = (root / "pala_note/src/app/network.cpp").read_text(encoding="utf-8")
    args.output.write_text(handlers(source), encoding="utf-8", newline="\n")
    if args.home_result:
        usb = (root / "pala_note/src/app/usb_sync.cpp").read_text(encoding="utf-8")
        blocks = (("bool decimal(", "int hexDigit("), ("bool sameDigest(", "String proof("),
                  ("enum class PairedHomeDelivery", "void storeHolidayCalendar("))
        args.home_result.write_text("".join(usb[usb.index(start):usb.index(end)] for start, end in blocks),
                                    encoding="utf-8", newline="\n")
    if args.archive_settings_version:
        config = (root / "pala_note/src/app/note_config.cpp").read_text(encoding="utf-8")
        start = config.index("void addHeapUsage(")
        end = config.index("void startPair(", start)
        args.archive_settings_version.write_text(config[start:end], encoding="utf-8", newline="\n")
        usb = (root / "pala_note/src/app/usb_sync.cpp").read_text(encoding="utf-8")
        start = usb.index("void sendSerial(")
        end = usb.index("BluetoothSyncReply sendReply", start)
        args.archive_settings_version.with_name("archive_usb_reply_actual.inc").write_text(
            usb[start:end], encoding="utf-8", newline="\n")
        sketch = (root / "pala_note/pala_note.ino").read_text(encoding="utf-8")
        start = sketch.index("#if", sketch.index("  interrupts();", sketch.index("void setup() {")))
        end = sketch.index("\n", sketch.index("  Serial.begin(", start))
        args.archive_settings_version.with_name("archive_usb_begin_actual.inc").write_text(
            sketch[start:end], encoding="utf-8", newline="\n")
    if args.silent_work:
        store = (root / "pala_note/src/app/recorder_store.cpp").read_text(encoding="utf-8")
        args.silent_work.write_text(silent_work(store), encoding="utf-8", newline="\n")
    if args.wifi_intake or args.display_pages:
        sketch = (root / "pala_note/pala_note.ino").read_text(encoding="utf-8")
    if args.wifi_intake:
        args.wifi_intake.write_text(wifi_intake(source, sketch), encoding="utf-8", newline="\n")
        delivery = (root / "pala_note/src/app/home_delivery.cpp").read_text(encoding="utf-8")
        args.wifi_intake.with_name("stage3_home_wifi.inc").write_text(
            delivery[delivery.index("bool refreshHomeDelivery(bool "):], encoding="utf-8", newline="\n")
    if args.display_pages:
        start = sketch.index("void advanceDisplayPage(bool fromHome) {")
        stop = sketch.index("void enterAquarium()", start)
        input_start = sketch.index("CompanionEntry pollCompanionEntry() {")
        input_stop = sketch.index("#if PALA_BRIDGE_DISCOVERY\nbool yieldBacklogToUsb()", input_start)
        args.display_pages.write_text(sketch[start:stop] + sketch[input_start:input_stop],
                                      encoding="utf-8", newline="\n")
    choice = (root / "pala_note/src/app/recorder_calendar_choice.cpp").read_text(encoding="utf-8")
    args.output.with_name("recorder_date_choice_actual.inc").write_text(
        choice[choice.index("bool decodeRecorderDateChoice("):choice.rindex("#endif")],
        encoding="utf-8", newline="\n")
    workspace = (root / "pala_note/src/app/workspace_calendar.cpp").read_text(encoding="utf-8")
    def workspace_span(start, end):
        first = workspace.index(start)
        return workspace[first:workspace.index(end, first)]
    cache = workspace_span("struct Row {", "bool usableTime(")
    cache += workspace_span("Status snapshotStatus()", "String offlineLabel()")
    cache += workspace_span("bool parseCalendar(", "String dayTime(")
    cache += workspace_span("int fetchWorkspaceCalendar(", "\n}\n}\n\nvoid loadWorkspaceCalendar()") + "\n}\n"
    cache += workspace_span("void loadWorkspaceCalendar()", "int workspaceCalendarPages()")
    home = (root / "pala_note/src/app/home_delivery.cpp").read_text(encoding="utf-8")
    cache += home[home.index("struct RetainedManualHome"):home.index("bool parseCounts(")]
    cache += home[home.index("void startManualHomeRefresh()"):home.index("HomeDeliveryCounts homeDeliveryCounts()")]
    cache = re.sub(r"\bString\b", "std::string", cache).replace(".isEmpty()", ".empty()")
    cache = cache.replace("time(nullptr)", "workspaceNow")
    args.output.with_name("workspace_cache_actual.inc").write_text(cache, encoding="utf-8", newline="\n")
    if args.recording_screen:
        ui=(root / "pala_note/src/app/ui.cpp").read_text(encoding="utf-8")
        start=ui.index("void paintRecordingScreen(")
        stop=ui.index("void paintSavingScreen()",start)
        battery = ui[ui.index("void drawBattery("):ui.index("void drawModeHeaderWithBattery(")]
        captions = ui[ui.index("struct RecordingStopCaption"):ui.index("std::atomic<const char*> priorSaveCaption")]
        timer = ui[ui.index("constexpr int kRecordingTimerY"):ui.index("int memoryStage(")]
        args.recording_screen.write_text(captions + battery + timer + ui[start:stop], encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
