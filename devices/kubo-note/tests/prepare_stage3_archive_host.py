"""Extract the current Note handlers verbatim for the host-side fixtures."""

import argparse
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
    runner = extract(network, "enum class WifiTranscription", "bool transcribe(const String&")
    # Redirect only the device mount to the test's isolated directory.
    runner = runner.replace('std::string("/sdcard")', 'fixtureMount')
    handoffs = extract(sketch, "std::vector<int> wifiHandoffs;", "#endif")
    waiting = extract(sketch, "bool awaitingNextWifiSync(int note) {", "#endif")
    advance = extract(sketch, "  if (processed == kWifiProcessingHandoff) {", "#endif")
    return (
        context + "\nbool transcribeTextOnce(const String&, String& text, int, WifiRecordingParts* parts = nullptr) {\n"
        "  if (!parts) return false;\n"
        "  const auto part = parts->index, count = parts->count, crc = parts->crc;\n"
        + reader + "  return readTranscript(simulatedReply(part, count, crc));\n}\n"
        + runner + handoffs + waiting
        + "\nvoid advanceQueue(int visibleNote, int processed, bool transcribeOnly) {\n" + advance + "}\n"
    )


def silent_work(store):
    def span(first, end):
        start = store.index(first)
        return store[start:store.index(end, start)]

    # The native scenario uses a private ./sdcard directory instead of a device mount.
    processing = span("std::atomic<bool> processingActive", "#endif\n\nstd::string workPath(")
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
    return processing + replay + scan + reserve + visits + status + filing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--recording-screen",type=Path)
    parser.add_argument("--wifi-intake", type=Path)
    parser.add_argument("--silent-work", type=Path)
    parser.add_argument("--display-pages", type=Path)
    parser.add_argument("--archive-settings-version", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    source = (root / "pala_note/src/app/network.cpp").read_text(encoding="utf-8")
    args.output.write_text(handlers(source), encoding="utf-8", newline="\n")
    if args.archive_settings_version:
        config = (root / "pala_note/src/app/note_config.cpp").read_text(encoding="utf-8")
        start = config.index("void addHeapUsage(")
        end = config.index("void startPair(", start)
        args.archive_settings_version.write_text(config[start:end], encoding="utf-8", newline="\n")
    if args.silent_work:
        store = (root / "pala_note/src/app/recorder_store.cpp").read_text(encoding="utf-8")
        args.silent_work.write_text(silent_work(store), encoding="utf-8", newline="\n")
    if args.wifi_intake or args.display_pages:
        sketch = (root / "pala_note/pala_note.ino").read_text(encoding="utf-8")
    if args.wifi_intake:
        args.wifi_intake.write_text(wifi_intake(source, sketch), encoding="utf-8", newline="\n")
    if args.display_pages:
        start = sketch.index("void advanceDisplayPage(bool fromHome) {")
        stop = sketch.index("void enterAquarium()", start)
        input_start = sketch.index("void handleAgenda() {")
        input_stop = sketch.index("#if PALA_BRIDGE_DISCOVERY\nbool yieldBacklogToUsb()", input_start)
        args.display_pages.write_text(sketch[start:stop] + sketch[input_start:input_stop],
                                      encoding="utf-8", newline="\n")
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
