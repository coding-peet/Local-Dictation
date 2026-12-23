#include <Arduino.h>
#include <SD_MMC.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <esp_partition.h>
#include <esp_heap_caps.h>
#include <vector>
#include <algorithm>
#include <atomic>
#include <optional>

extern "C" {
#include "config.h"
#include "src/app/owner_trace.h"
#include "src/i2c_bsp/i2c_bsp.h"
#include "src/audio/audio_bsp.h"
}

#include "types.h"
#include "globals.h"
#include "sounds.h"
#include "src/power/board_power_bsp.h"
#include "src/display/epaper_driver_bsp.h"
#include "src/app/aquarium_view.h"
#include "src/app/brain.h"
#include "src/app/provider.h"
#include "src/app/battery.h"
#include "src/app/button_gesture.h"
#include "src/app/prompt_input.h"
#include "src/app/companion_controls.h"
#include "src/app/display_pages.h"
#include "src/app/display_pipeline.h"
#include "src/app/stage2_bench.h"
#if PALA_STAGE3_DIAGNOSTICS
#include "src/app/stage3_diagnostic_events.h"
#include "src/app/transcript_storage.h"
#endif
#include "src/app/wifi_trial.h"
#include "src/app/network.h"
#include "src/app/notes.h"
#include "src/app/monthly_recordings.h"
#include "src/app/note_config.h"
#include "src/app/note_button.h"
#include "src/app/note_peers.h"
#include "src/app/record.h"
#include "src/app/app_recovery.h"
#include "src/app/restart_maintenance.h"
#include "src/app/rtc.h"
#include "src/app/capture_clock.h"
#include "src/app/settings.h"
#include "src/app/sleep.h"
#include "src/app/sleep_policy.h"
#include "src/app/sync_queue.h"
#include "src/app/tasks.h"
#include "src/app/ui.h"
#include "src/app/usb_sync.h"
#include "src/app/usb_data_frame.h"
#if PALA_USB_CARD_SERVICE
#include "src/app/usb_card_service.h"
#include "src/app/usb_storage_boot.h"
#endif
#include "src/app/bridge_client.h"
#include "src/app/bluetooth_sync.h"
#include "src/app/home_weather.h"
#include "src/app/home_holidays.h"
#include "src/app/home_delivery.h"
#include "src/app/home_bridge_status.h"
#if PALA_STAGE3
#include "src/app/archive_month.h"
#include "src/app/archive_settings.h"
#include "src/app/delivery_journal.h"
#include "src/app/wifi_result_poll.h"
#endif
#if PALA_RECORDER_FIRST
#include "src/app/recorder_store.h"
#endif
#if PALA_WORKSPACE_CALENDAR
#include "src/app/workspace_calendar.h"
constexpr int kWorkspaceCalendarPage = -2;
#if PALA_STAGE3
constexpr int kWorkspaceSavedItemsPage = -3;
#endif
#endif
#if PALA_BRIDGE_DISCOVERY
#include <driver/usb_serial_jtag.h>
#endif

board_power_bsp_t board(EPD_PWR_PIN, Audio_PWR_PIN, VBAT_PWR_PIN);
epaper_driver_display* display = nullptr;
std::vector<NoteEntry> noteIndex;

AppState state = STATE_IDLE;
HomeBridgeStatus homeBridgeStatus;
int lastRecNum = -1;
uint32_t lastActivityMs = 0;

WebServer transferServer(80);
bool transferServerActive = false;
String transferUrl;
String transferHostname;

std::atomic<bool> timeReady{false};
bool audioPlaying = false;
bool stopPlayback = false;

#if PALA_USB_CARD_SERVICE
void pollUsbStorageRestart();
#endif
void resetActivity();
bool recordingSyncAllowed();
bool recordingRequestedDuringSync();
bool sleepInputPending();
#if PALA_STAGE3
bool recordingWorkDue(int note);
bool takeManualRecordingRetry(int note);
#endif
int preferredRecordingSyncNote();
uint32_t recordingPressTime();
bool physicalRecordingPress(uint32_t& edgeMs);
bool physicalRecordingHold(uint32_t& edgeMs);
uint32_t recordingButtonRelease(uint32_t edge);
void finishDrainedRecordingSync();
void rememberRecordingSyncNote(int note);
void finishTransportRecording(int note);
#if PALA_STAGE3_DIAGNOSTICS
String stage3DiagnosticStatus();
bool stage3DiagnosticInput(const String& scenario);
bool disableStage3Diagnostics();
#endif


enum class HomeButtonInput { Discard, Preserve };

namespace {
void captureMemory();
void requestBacklogSync();
void redrawCompanionHome(bool adjustingVolume);

bool idleInputArmed = true;
bool replayPageTaps = false;
bool homeRefreshPending = false;
std::optional<RecordingWindow> bootPanelMicrophone;
bool redrawRestartPrompt = false;
enum class PairingView { None, BluetoothWait, BluetoothCode, UsbWait, UsbPrompt };
PairingView pairingView = PairingView::None;
bool pairingButtonsArmed = false;
bool pairingPresented = false;
uint32_t pairingDisplayedCode = 0;
String pairingDisplayedPeer;
std::optional<uint32_t> companionGestureStartedAt;
uint32_t nextBackgroundAttemptAt = 0;
uint32_t backlogRequestedAt = 0;
bool backlogRequested = false;
bool afterRecordingSyncPending = false;
#if PALA_STAGE3_DIAGNOSTICS
stage3_diagnostics::Trace<96> diagnosticEvents;
const char* diagnosticScreen = "boot";
stage3_diagnostics::ButtonPlayback diagnosticPlayback;
std::optional<uint32_t> diagnosticStallAt;
std::atomic<uint8_t> diagnosticButtonLevels{0};
std::atomic<bool> diagnosticAskRecActive{false};
std::atomic<bool> diagnosticAskRecCancel{false};
std::atomic<bool> diagnosticAskRecSpeech{false};
std::atomic<bool> diagnosticArchiveRecRunning{false};
std::atomic<uint32_t> diagnosticClipEdge{0};
void pollDiagnosticInput();

void traceDiagnostic(const char* name, uint32_t detail = 0);
void traceDiagnosticScreen(const char* screen, uint32_t detail = 0);

#endif
RecordingSyncSchedule recordingSync;
#if PALA_STAGE3
// Accepted audio remains in the durable queue until its transcript is saved.
// Skip accepted Wi-Fi rows until the current pass has offered the other rows.
std::vector<int> wifiHandoffs;
std::vector<int> manualRecordingRetries;
WifiResultPoll wifiResultPoll;
#endif
struct BacklogScreen {
  BacklogLink link = BacklogLink::Deferred;
  int completed = 0;
  int total = 0;
  bool authenticated = false;
  bool manualConnecting = false;
  BacklogLink probe = BacklogLink::Deferred;
} backlogScreen;
#if PALA_STAGE3
RecordingBacklogProgress recorderBacklogProgress;
#endif
#if PALA_BRIDGE_DISCOVERY
bool usbDataConnected = false;
UsbDataPresence usbDataPresence;
#if ARDUINO_USB_MODE && ARDUINO_USB_CDC_ON_BOOT
std::atomic<bool> usbBusReset{false};
#endif
bool usbQueueChecked = false;
bool triedPreferredBluetooth = false;
RTC_DATA_ATTR int64_t retryHomeWeatherAfter = 0;
uint32_t nextHomeWeatherCheckAt = 0;
#endif
bool backlogSyncActive = false;
int backlogSyncTotal = 0;
uint32_t nextHomeClockCheckAt = 0;
struct ButtonEdge { uint32_t at; bool down; };
// The ring holds debounced edges. Eight taps need 16 of its 63 usable slots.
constexpr uint8_t kButtonEdgeCapacity = 64;
struct ButtonInput {
  volatile ButtonEdge edges[kButtonEdgeCapacity];
  volatile uint8_t read = 0;
  volatile uint8_t write = 0;
  volatile bool rawDown = false;
  volatile bool stableDown = false;
  volatile uint32_t rawAt = 0;
  volatile uint32_t lastDownAt = 0;
  volatile uint32_t releasedDownAt = 0;
  volatile uint32_t releasedAt = 0;
  volatile bool overflow = false;
  volatile uint32_t overflowAt = 0;
  volatile bool pressLatched = false;
  bool replayDown = false;
  ButtonGesture gesture;
};
struct BufferedButtonEdge {
  ButtonInput* input = nullptr;
  uint32_t at = 0;
  bool down = false;
  bool dropped = false;
};
struct BufferedButtonAction {
  bool upper = true;
  ButtonAction action = ButtonAction::None;
};
ButtonInput upperButton;
ButtonInput lowerButton;
// The GPIO ISR and the Core 0 priority recorder share the physical hold.
portMUX_TYPE recordingButtonLock = portMUX_INITIALIZER_UNLOCKED;
bool recordingChordBlocked = false;
uint32_t handsFreeCapture = 0, handsFreeUpperStop = 0, handsFreeStoppedAt = 0;
bool haveHandsFreeStop = false;
bool promptOwnsHold = false;
ButtonInput* activeGestureButton = nullptr;
bool bufferedChord = false;
AquariumState aquarium;
bool aquariumChord = false;
int lastAquariumFrame = -1;
uint32_t lastAquariumPaintAt = 0;
CompanionControls companionControls;
CompanionDisplayState companionDisplay;
bool companionUsesHotspot = false;
uint32_t nextCompanionNetworkCheckAt = 0;
String companionNetworkName;
String companionApPassword;
String displayedHomeDay;
HomeCodexDisplay displayedHomeUsage;
String activeDisplayPages;
int displayPageIndex = -1;  // Events open separately from the lower button.
uint32_t agendaShownAt = 0;
int agendaPage = 0;
bool recoveryMonitorReady = false;
bool setupRequired = false;
uint32_t setupCompanionHoldStartedAt = 0;
int processPendingMemories(int preferredNote, int maxNotes, bool exactNoteOnly, bool retryNow);

String usbSetupLine;
bool discardUsbLine = false;

struct FlashSetupHeader {
  char magic[8];
  uint32_t jsonLength;
  uint32_t checksum;
};

#if PALA_STAGE3_DIAGNOSTICS
void traceDiagnostic(const char* name, uint32_t detail) {
  if (!palaDeveloperModeEnabled()) return;
  const uint32_t now = millis();
  diagnosticEvents.push(now, name, detail);
  char line[82];
  const int length = snprintf(line, sizeof(line), "[S3DBG] %lu %s %lu\n",
                              static_cast<unsigned long>(now), name, static_cast<unsigned long>(detail));
  // Logging must yield to the live serial protocol when its TX buffer is full.
  if (length > 0 && length < int(sizeof(line)) && Serial.availableForWrite() >= length)
    Serial.write(reinterpret_cast<const uint8_t*>(line), length);
}

void traceDiagnosticScreen(const char* screen, uint32_t detail) {
  diagnosticScreen = screen;
  traceDiagnostic(screen, detail);
}
#endif

uint32_t setupChecksum(const uint8_t* data, size_t length) {
  uint32_t hash = 2166136261UL;
  for (size_t i = 0; i < length; i++) {
    hash ^= data[i];
    hash *= 16777619UL;
  }
  return hash;
}

bool importFlashSetup() {
  const esp_partition_t* partition = esp_partition_find_first(
      ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "palacfg");
  if (!partition) return false;

  FlashSetupHeader header{};
  if (esp_partition_read(partition, 0, &header, sizeof(header)) != ESP_OK ||
      memcmp(header.magic, "PALACFG1", 8) != 0 ||
      header.jsonLength == 0 || header.jsonLength > 700) return false;

  std::vector<uint8_t> bytes(header.jsonLength);
  if (esp_partition_read(partition, sizeof(header), bytes.data(), bytes.size()) != ESP_OK ||
      setupChecksum(bytes.data(), bytes.size()) != header.checksum) {
    std::fill(bytes.begin(), bytes.end(), 0);
    esp_partition_erase_range(partition, 0, partition->size);
    return false;
  }

  JsonDocument doc;
  if (deserializeJson(doc, bytes.data(), bytes.size())) {
    std::fill(bytes.begin(), bytes.end(), 0);
    esp_partition_erase_range(partition, 0, partition->size);
    return false;
  }
  const String ssid = doc["ssid"] | "";
  const String password = doc["password"] | "";
  const String apiKey = doc["apiKey"] | "";
  const String voice = doc["voice"] | "cedar";
  const String language = doc["language"] | "en";
  const bool valid = ssid.length() && ssid.length() <= 32 && password.length() <= 63 &&
      (PALA_MAC_BRIDGE || apiKey.length() >= 11) && apiKey.length() <= 200 &&
      (voice == "cedar" || voice == "coral") &&
      (language == "de" || language == "en" || language == "fr" ||
       language == "es" || language == "it" || language == "pl" || language == "ru" ||
       language == "sk" || language == "cs" || language == "uk" || language == "nl" || language == "pt");
       
  std::fill(bytes.begin(), bytes.end(), 0);
  if (!valid) {
    esp_partition_erase_range(partition, 0, partition->size);
    return false;
  }

  const bool saved = palaSaveSettings(ssid, password, apiKey, voice) &&
                     palaSetUiLanguage(language);
  // The temporary transfer area contains credentials. Remove it after the
  // single import attempt even if Preferences rejects the write, so a raw API
  // key is never left indefinitely in the staging partition.
  esp_partition_erase_range(partition, 0, partition->size);
  if (saved) {
    Serial.println("[Setup] One-step configuration imported");
  }
  return saved;
}

void replyUsbSetup(const char* status, const char* detail = nullptr) {
  Serial.print("PALA_SETUP_");
  Serial.print(status);
  if (detail) { Serial.print(':'); Serial.print(detail); }
  Serial.println();
}

void applyUsbSetupLine(const String& line) {
  if (!line.startsWith("PALA_SETUP_V1 ")) return;
#if PALA_BRIDGE_DISCOVERY
  replyUsbSetup("ERROR", "USE_NOTE_PAIRING");
  return;
#endif
  if (line.length() > 700) { replyUsbSetup("ERROR", "TOO_LONG"); return; }

  JsonDocument doc;
  if (deserializeJson(doc, line.substring(14))) {
    replyUsbSetup("ERROR", "INVALID_JSON");
    return;
  }
  const String ssid = doc["ssid"] | "";
  const String password = doc["password"] | "";
  const String apiKey = doc["apiKey"] | "";
  const String voice = doc["voice"] | "cedar";
  const String language = doc["language"] | "en";
  if (!ssid.length() || ssid.length() > 32 || password.length() > 63 ||
      (!PALA_MAC_BRIDGE && apiKey.length() < 11) || apiKey.length() > 200 ||
      (voice != "cedar" && voice != "coral") ||
      (language != "de" && language != "en" && language != "fr" &&
       language != "es" && language != "it" && language != "pl" && language != "ru" &&
       language != "sk" && language != "cs" && language != "uk" && language != "nl" && language != "pt")) {
    replyUsbSetup("ERROR", "INVALID_VALUES");
    return;
  }
  if (!palaSaveSettings(ssid, password, apiKey, voice) || !palaSetUiLanguage(language)) {
    replyUsbSetup("ERROR", "SAVE_FAILED");
    return;
  }
  replyUsbSetup("OK");
  Serial.flush();
  // Give WebSerial enough time to receive the acknowledgement before USB is
  // torn down by the restart. A short delay was unreliable on macOS/Chrome.
  delay(1500);
  ESP.restart();
}

void handleUsbSetup() {
  while (Serial.available()) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      if (!discardUsbLine) {
        usbSetupLine.trim();
        bool idleForSync = state == STATE_IDLE;
#if PALA_STAGE3
        idleForSync = idleForSync && !archiveMonthDeletionActive();
#endif
        if (!handleUsbSyncLine(usbSetupLine, idleForSync) && !usbSyncActive())
          applyUsbSetupLine(usbSetupLine);
      }
      usbSetupLine = "";
      discardUsbLine = false;
    } else if (c != '\r' && !discardUsbLine) {
      if (usbSetupLine.length() < kUsbMaxLineBytes) usbSetupLine += c;
      else { usbSetupLine = ""; discardUsbLine = true; }
    }
  }
}

bool ARDUINO_ISR_ATTR buttonDown(int pin) {
#if PALA_STAGE3_DIAGNOSTICS
  if (diagnosticButtonLevels & (pin == BTN_REC ? 1 : 2)) return true;
#endif
  return digitalRead(pin) == LOW;
}

bool bothButtonsDown() {
  return buttonDown(BTN_REC) && buttonDown(BTN_PWR);
}

bool bothButtonsUp() {
  return !buttonDown(BTN_REC) && !buttonDown(BTN_PWR);
}

// Called by the GPIO ISR or by the UI loop with GPIO interrupts disabled.
void ARDUINO_ISR_ATTR settleButtonEdge(ButtonInput& button, uint32_t now) {
  const bool down = button.rawDown;
  const uint32_t at = button.rawAt;
  if (down == button.stableDown || now - at < ButtonGesture::kDebounceMs) return;
  button.stableDown = down;
  // Preserve the accepted prefix. Once an edge is dropped, wait for the
  // reader to drain the ring before accepting a new sequence.
  if (button.overflow) return;
  const uint8_t next = (button.write + 1) % kButtonEdgeCapacity;
  if (next == button.read) {
    button.overflowAt = at;
    button.overflow = true;
    return;
  }
  button.edges[button.write].at = at;
  button.edges[button.write].down = down;
  button.write = next;
}

void ARDUINO_ISR_ATTR latchButtonEdge(ButtonInput& button, int pin) {
  const uint32_t now = millis();
  const bool down = buttonDown(pin);
  settleButtonEdge(button, now);
  if (down) button.pressLatched = true;
  if (button.rawDown != down) {
    portENTER_CRITICAL_ISR(&recordingButtonLock);
    button.rawDown = down;
    button.rawAt = now;
    if (down) {
      button.lastDownAt = now;
    } else {
      button.releasedDownAt = button.lastDownAt;
      button.releasedAt = now;
    }
    if (upperButton.rawDown == lowerButton.rawDown) recordingChordBlocked = upperButton.rawDown;
    portEXIT_CRITICAL_ISR(&recordingButtonLock);
  }
}

void ARDUINO_ISR_ATTR latchUpperEdge() { latchButtonEdge(upperButton, BTN_REC); }
void ARDUINO_ISR_ATTR latchLowerEdge() { latchButtonEdge(lowerButton, BTN_PWR); }

// Call with GPIO interrupts disabled.
void clearButtonEdges(ButtonInput& button) {
  button.pressLatched = false;
  button.read = button.write;
  button.stableDown = button.replayDown = button.rawDown;
  button.overflow = false;
  button.gesture.reset();
  if (activeGestureButton == &button) activeGestureButton = nullptr;
}

bool buttonInputPending(const ButtonInput& button) {
  return button.read != button.write || button.rawDown != button.stableDown ||
         button.overflow || button.gesture.pending();
}

// The next event is a queued edge, a known gap after overflow, or a time
// limit up to which the gesture state may advance without an unseen edge.
BufferedButtonEdge peekButtonEdge(ButtonInput& button, uint32_t now) {
  settleButtonEdge(button, now);
  if (button.read != button.write) {
    const auto& edge = button.edges[button.read];
    return {&button, edge.at, edge.down, false};
  }
  if (button.overflow) return {&button, button.overflowAt, false, true};
  if (button.rawDown != button.stableDown) return {nullptr, button.rawAt, false, false};
  button.pressLatched = false;
  return {nullptr, now, false, false};
}

BufferedButtonEdge nextButtonEdge() {
  noInterrupts();
  const uint32_t now = millis();
  const auto upper = peekButtonEdge(upperButton, now);
  const auto lower = peekButtonEdge(lowerButton, now);
  interrupts();
  if (upper.input && lower.input) {
    return static_cast<int32_t>(lower.at - upper.at) < 0 ? lower : upper;
  }
  if (upper.input) return upper;
  if (lower.input) return lower;
  return static_cast<int32_t>(lower.at - upper.at) < 0 ? lower : upper;
}

void consumeButtonEdge(const BufferedButtonEdge& next) {
  auto& input = *next.input;
#if PALA_STAGE3_DIAGNOSTICS
  // Record the debounced edge timestamp, even when foreground later replays it.
  traceDiagnostic(next.dropped ? "button-overflow" : next.input == &upperButton
                  ? (next.down ? "upper-down" : "upper-up") : (next.down ? "lower-down" : "lower-up"),
                  next.at);
#endif
  noInterrupts();
  if (next.dropped) clearButtonEdges(input);
  else {
    input.read = (input.read + 1) % kButtonEdgeCapacity;
    input.replayDown = next.down;
  }
  interrupts();
}

bool liveButtonHold(const ButtonInput& button, int pin) {
  // Do not execute a historical hold if a later release is already queued.
  return buttonDown(pin) && button.read == button.write &&
         button.rawDown && button.stableDown && !button.overflow;
}

BufferedButtonAction pollBufferedButtons(uint8_t upperTaps, uint8_t lowerTaps) {
  const auto tapLimit = [&](const ButtonInput* button) {
    return button == &upperButton ? upperTaps : lowerTaps;
  };
  for (;;) {
    const auto next = nextButtonEdge();
    if (activeGestureButton && !bufferedChord) {
      const bool upper = activeGestureButton == &upperButton;
      auto& gesture = activeGestureButton->gesture;
      const auto limit = tapLimit(activeGestureButton);
      auto action = gesture.poll(next.at, limit);
      if (action == ButtonAction::Hold && next.dropped) action = ButtonAction::None;
      if (action == ButtonAction::None && next.input && next.input != activeGestureButton &&
          !next.dropped && next.down && !activeGestureButton->replayDown) {
        action = gesture.finishBeforeOtherPress(next.at, limit);
      }
      if (action != ButtonAction::None) return {upper, action};
    }
    if (!next.input) return {};
    consumeButtonEdge(next);

    if (next.dropped || (upperButton.replayDown && lowerButton.replayDown)) {
      upperButton.gesture.reset();
      lowerButton.gesture.reset();
      activeGestureButton = nullptr;
      bufferedChord = true;
    }
    if (bufferedChord) {
      bufferedChord = upperButton.replayDown || lowerButton.replayDown;
      continue;
    }
    if (next.input != activeGestureButton) {
      if (!next.down) continue;
      activeGestureButton = next.input;
      activeGestureButton->gesture.reset();
    }
    const auto action = activeGestureButton->gesture.edge(next.down, next.at, tapLimit(activeGestureButton));
    if (action != ButtonAction::None) return {activeGestureButton == &upperButton, action};
  }
}

CompanionAction pollBufferedCompanionControls() {
  for (;;) {
    const auto next = nextButtonEdge();
    auto action = companionControls.poll(next.at, upperButton.replayDown, lowerButton.replayDown,
                                         COMPANION_HOLD_MS);
    if (action != CompanionAction::None || !next.input) return action;
    consumeButtonEdge(next);
    if (next.dropped) companionControls.reset();
    action = companionControls.poll(next.at, upperButton.replayDown, lowerButton.replayDown,
                                    COMPANION_HOLD_MS);
    if (action != CompanionAction::None) return action;
  }
}

// The GPIO ISR runs on the foreground core. Keep discarding history and
// observing a fresh release in one operation so a subsequent edge survives.
void clearButtonHistory() {
  clearButtonEdges(upperButton);
  clearButtonEdges(lowerButton);
  bufferedChord = upperButton.replayDown || lowerButton.replayDown;
  replayPageTaps = false;
}

void clearLatchedPresses() {
  noInterrupts();
  clearButtonHistory();
  interrupts();
}

void routeHoldToPrompt(bool owns) {
  portENTER_CRITICAL(&recordingButtonLock);
  if (promptOwnsHold && !owns && (upperButton.rawDown || lowerButton.rawDown)) {
    // A hold which answered or cancelled a prompt still belongs to it.
    recordingChordBlocked = true;
  }
  promptOwnsHold = owns;
  portEXIT_CRITICAL(&recordingButtonLock);
}

bool armReleasedPrompt() {
  noInterrupts();
  const uint32_t now = millis();
  const bool released = bothButtonsUp() && !upperButton.rawDown && !lowerButton.rawDown &&
      now - upperButton.rawAt >= ButtonGesture::kDebounceMs &&
      now - lowerButton.rawAt >= ButtonGesture::kDebounceMs;
  clearButtonHistory();
  interrupts();
  return released;
}

bool armPresentedPrompt(uint32_t visibleAt) {
  noInterrupts();
  const uint32_t now = millis();
  settleButtonEdge(upperButton, now);
  settleButtonEdge(lowerButton, now);
  const bool intact = !upperButton.overflow && !lowerButton.overflow;
  if (intact) {
    // The panel may spend more time preparing the next waveform after this
    // question is visible. Keep each new press that began in that interval.
    button_prompt::discardThrough(upperButton, visibleAt);
    button_prompt::discardThrough(lowerButton, visibleAt);
    activeGestureButton = nullptr;
    bufferedChord = upperButton.replayDown || lowerButton.replayDown;
    replayPageTaps = false;
  } else {
    clearButtonHistory();
  }
  interrupts();
  return intact;
}

bool takeLatchedPress(bool upper) {
  auto& button = upper ? upperButton : lowerButton;
  noInterrupts();
  const bool latched = button.pressLatched;
  clearButtonEdges(button);
  interrupts();
  return latched;
}

void powerOnPeripherals() {
  pinMode(PWR_HOLD_PIN, OUTPUT);
  digitalWrite(PWR_HOLD_PIN, HIGH);
  board.VBAT_POWER_ON();
  board.POWEER_EPD_ON();
  board.POWEER_Audio_ON();
  delay(200);
}

String localDayKey() {
  String local = utcToLocalDeviceLabel(currentUtcIso());
  return local.length() >= 10 && local != "time not set" ? local.substring(0, 10) : "";
}

bool hasQueuedAudio() {
  return syncQueueCounts().audio > 0;
}

bool waitingManualSync = false;
int activeSyncNote = -1;
InterruptedSyncResume interruptedSync;
bool recordBeforeResumingSync() {
#if PALA_STAGE3
  const bool archive = bluetoothArchiveWindowActive();
#else
  constexpr bool archive = false;
#endif
  if (state != STATE_IDLE || (!archive && !recordingSync.running() && !backlogSyncActive &&
      !usbSyncActive() && !bluetoothSyncActive() && !bluetoothHomeDeliveryOpen()) ||
      !::recordingRequestedDuringSync()) return false;
  RecordingWindow microphone;
  latchPriorityRecording(recordingPressTime());
  // The link may already have reset while REC was capturing. Its last offer
  // is a better resume point than the earlier Wi-Fi progress preview.
  const int transportNote = activeUsbOrBluetoothNote();
  if (recordingSync.running() && (transportNote > 0 || interruptedSync.preferred() <= 0))
    interruptedSync.interrupted(transportNote, activeSyncNote);
#if PALA_STAGE3
  if (recordingSync.running() && syncQueueReady()) recorderBacklogProgress.observe(static_cast<int>(noteIndex.size()));
#endif
  cancelUsbSync();
  stopBluetoothSync();
  takeBluetoothRecorderRecheck();
  stopWifi();
  clearLatchedPresses();
  captureMemory();
  return true;
}

void requestBacklogSync() {
  backlogRequestedAt = millis();
  backlogRequested = true;
  nextBackgroundAttemptAt = 0;
#if PALA_BRIDGE_DISCOVERY
  usbQueueChecked = false;
  triedPreferredBluetooth = false;
#endif
}

uint32_t homeRefreshStartedAt = 0;
constexpr uint32_t kHomeRefreshProbeMs = 35000;
bool homeRefreshProbing = false;
bool homeRefreshTriedBluetooth = false;
bool homeRefreshTriedWifi = false;

void requestManualHomeRefresh() {
  startManualHomeRefresh();
  homeRefreshProbing = false;
  homeRefreshTriedBluetooth = false;
  homeRefreshTriedWifi = false;
}

#if PALA_STAGE3
bool wifiAudioAccepted(int note) {
  const auto row = std::lower_bound(noteIndex.begin(), noteIndex.end(), note,
      [](const NoteEntry& entry, int id) { return entry.num < id; });
  return row != noteIndex.end() && row->num == note && row->processing;
}

bool manualRecordingRetry(int note) {
  return std::binary_search(manualRecordingRetries.begin(), manualRecordingRetries.end(), note) &&
         noteQueueState(note) == "retry";
}

bool awaitingNextWifiSync(int note) {
  return std::binary_search(wifiHandoffs.begin(), wifiHandoffs.end(), note);
}
#endif

void serviceConnectingLinks();
void showManualSyncConnecting(int total);

void beginRecordingSync(SyncTiming event) {
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("sync-request", static_cast<uint32_t>(event));
#endif
  const bool manualHome = PALA_RECORDER_FIRST && event == SyncTiming::Manual;
  if (manualHome && !waitingManualSync) {
#if PALA_RECORDER_FIRST
    retryRetainedRecorderWork();
#endif
    requestManualHomeRefresh();
  }
  if (!recordingSync.begin(palaSyncTiming(), event, lastActivityMs)) return;
#if PALA_STAGE3
  wifiHandoffs.clear();
  manualRecordingRetries.clear();
  if (manualHome) {
    for (const auto& row : noteIndex)
      if (row.processing || row.hasText) manualRecordingRetries.push_back(row.num);
  }
#endif
  const auto queue = syncQueueCounts();
  const bool queueReady = noteCatalogReady() && syncQueueReady();
#if PALA_STAGE3
  recorderBacklogProgress = {};
  if (queueReady) recorderBacklogProgress.observe(queue.audio + queue.organization);
#endif
  if (!queueReady || queue.audio || queue.organization) {
    requestBacklogSync();
    if (event == SyncTiming::Manual && !queueReady) {
      waitingManualSync = true;
      RecordingWindow microphone;
      showBacklogProcessing(0, 0, "CHECKING STORAGE", BacklogLink::Deferred, serviceConnectingLinks);
    }
  } else recordingSync.finish();
  if (manualHome && queueReady) showManualSyncConnecting(queue.audio + queue.organization);
}

void pollUsbBacklog() {
#if PALA_BRIDGE_DISCOVERY
  const bool dataCable = usbDataPresence.update(usb_serial_jtag_is_connected(), millis());
#if ARDUINO_USB_MODE && ARDUINO_USB_CDC_ON_BOOT
  const bool busReset = usbBusReset.exchange(false);
#else
  constexpr bool busReset = false;
#endif
  if ((!dataCable && usbDataConnected) || busReset) {
#if PALA_WIFI_TRIAL
    if (!dataCable && usbDataConnected) wifi_trial::detached();
#endif
    const bool wasProbing = backlogScreen.link == BacklogLink::Usb || backlogRequested;
    const bool resumeBacklog = resumeBacklogAfterUsbDetach(state == STATE_IDLE, usbSyncActive(), wasProbing);
    cancelUsbSync();
    // A reset starts a fresh USB pairing attachment even if SOF has resumed.
    noteUsbLinkChanged(false);
    usbSetupLine = "";
    discardUsbLine = false;
    // Discard the preceding session's retry deadline when the cable goes away.
    if (resumeBacklog && recordingSyncAllowed()) requestBacklogSync();
  }
  noteUsbLinkChanged(dataCable);
  if (dataCable && !usbDataConnected && state == STATE_IDLE && recordingSyncAllowed() && !bluetoothSyncActive() &&
      !bluetoothEnrollmentOpen()) {
    stopBluetoothSync();
    requestBacklogSync();
  }
  usbDataConnected = dataCable;
#endif
  handleUsbSetup();
}

void serviceConnectingLinks() {
  app_recovery::ProtectedWindow dispatch;
  // Only the transport pumps run during panel waits. They use the same loop
  // context as usual and never draw, including during authentication.
  pollUsbBacklog();
  if (usbSyncActive()) stopBluetoothSync();
  else pollBluetoothSync();
}

bool preferUsbForBacklog() {
#if PALA_BRIDGE_DISCOVERY
#if PALA_STAGE3
  if (usbSyncChallengePending()) return true;
#endif
  const uint32_t usbGraceMs = backlogScreen.manualConnecting ? 6500 : 3500;
  return backlogLink(usbSyncActive(), usbDataConnected,
                     backlogRequested && millis() - backlogRequestedAt < usbGraceMs,
                     WifiBacklog::Unchecked) == BacklogLink::Usb;
#else
  return false;
#endif
}

void readRecorderBacklogProgress(int& completed, int& total) {
#if PALA_STAGE3
  if (!syncQueueReady() || (!recordingSync.running() && !recorderBacklogProgress.total())) return;
  // The recorder's RAM index has one row per active SD job. Marking audio
  // accepted or saving its transcript keeps that row until it is resolved.
  recorderBacklogProgress.observe(static_cast<int>(noteIndex.size()));
  completed = recorderBacklogProgress.completed();
  total = recorderBacklogProgress.total();
#endif
}

void showBacklogLink(BacklogLink link, int completed, int total, bool authenticated = false,
                     bool recordingWork = true) {
  if (recordingWork) readRecorderBacklogProgress(completed, total);
  RecordingWindow microphone;
  backlogScreen = {link, completed, total, authenticated};
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("sync", static_cast<uint32_t>(link));
#endif
  showBacklogProcessing(completed, total, authenticated ? "SYNCING" : "CONNECTING",
                        link, serviceConnectingLinks);
}

void showBacklogStage(int completed, int total, const char* phase, bool recordingWork = true) {
  if (recordingWork) readRecorderBacklogProgress(completed, total);
  showBacklogProcessing(completed, total, phase, PALA_STAGE3 ? BacklogLink::Wifi : BacklogLink::Deferred);
}

bool recorderBacklogProgressChanged() {
  int completed = backlogScreen.completed, total = backlogScreen.total;
  readRecorderBacklogProgress(completed, total);
  return completed != backlogScreen.completed || total != backlogScreen.total;
}

void showManualProbe(BacklogLink probe) {
  if (backlogScreen.manualConnecting && backlogScreen.probe == probe) return;
  // A displayed probe must not claim the link or disable the USB grace period.
  backlogScreen.manualConnecting = true;
  backlogScreen.probe = probe;
  RecordingWindow microphone;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("sync", static_cast<uint32_t>(probe));
#endif
  showBacklogProcessing(backlogScreen.completed, backlogScreen.total,
                        probe == BacklogLink::Deferred ? "QUEUED" : "CONNECTING",
                        probe, serviceConnectingLinks);
}

void showManualSyncConnecting(int total) {
  backlogScreen = {BacklogLink::Deferred, 0, total};
#if PALA_BRIDGE_DISCOVERY
  showManualProbe(firstSyncProbe(usbDataConnected || usbSyncActive(), palaWifiEnabled() && palaHasWifi(),
                                 palaBluetoothEnabled() && notePeerCount() > 0, palaPreferBluetooth()));
#else
  showManualProbe(palaHasWifi() ? BacklogLink::Wifi : BacklogLink::Deferred);
#endif
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("panel-sync-connecting", note_display::lastPresentationVisibleAt());
#endif
}

void renderReadyHome() {
  app_recovery::SafeWindow home;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("home");
#endif
  owner_trace::WorkScope ownerWork(owner_trace::Work::Home);
  backlogScreen = {};
  const BatteryReading battery = readBattery();
#if PALA_STAGE3
  const int pending = recorderUnsubmittedAudioCount();
#else
  const int pending = pendingTranscriptionCount();
#endif
  showIdle(pending, battery.valid ? battery.percent : -1);
  displayedHomeDay = localDayKey();
  displayedHomeUsage = homeDeliveryCounts().codexAt(time(nullptr), palaPrefersWeeklyCodexLimit());
  nextHomeClockCheckAt = millis() + 60000UL;
}

void returnFromBackgroundSync() {
  RecordingWindow microphone;
  // Drop the transfer's input, then capture fresh presses as Home appears.
  clearLatchedPresses();
  idleInputArmed = false;
  renderReadyHome();
}

void returnToReady(HomeButtonInput input) {
  stopWifi();
  state = STATE_IDLE;
  idleInputArmed = false;
  resetActivity();
  // Back and similar actions belong to the previous screen. Edges captured
  // during the Home redraw are always retained.
  if (input == HomeButtonInput::Discard) clearLatchedPresses();
  renderReadyHome();
  audio_idle_suspend();
}

void returnToReady() {
  returnToReady(HomeButtonInput::Discard);
}

void browseAnswerPages(const String& answer, int sourceCount) {
  // The REC press that stopped speech belongs to playback, not navigation.
  // The caller has already displayed page one. Avoid another panel refresh.
  bool upperArmed = digitalRead(BTN_REC) == HIGH;
  const int pages = askAnswerPageCount(answer);
  int page = 0;
  bool lowerWasDown = digitalRead(BTN_PWR) == LOW;
  uint32_t closesAt = millis() + 15000UL;
  while (static_cast<int32_t>(millis() - closesAt) < 0) {
    if (digitalRead(BTN_REC) == HIGH) upperArmed = true;
    else if (upperArmed) {
      break;
    }
    const bool lowerDown = digitalRead(BTN_PWR) == LOW;
    if (lowerDown && !lowerWasDown) {
      page = (page + 1) % pages;
      showAskSpeakingPage(answer, sourceCount, page);
      closesAt = millis() + 15000UL;
    }
    lowerWasDown = lowerDown;
    delay(10);
  }
}

bool prepareWifiRadio() {
#if PALA_STAGE3
  // Keep an authenticated BLE owner intact. The caller can retry later.
  if (!releaseBluetoothForWifi()) return false;
  if (WiFi.getMode() != WIFI_OFF) return true;
  const auto internal = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  const auto dma = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("wifi-free", internal);
  traceDiagnostic("wifi-dma", dma);
#endif
  // RC18 used roughly 15 percentage points of internal heap to start
  // Wi-Fi. Keep a margin for HTTP, SD DMA buffers and the recorder.
  if (internal < 64 * 1024 || dma < 8 * 1024) {
    Serial.printf("[WiFi] insufficient heap: internal=%u dma=%u\n", unsigned(internal), unsigned(dma));
    return false;
  }
#endif
  return true;
}

bool connectConfiguredWifi(uint8_t attempts = 20, uint32_t budgetMs = 0) {
  if (!palaWifiEnabled() || !palaHasWifi()) return false;
  app_recovery::SafeWindow radio;
  if (!prepareWifiRadio()) return false;
  const uint32_t startedAt = millis();
  const auto hasTime = [&] {
    return (!budgetMs || millis() - startedAt < budgetMs) &&
           !((backlogSyncActive || budgetMs) && ::recordingRequestedDuringSync());
  };
  const auto checkClock = [&] {
    const uint32_t timeout = wifiFollowupBudget(budgetMs ? 1200 : 4000);
    if (timeout >= 600 && time(nullptr) < 1700000000) syncTimeFromNTP(timeout);
  };
  // Background processing may already have a healthy association. Calling
  // WiFi.begin again tears it down and adds an avoidable 1-3 second reconnect.
  if (WiFi.status() == WL_CONNECTED) {
    checkClock();
    return true;
  }
  WiFi.mode(WIFI_STA);

  // Reconnect to the last working network first. A full radio scan is only a
  // fallback for roaming between saved locations and hotspots.
  const String lastSsid = palaLastWifiSsid();
  int quickProfile = -1;
  for (int profile = 0; profile < palaWifiProfileCount(); profile++) {
    if (palaWifiProfile(profile).ssid == lastSsid) { quickProfile = profile; break; }
  }
  if (quickProfile < 0 && palaWifiProfileCount() > 0) quickProfile = 0;
  if (quickProfile >= 0) {
    const PalaWifiProfile quick = palaWifiProfile(quickProfile);
    // Association commonly needs a little over one second. Giving the known
    // network a short direct window is much faster than falling into a full
    // channel scan on every wake.
    const uint8_t quickAttempts = attempts < 10 ? attempts : 10;
    WiFi.mode(WIFI_STA);
    delay(60);
    WiFi.begin(quick.ssid.c_str(), quick.password.c_str());
    for (uint8_t attempt = 0; attempt < quickAttempts && hasTime() &&
         WiFi.status() != WL_CONNECTED; attempt++) delay(200);
    if (WiFi.status() == WL_CONNECTED) {
      { app_recovery::ProtectedWindow preferences; palaSetLastWifiSsid(quick.ssid); }
      checkClock();
      Serial.printf("[WiFi] quick reconnect: %s\n", quick.ssid.c_str());
      return true;
    }
    WiFi.disconnect(false);
    WiFi.mode(WIFI_STA);
    delay(80);
  }

  // Rank every saved network seen by the scan, then try all profiles. A scan
  // can occasionally miss an AP while its channel is busy; unseen profiles
  // remain valid fallbacks instead of silently falling back to profile zero.
  int profileRssi[PALA_MAX_WIFI_PROFILES];
  bool tried[PALA_MAX_WIFI_PROFILES];
  for (int profile = 0; profile < PALA_MAX_WIFI_PROFILES; profile++) {
    profileRssi[profile] = -2000;
    // A short direct attempt is only an optimization, not a final verdict.
    // Retry that profile after the scan as well; association can legitimately
    // take longer than the quick window.
    tried[profile] = false;
  }
  // The synchronous scan can occupy a whole channel sweep. Near the passive
  // deadline keep the remaining Home time for REC and the sleep frame.
  const int visible = hasTime() && wifiFollowupBudget(2000) >= 2000
      ? WiFi.scanNetworks(false, true, false, budgetMs ? 120 : 300) : 0;
  Serial.printf("[WiFi] scan found %d networks; %d profiles saved\n",
                visible, palaWifiProfileCount());
  for (int network = 0; network < visible; network++) {
    const String visibleSsid = WiFi.SSID(network);
    for (int profile = 0; profile < palaWifiProfileCount(); profile++) {
      const PalaWifiProfile saved = palaWifiProfile(profile);
      if (saved.ssid == visibleSsid)
        profileRssi[profile] = max(profileRssi[profile], static_cast<int>(WiFi.RSSI(network)));
    }
  }
  WiFi.scanDelete();

  const uint8_t perProfileAttempts = attempts < 4 ? 4 : (attempts < 8 ? attempts : 8);
  for (int pass = 0; pass < palaWifiProfileCount() && hasTime(); pass++) {
    int selectedProfile = -1;
    int strongestRssi = -3000;
    for (int profile = 0; profile < palaWifiProfileCount(); profile++) {
      if (!tried[profile] && profileRssi[profile] > strongestRssi) {
        strongestRssi = profileRssi[profile];
        selectedProfile = profile;
      }
    }
    if (selectedProfile < 0) break;
    tried[selectedProfile] = true;
    const PalaWifiProfile selected = palaWifiProfile(selectedProfile);
    if (!selected.ssid.length()) continue;
    Serial.printf("[WiFi] trying profile %d/%d: %s (%s)\n",
                  selectedProfile + 1, palaWifiProfileCount(), selected.ssid.c_str(),
                  strongestRssi > -2000 ? (String(strongestRssi) + " dBm").c_str() : "not seen");
    // scanNetworks()/disconnect() can leave ESP32 Arduino's STA interface
    // stopped even though the high-level mode still reports WIFI_STA.
    // Fully restart it for every profile before begin().
    stopWifi();
    delay(40);
    WiFi.mode(WIFI_STA);
    delay(80);
    WiFi.begin(selected.ssid.c_str(), selected.password.c_str());
    // A newly encountered router may need several seconds for DHCP. Keep the
    // short fallback for unseen profiles, but allow visible saved APs six seconds.
    const uint8_t associationAttempts = strongestRssi > -2000 ? 20 : perProfileAttempts;
    for (uint8_t attempt = 0;
         attempt < associationAttempts && hasTime() && WiFi.status() != WL_CONNECTED;
         ++attempt) delay(300);
    if (WiFi.status() == WL_CONNECTED) {
      { app_recovery::ProtectedWindow preferences; palaSetLastWifiSsid(selected.ssid); }
      checkClock();
      Serial.printf("[WiFi] connected: %s\n", selected.ssid.c_str());
      return true;
    }
    Serial.printf("[WiFi] profile failed: %s status=%d\n",
                  selected.ssid.c_str(), static_cast<int>(WiFi.status()));
  }
  stopWifi();
  Serial.println("[WiFi] no saved profile connected");
  return false;
}

int processPendingMemories(int preferredNote, int maxNotes, bool exactNoteOnly, bool retryNow) {
  const uint8_t attempts = palaBackgroundNetworkMode() ? 8 : 20;
  if (!(PALA_MAC_BRIDGE || palaHasOpenAiKey()) || !connectConfiguredWifi(attempts)) {
    stopWifi();
    return 0;
  }
  const int processed = processPendingNotes(preferredNote, maxNotes, exactNoteOnly, retryNow);
  // Keep one stable Wi-Fi/TLS environment while the background queue still
  // has work. Rapid WIFI_OFF -> reconnect cycles produced invalid sockets on
  // the ESP32-S3. Foreground actions still shut Wi-Fi down immediately.
  if (!palaBackgroundNetworkMode()) stopWifi();
  return processed;
}

bool refreshCompanionConnection() {
  const bool available = companionUsesHotspot ? (WiFi.getMode() & WIFI_AP) != 0
                                              : WiFi.status() == WL_CONNECTED;
  const IPAddress ip = !available ? IPAddress() : companionUsesHotspot ? WiFi.softAPIP() : WiFi.localIP();
  const String address = ip == IPAddress() ? String() : ip.toString();
  const String network = address.isEmpty() ? String() : companionUsesHotspot ? WiFi.softAPSSID() : WiFi.SSID();
  String hostname;
#if PALA_RECORDER_FIRST
  if (!address.isEmpty() && !companionUsesHotspot) hostname = companionLocalAddress();
#endif
  const bool changed = transferUrl != address || companionNetworkName != network || transferHostname != hostname;
  transferHostname = hostname;
  transferUrl = address;
  companionNetworkName = network;
  return changed;
}

void enterCompanion() {
  app_recovery::SafeWindow companion;
  if (!palaWifiEnabled()) {
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("companion-wifi-off");
#endif
    showError("WI-FI OFF");
    delay(1000);
    returnToReady();
    return;
  }
  resetActivity();
  state = STATE_TRANSFER;
  companionControls.reset();
  companionGestureStartedAt.reset();
  clearLatchedPresses();
  companionDisplay = {};
  companionDisplay.updateBattery(millis(), readBattery().percent);
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("companion-connecting");
#endif
  showTransferConnecting(companionDisplay.batteryPercent());
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("panel-connecting", note_display::lastPresentationVisibleAt());
#endif

  // A disconnected Settings link may still be advertising for reconnection.
  // Only an explicit Companion gesture retires that idle window.
  if (!bluetoothSyncActive() && !bluetoothEnrollmentOpen()) stopBluetoothSync();
  companionUsesHotspot = !connectConfiguredWifi(12);
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("companion-station", !companionUsesHotspot);
#endif
  companionApPassword = "";
  if (companionUsesHotspot) {
    stopWifi();
    if (!prepareWifiRadio()) {
      showError("WI-FI BUSY");
      delay(1000);
      returnToReady();
      return;
    }
    WiFi.mode(WIFI_AP);
    const String accessPointName = palaNoteName() + "-Note";
    char password[9];
    // Generate a fresh setup password independent of the public device name.
    snprintf(password, sizeof(password), "%08lX", static_cast<unsigned long>(esp_random()));
    companionApPassword = password;
    const bool hotspotReady = WiFi.softAP(accessPointName.c_str(), companionApPassword.c_str());
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("companion-hotspot", hotspotReady);
#endif
    if (!hotspotReady) {
      showError("WIFI ERROR");
      delay(1400);
      returnToReady();
      return;
    }
  } else {
    syncTimeFromNTP(5000);
  }

  setupTransferServer();
  transferServer.begin();
  transferServerActive = true;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("companion-http-up");
#endif
#if PALA_RECORDER_FIRST
  if (!companionUsesHotspot) {
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("companion-mdns-start");
#endif
    startCompanionMdns();
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("companion-mdns-done");
#endif
  }
#endif
  refreshCompanionConnection();
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("companion-address-ready", !transferUrl.isEmpty());
#endif
  nextCompanionNetworkCheckAt = millis() + 1000;
  redrawCompanionHome(false);
}

void leaveCompanion() {
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("companion-exit");
#endif
  setupRequired = (!palaHasWifi() && !PALA_BRIDGE_DISCOVERY) || !(PALA_MAC_BRIDGE || palaHasOpenAiKey());
  soundBack();
  stopTransferMode();
  companionControls.reset();
  companionGestureStartedAt.reset();
  companionApPassword = "";
  companionNetworkName = "";
  state = STATE_IDLE;
  idleInputArmed = false;
  clearLatchedPresses();
  resetActivity();
  renderReadyHome();
  clearLatchedPresses();
}

void redrawCompanionHome(bool adjustingVolume) {
  const CompanionLink link = transferUrl.isEmpty() ? CompanionLink::Offline
      : companionUsesHotspot ? CompanionLink::Hotspot : CompanionLink::Wifi;
  const int overlay = adjustingVolume || companionDisplay.volumeVisible() ? palaPlaybackVolume() : -1;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("companion", static_cast<uint32_t>(link));
#endif
  showTransferMode(link, companionNetworkName, transferUrl, transferHostname, companionApPassword,
                   companionDisplay.batteryPercent(), overlay);
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("panel-companion", note_display::lastPresentationVisibleAt());
#endif
  // Start the visible interval after the e-paper refresh finishes.
  if (adjustingVolume) companionDisplay.showVolume(millis());
}

// An error on A must remain visible after an immediately following take B.
bool previousRecordingFailed = false;

bool saveHeldRecording(uint32_t recEdge) {
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnosticScreen("rec");
#endif
  // A still-pending modal must be presented again after REC or a storage error.
  redrawRestartPrompt = true;
  pairingView = PairingView::None;
  const uint32_t edge = recordingEdgeForSave(recEdge);
  if (!pendingPriorityRecording() && recordingSpaceLow()) refreshRecordingSpace();
  if (!pendingPriorityRecording() && recordingSpaceLow()) {
    showError("STORAGE FULL");
    delay(1600);
    returnToReady();
    return false;
  }
  RecordingSaveWindow saving(edge);
  state = STATE_RECORDING;
  palaSoundSetEnabled(false);
#if PALA_RECORDER_FIRST
  String capturedUtc = capture_clock::captureUtc(captureEpochAtRec(edge)).c_str();
#else
  String capturedUtc = currentUtcIso();
#endif
  bool preempted = false;
  const bool owned = takePriorityRecording(capturedUtc, preempted, edge);
  const bool recorded = owned && (preempted || record(capturedUtc, edge));
  // Keep the writer gate through publication so an elected follow-up cannot
  // change lastRecNum while this take's tag and trace are being committed.
  const bool saved = recorded && (preempted || saveTag(lastRecNum, "Inbox", capturedUtc));
  finishRecordingSave(edge, saved);
#if PALA_STAGE2_BENCH
  if (saved && lastRecNum > 0) stage2::captureArchived(edge, lastRecNum);
#endif
  portENTER_CRITICAL(&recordingButtonLock);
  const bool consumedStop = haveHandsFreeStop && handsFreeCapture == edge;
  const auto stoppedAt = handsFreeStoppedAt;
  portEXIT_CRITICAL(&recordingButtonLock);
  if (consumedStop) {
    noInterrupts();
    settleButtonEdge(upperButton,millis());
    settleButtonEdge(lowerButton,millis());
    button_prompt::discardThrough(upperButton,stoppedAt);
    button_prompt::discardThrough(lowerButton,stoppedAt);
    if (int32_t(upperButton.lastDownAt-stoppedAt)<=0) upperButton.pressLatched=false;
    if (int32_t(lowerButton.lastDownAt-stoppedAt)<=0) lowerButton.pressLatched=false;
    bufferedChord=false;
    activeGestureButton=nullptr;
    interrupts();
  } else if (recorded) takeLatchedPress(false);
  if (!newerRecordingPending(edge)) refreshRecordingSpace();
  const bool finalFeedback = saving.closeIfNoFollowup();
  releaseRecordingPriority();
  if (!finalFeedback) {
    previousRecordingFailed |= !saved;
    return saved;
  }

  palaSoundSetEnabled(true);
  if (saved) {
    soundSaved();
#if PALA_STAGE2_BENCH
    stage2::releaseEvent(edge, "saved_request", millis());
#endif
    showSaved(lastRecNum, edge);
#if PALA_STAGE2_BENCH
    if (note_display::latestCapture(edge) && note_display::lastPresentationOk())
      stage2::releaseEvent(edge, "saved_idle", note_display::lastPresentationVisibleAt());
#endif
    delay(350);
  } else {
    showError(recorded ? "STORAGE FULL" : "RECORD AGAIN");
    delay(1300);
  }
  if (previousRecordingFailed) {
    previousRecordingFailed = false;
    showError("PRIOR SAVE FAILED");
    delay(1300);
  }
  if (takeRecordingQueueFull()) {
    showError("REC QUEUE FULL");
    delay(1300);
  }
  returnToReady(HomeButtonInput::Preserve);
  return saved;
}

void captureMemory(uint32_t recEdge) {
  app_recovery::ProtectedWindow save;
  portENTER_CRITICAL(&recordingButtonLock);
  const bool stopEdge = haveHandsFreeStop && recEdge == handsFreeUpperStop;
  portEXIT_CRITICAL(&recordingButtonLock);
  if (!pendingPriorityRecording() && (stopEdge || recordingEdgeHandled(recEdge))) return;
  recordingSync.pauseForRecording();
  backlogRequested = false;
  backlogSyncActive = false;
  backlogSyncTotal = 0;
  do {
    if (saveHeldRecording(recEdge)) afterRecordingSyncPending = true;
  } while (pendingPriorityRecording());
  // An existing request resumes even if attempting the new recording failed.
  // A new AfterRecording event waits for Home to finish classifying gestures.
  if (recordingSync.resumeAfterRecording(palaSyncTiming(), lastActivityMs))
    requestBacklogSync();
}

void captureMemory() {
  captureMemory(recordingPressTime());
}

void askBrain() {
  app_recovery::ProtectedWindow voice;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("ask-kubo");
#endif
  if (!palaHasWifi() || !(PALA_MAC_BRIDGE || palaHasOpenAiKey())) {
    enterCompanion();
    return;
  }

  state = STATE_ASKING;
  constexpr const char* kQuestionPath = NOTES_DIR "/.ask.wav";
  constexpr const char* kAnswerPath = NOTES_DIR "/.pala-answer.wav";

  palaSoundSetEnabled(false);
  const bool recorded = recordQuestion(kQuestionPath, BTN_PWR);
  palaSoundSetEnabled(true);
  if (!recorded) {
    showError("ASK AGAIN");
    delay(1200);
    returnToReady();
    return;
  }

  showAskProgress("CONNECTING", nullptr);
  if (!connectConfiguredWifi()) {
    stopWifi();
    showError("NO WIFI");
    delay(1400);
    returnToReady();
    return;
  }

#if PALA_BRIDGE_DISCOVERY
  if (wifiBridgeTranscriptionOnly()) {
    stopWifi();
    showError("PROCESSING OFF");
    delay(1400);
    returnToReady();
    return;
  }
#endif

  String question;
  String answer;
  std::vector<int> sources;
  showAskProgress("DECODING", "YOUR QUESTION");
  const bool questionReady = transcribeQuestion(kQuestionPath, question);
#if PALA_STAGE3
  if (pendingPriorityRecording()) {
    returnToReady(HomeButtonInput::Preserve);
    return;
  }
#endif
  if (!questionReady) {
    stopWifi();
    showError("ASK AGAIN");
    delay(1400);
    returnToReady();
    return;
  }
#if PALA_STAGE3
  showAskProgress("SEARCHING", nullptr);
  const bool answered = requestKuboAnswer(question, answer);
#else
  bool answered = false;
  int taskSource = -1;
  if (applyBrainTaskCommand(question, answer, taskSource)) {
    answered = true;
    if (taskSource >= 0) sources.push_back(taskSource);
  } else if (answerAgendaQuestion(question, answer, sources)) {
    answered = true;
    // Date-sensitive agenda questions are answered from the same local source
    // as the Today screen, avoiding broad semantic matches from other days.
  } else {

  // If the newest capture has not completed its background transcription yet,
  // transcribe only that one. Raw transcripts are immediately searchable; Ask
  // never waits for the complete organization or embedding backlog.
  String recentQuestion = question;
  recentQuestion.toLowerCase();
  const bool asksForNewest = recentQuestion.indexOf("gerade") >= 0 ||
                             recentQuestion.indexOf("eben") >= 0 ||
                             recentQuestion.indexOf("zuletzt") >= 0 ||
                             recentQuestion.indexOf("latest") >= 0 ||
                             recentQuestion.indexOf("most recent") >= 0;
  if (asksForNewest && !noteIndex.empty() && !noteIndex.back().hasText) {
    const int newest = noteIndex.back().num;
    char newestPath[64];
    monthly_recordings::path(newestPath, sizeof(newestPath), NOTES_DIR, newest, "wav");
    showAskProgress("PREPARING", "LATEST THOUGHT");
    transcribe(String(newestPath), newest);
  }
    showAskProgress("SEARCHING", "YOUR MEMORY");
    answered = answerFromBrain(question, answer, sources);
  }
#endif

#if PALA_STAGE3
  // REC can win in the same pass that the final network byte arrives.
  if (pendingPriorityRecording()) {
    returnToReady(HomeButtonInput::Preserve);
    return;
  }
#endif
  if (!answered) {
    stopWifi();
    showError("NO ANSWER");
    delay(1400);
    returnToReady();
    return;
  }

#if PALA_PRIVATE_DIAGNOSTICS
  Serial.printf("[Ask] %s\n[Answer] %s\n", question.c_str(), answer.c_str());
#endif
  showAskProgress("BUILDING", "VOICE");
  uint32_t interruptedRecEdge = 0;
  const bool speechReady = playBrainSpeech(answer, kAnswerPath, static_cast<int>(sources.size()),
                                         true, &interruptedRecEdge);
  if (interruptedRecEdge) {
    clearLatchedPresses();
    captureMemory(interruptedRecEdge);
    return;
  }
  if (!speechReady) {
    stopWifi();
    showError("VOICE FAILED");
    delay(1000);
    showAskSpeaking(answer, static_cast<int>(sources.size()));
  }
  stopWifi();
  browseAnswerPages(answer, static_cast<int>(sources.size()));
  returnToReady();
}

void playDailyBriefing() {
  if (!palaHasWifi() || !(PALA_MAC_BRIDGE || palaHasOpenAiKey())) {
    enterCompanion();
    return;
  }
  state = STATE_ASKING;
  constexpr const char* kBriefingPath = NOTES_DIR "/.pala-briefing.wav";
  showAskProgress("CONNECTING", "TODAY");
  if (!connectConfiguredWifi()) {
    stopWifi();
    showError("NO WIFI");
    delay(1400);
    returnToReady();
    return;
  }
  showAskProgress("THINKING", "DAILY BRIEF");
  String answer;
  int tasks = 0, events = 0;
  if (!buildDailyBriefing(answer, tasks, events)) {
    stopWifi();
    showError("BRIEF FAILED");
    delay(1400);
    returnToReady();
    return;
  }
  Serial.printf("[Briefing] %d tasks, %d events; answer=%u characters\n", tasks, events, answer.length());
  showAskProgress("BUILDING", "VOICE");
  const bool speechReady = playBrainSpeech(answer, kBriefingPath, tasks + events, true);
  if (!speechReady) {
    stopWifi();
    showError("VOICE FAILED");
    delay(1000);
    showAskSpeaking(answer, tasks + events);
  }
  stopWifi();
  browseAnswerPages(answer, tasks + events);
  returnToReady();
}

void playWeeklyBriefing() {
  if (!palaHasWifi() || !(PALA_MAC_BRIDGE || palaHasOpenAiKey())) {
    enterCompanion();
    return;
  }
  state = STATE_ASKING;
  constexpr const char* kBriefingPath = NOTES_DIR "/.pala-weekly.wav";
  showAskProgress("CONNECTING", "THIS WEEK");
  if (!connectConfiguredWifi()) {
    stopWifi();
    showError("NO WIFI");
    delay(1400);
    returnToReady();
    return;
  }
  showAskProgress("THINKING", "WEEKLY BRIEF");
  String answer;
  int tasks = 0, events = 0;
  if (!buildWeeklyBriefing(answer, tasks, events)) {
    stopWifi();
    showError("BRIEF FAILED");
    delay(1400);
    returnToReady();
    return;
  }
  showAskProgress("BUILDING", "VOICE");
  const bool speechReady = playBrainSpeech(answer, kBriefingPath, tasks + events, true);
  if (!speechReady) {
    stopWifi();
    showError("VOICE FAILED");
    delay(1000);
    showAskSpeaking(answer, tasks + events);
  }
  stopWifi();
  browseAnswerPages(answer, tasks + events);
  returnToReady();
}

void showAgendaPage() {
#if PALA_STAGE3
  if (displayPageIndex == kWorkspaceSavedItemsPage) {
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnosticScreen("saved-items", agendaPage);
#endif
    showWorkspaceSavedItems(agendaPage);
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("panel-saved-items", note_display::lastPresentationVisibleAt());
#endif
    agendaShownAt = millis();
    return;
  }
#endif
#if PALA_WORKSPACE_CALENDAR
  if (displayPageIndex == kWorkspaceCalendarPage) {
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnosticScreen("calendar", agendaPage);
#endif
    showWorkspaceCalendar(agendaPage);
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("panel-calendar", note_display::lastPresentationVisibleAt());
#endif
    agendaShownAt = millis();
    return;
  }
#endif
  if (displayPageIndex < 0) {
    showTodayAgenda(true, agendaPage, AgendaNavigation::EventsShortcut);
  } else {
    const auto page = static_cast<DisplayPage>(activeDisplayPages[displayPageIndex]);
#if PALA_STAGE3 && PALA_WORKSPACE_CALENDAR
    const bool morePages = nextMonthDisplayPageIndex(activeDisplayPages.c_str(), displayPageIndex) >= 0;
#else
    const bool morePages = nextDisplayPageIndex(activeDisplayPages.c_str(), displayPageIndex) >= 0;
#endif
    if (page == DisplayPage::Tasks || page == DisplayPage::Events) {
      const auto navigation = morePages ? AgendaNavigation::MoreDisplayPages : AgendaNavigation::LastDisplayPage;
      showTodayAgenda(page == DisplayPage::Events, agendaPage, navigation);
    } else {
      const int offset = page == DisplayPage::CurrentMonth ? 0 : page == DisplayPage::NextMonth ? 1 : 2;
      showCalendarMonth(offset, morePages);
    }
  }
  agendaShownAt = millis();
}

void returnFromAgenda() {
  resetTodayAgenda();
  returnToReady(HomeButtonInput::Preserve);
  // A sequence entered while paging remains navigation through Home.
  replayPageTaps = buttonInputPending(upperButton) || buttonInputPending(lowerButton);
}

void advanceDisplayPage(bool fromHome) {
#if PALA_STAGE3 && PALA_WORKSPACE_CALENDAR
  if (fromHome) {
    activeDisplayPages = palaDisplayPages();
    displayPageIndex = -1;
  }
  const int next = nextMonthDisplayPageIndex(activeDisplayPages.c_str(), displayPageIndex);
  displayPageIndex = next >= 0 ? next : kWorkspaceCalendarPage;
#else
#if PALA_WORKSPACE_CALENDAR
  if (fromHome) {
    displayPageIndex = kWorkspaceCalendarPage;
    agendaPage = 0;
    state = STATE_AGENDA;
    showAgendaPage();
    return;
  }
#endif
  if (PALA_RECORDER_FIRST) return;
  if (fromHome) {
    resetTodayAgenda();
    activeDisplayPages = palaDisplayPages();
    displayPageIndex = -1;
  }

  const int next = nextDisplayPageIndex(activeDisplayPages.c_str(), displayPageIndex,
                                       palaDisplayPagesWrap());
  if (next == displayPageIndex) return;
  displayPageIndex = next;
  if (displayPageIndex < 0) {
    if (!fromHome) returnFromAgenda();
    return;
  }
#endif
  state = STATE_AGENDA;
  agendaPage = 0;
  showAgendaPage();
}

void enterAquarium() {
  stopBluetoothSync();
  stopWifi();
  clearLatchedPresses();
  state = STATE_AQUARIUM;
  aquarium.open(millis());
  aquariumChord = false;
  lastAquariumFrame = -1;
}

void handleAquarium() {
  app_recovery::SafeWindow animation;
  const uint32_t now = millis();
  if (bothButtonsDown()) aquariumChord = true;
  if (aquariumChord) {
    clearLatchedPresses();
    if (bothButtonsUp()) aquariumChord = false;
  } else {
    // Classify the timestamped input before drawing the next frame. The game
    // queues the resulting commands even when its current animation is busy.
    for (;;) {
      const auto input = pollBufferedButtons(2, 2);
      if (input.action == ButtonAction::None) break;
      const bool accepted = input.upper ? aquarium.upper(input.action, now)
                                        : aquarium.lower(input.action, now);
      if (accepted) resetActivity();
    }
  }
  aquarium.advance(now, buttonInputPending(upperButton) || buttonInputPending(lowerButton));
  if (aquarium.scene == AquariumScene::Closed) {
    returnToReady();
    return;
  }

  // The panel is the pacing limit. Skip late frames, never replay a backlog.
  if (lastAquariumFrame >= 0 && now - lastAquariumPaintAt < 170) return;
  const int frame = aquariumFrame(aquarium.scene, aquarium.reef, now - aquarium.since);
  if (frame == lastAquariumFrame) return;
  if (!showAquariumFrame(frame, pollUsbBacklog)) {
    Serial.println("Aquarium frame unavailable");
    returnToReady();
    return;
  }
  lastAquariumFrame = frame;
  lastAquariumPaintAt = now;
  if (aquarium.scene == AquariumScene::Peek) aquarium.since = millis();
}

CompanionEntry pollCompanionEntry() {
  // Snapshot both switches and their latest press edges together. A display
  // refresh can hide an entire release and re-press from the foreground.
  noInterrupts();
  const bool upper = upperButton.rawDown;
  const bool lower = lowerButton.rawDown;
  const uint32_t upperAt = upperButton.lastDownAt;
  const uint32_t lowerAt = lowerButton.lastDownAt;
  const uint32_t now = millis();
  if ((upper && lower) || (companionGestureStartedAt && !upper && !lower)) clearButtonHistory();
  interrupts();

  if (upper && lower) {
    const uint32_t overlap = std::min<uint32_t>(now - upperAt, now - lowerAt);
    if (!companionGestureStartedAt || overlap < now - *companionGestureStartedAt) {
      // Only a continuous hold counts. Do not count time on the previous screen.
      companionGestureStartedAt = companionGestureStartedAt ? now - overlap : now;
#if PALA_STAGE3_DIAGNOSTICS
      traceDiagnostic("chord-start");
#endif
    }
    const uint32_t held = now - *companionGestureStartedAt;
    if (held < COMPANION_HOLD_MS) return CompanionEntry::Tracking;
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("chord-long", held);
#endif
    companionGestureStartedAt.reset();
    return CompanionEntry::Held;
  }

  if (!companionGestureStartedAt) return CompanionEntry::None;
  // Suppress a stray single-button action until both buttons are up.
  if (upper || lower) return CompanionEntry::Tracking;
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("chord-release", now - *companionGestureStartedAt);
#endif
  companionGestureStartedAt.reset();
  return CompanionEntry::Released;
}

void handleIdle() {
  app_recovery::SafeWindow home;
  if (!idleInputArmed) {
    // Fresh edges captured during a Home refresh belong to Home.
    if (upperButton.pressLatched || lowerButton.pressLatched) idleInputArmed = true;
    else {
      if (bothButtonsUp()) idleInputArmed = true;
      return;
    }
  }

  const auto chord = pollCompanionEntry();
  if (chord == CompanionEntry::Tracking) return;
  if (chord == CompanionEntry::Held) {
    soundSelect();
    enterCompanion();
    return;
  }
  if (chord == CompanionEntry::Released) {
    resetActivity();
    if (bluetoothEnrollmentAvailable()) {
      stopBluetoothSync();
      if (!startBluetoothEnrollment()) {
        showError("BT UNAVAILABLE");
        renderReadyHome();
      }
    }
    return;
  }

  if (upperButton.pressLatched || lowerButton.pressLatched) resetActivity();

  if (replayPageTaps && !buttonInputPending(upperButton) && !buttonInputPending(lowerButton)) {
    replayPageTaps = false;
  }
  const uint8_t tapLimit = replayPageTaps ? 1 : 3;
  const auto input = pollBufferedButtons(tapLimit, tapLimit);
#if PALA_STAGE3_DIAGNOSTICS
  if (input.action != ButtonAction::None)
    traceDiagnostic(input.upper ? "upper-gesture" : "lower-gesture", static_cast<uint32_t>(input.action));
#endif
  if (input.upper) {
    switch (input.action) {
      case ButtonAction::Single: advanceDisplayPage(true); break;
      case ButtonAction::Double:
        takeLatchedPress(false);
        if (!PALA_RECORDER_FIRST) playDailyBriefing();
        break;
      case ButtonAction::Triple:
        beginRecordingSync(SyncTiming::Manual);
        break;
      case ButtonAction::Hold:
        if (liveButtonHold(upperButton, BTN_REC)) {
          // Recording wins over unfinished clicks on Home.
          takeLatchedPress(false);
          captureMemory();
        }
        break;
      case ButtonAction::None: break;
    }
    return;
  }
  switch (input.action) {
    case ButtonAction::None: break;
    case ButtonAction::Single:
#if PALA_WAV_TIMING && !PALA_STAGE3_TRIAL
      // Let the operator start a boot trial from Home with the logger already attached.
      requestNoteRestart(NoteRestartMode::Restart);
      break;
#endif
#if PALA_STAGE3
      state = STATE_AGENDA;
      displayPageIndex = kWorkspaceSavedItemsPage;
      agendaPage = 0;
      showAgendaPage();
      break;
#endif
      if (PALA_RECORDER_FIRST) break;
#if PALA_BRIDGE_DISCOVERY
      if (palaDisplayPages().indexOf(static_cast<char>(DisplayPage::Events)) < 0) break;
#endif
      state = STATE_AGENDA;
      displayPageIndex = -1;
      agendaPage = 0;
      resetTodayAgenda();
      showAgendaPage();
      break;
    case ButtonAction::Double:
      if (!PALA_RECORDER_FIRST) playWeeklyBriefing();
      break;
    case ButtonAction::Triple:
      if (!backlogSyncActive && backlogScreen.link == BacklogLink::Deferred) enterAquarium();
      break;
    case ButtonAction::Hold:
#if PALA_STAGE3
      if (liveButtonHold(lowerButton, BTN_PWR)) askBrain();
#else
      if (!PALA_RECORDER_FIRST && liveButtonHold(lowerButton, BTN_PWR)) askBrain();
#endif
      break;
  }
}

void handleAgenda() {
  app_recovery::SafeWindow agenda;
  const auto chord = pollCompanionEntry();
  if (chord == CompanionEntry::Tracking) return;
  if (chord == CompanionEntry::Held) {
    enterCompanion();
    return;
  }
  if (chord == CompanionEntry::Released) {
    agendaShownAt = millis();
    return;
  }

  if (upperButton.pressLatched || lowerButton.pressLatched) agendaShownAt = millis();
  const auto input = pollBufferedButtons(1, 1);
  if (input.action == ButtonAction::None) {
    if (!buttonInputPending(upperButton) && !buttonInputPending(lowerButton) &&
        millis() - agendaShownAt >= 30000UL) returnToReady();
    return;
  }
  const auto& button = input.upper ? upperButton : lowerButton;
  const int pin = input.upper ? BTN_REC : BTN_PWR;
  if (input.action == ButtonAction::Hold && !liveButtonHold(button, pin)) return;

  resetActivity();
#if PALA_STAGE3
  if (displayPageIndex == kWorkspaceSavedItemsPage) {
    if (input.upper && input.action == ButtonAction::Hold) {
      captureMemory();
    } else if (input.upper && agendaPage + 1 < workspaceSavedItemsPages()) {
      ++agendaPage;
      showAgendaPage();
    } else if (!input.upper || palaDisplayPagesWrap()) {
      returnFromAgenda();
    }
    return;
  }
#endif
#if PALA_WORKSPACE_CALENDAR
  if (displayPageIndex == kWorkspaceCalendarPage) {
    if (input.upper && input.action == ButtonAction::Hold) {
      captureMemory();
    } else if (input.upper && agendaPage + 1 < workspaceCalendarPages()) {
      ++agendaPage;
      showAgendaPage();
#if PALA_STAGE3
    } else if (input.upper) {
      displayPageIndex = kWorkspaceSavedItemsPage;
      agendaPage = 0;
      showAgendaPage();
#endif
    } else {
      returnFromAgenda();
    }
    return;
  }
#endif
  if (input.upper && displayPageIndex >= 0) {
    if (input.action == ButtonAction::Hold) {
      captureMemory();
      return;
    }
    const auto page = static_cast<DisplayPage>(activeDisplayPages[displayPageIndex]);
    if ((page == DisplayPage::Tasks || page == DisplayPage::Events) &&
        agendaPage + 1 < todayAgendaPageCount(page == DisplayPage::Events)) {
      ++agendaPage;
      showAgendaPage();
    } else {
      advanceDisplayPage(false);
    }
  } else if (!input.upper && displayPageIndex < 0 && agendaPage + 1 < todayAgendaPageCount(true)) {
    ++agendaPage;
    showAgendaPage();
  } else {
    returnFromAgenda();
  }
}

#if PALA_BRIDGE_DISCOVERY
bool yieldBacklogToUsb() {
  if (!preferUsbForBacklog()) return false;
  stopWifi();
  backlogSyncActive = false;
  backlogSyncTotal = 0;
  return true;
}
#endif

#if PALA_BRIDGE_DISCOVERY
bool startBacklogBluetooth(uint32_t retryDelay) {
  if (!startBluetoothSync()) return false;
  backlogSyncActive = false;
  backlogSyncTotal = 0;
  nextBackgroundAttemptAt = millis() + retryDelay;
  // The peer supplies its processing capabilities after authentication.
  showBacklogLink(BacklogLink::Bluetooth, 0, 0);
  return true;
}
#endif

void handleBackgroundBrain(const IdleSleepPolicy& sleep) {
  RecordingWindow microphone;
  // Do not launch another network stage after the sleep budget has expired.
  // A stage already running is allowed to finish and save its result safely.
  const auto sleepDue = [&] {
    return !recordingSync.permits(palaSyncTiming(), millis(), lastActivityMs, sleep);
  };
  if (sleepDue() || !noteCatalogReady() || !syncQueueReady()) return;
  if ((!palaHasWifi() && !PALA_BRIDGE_DISCOVERY) || !(PALA_MAC_BRIDGE || palaHasOpenAiKey())) return;
  if (nextBackgroundAttemptAt && static_cast<int32_t>(millis() - nextBackgroundAttemptAt) < 0) return;
  if (!backlogRequested && millis() - lastActivityMs < BACKGROUND_IDLE_MS) return;
  if (!bothButtonsUp()) return;
#if PALA_BRIDGE_DISCOVERY
  // Give the Windows watcher a full poll interval plus time to authenticate.
  if (preferUsbForBacklog()) {
    if (!usbQueueChecked) {
      usbQueueChecked = true;
      const int total = pendingTranscriptionCount();
      if (total > 0 && !backlogScreen.manualConnecting) showBacklogLink(BacklogLink::Usb, 0, total);
    }
    return;
  }
#endif
  backlogRequested = false;
  const auto counts = syncQueueCounts();
  int pendingBefore = counts.audio + counts.organization;
  int indexingNote = -1;
  // Optional search maintenance must never extend the normal sleep window.
  if (pendingBefore == 0 && millis() - lastActivityMs < sleep.homeMs) {
    visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
      if (entry.kind != SyncQueueKind::Embedding || !noteQueueRetryDue(entry.note)) return true;
      indexingNote = entry.note;
      pendingBefore = 1;
      return false;
    });
  }
  if (pendingBefore == 0) {
    recordingSync.finish();
    stopWifi();
    if (backlogSyncActive) {
      showBacklogStage(backlogSyncTotal, backlogSyncTotal, "DONE");
      delay(900);
      backlogSyncActive = false;
      backlogSyncTotal = 0;
      returnFromBackgroundSync();
    } else if (backlogScreen.link != BacklogLink::Deferred) {
      renderReadyHome();
    }
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
    return;
  }

  // Never perform an invisible network operation behind an apparently idle
  // home screen. Pick the exact durable item this pass will work on and show
  // its real stage before a TLS request can temporarily occupy the device.
  int visibleNote = indexingNote;
  const int resumeSyncNote = interruptedSync.preferred();
  const char* visiblePhase = "REMEMBERING";
  // Continue the interrupted note before rotating to another runnable entry.
  static int queueCursor = 0;
  if (indexingNote < 0) {
    const auto select = [&](const SyncQueueEntry& entry) {
#if PALA_STAGE3
      if (awaitingNextWifiSync(entry.note) || !recordingWorkDue(entry.note)) return false;
#else
      if (!noteQueueRetryDue(entry.note)) return false;
#endif
      if (entry.kind == SyncQueueKind::Embedding) return false;
      visibleNote = entry.note;
      visiblePhase = entry.kind == SyncQueueKind::Audio ? "DECODING" : "UNDERSTANDING";
      return true;
    };
    if (resumeSyncNote > 0) {
      visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
        if (entry.note < resumeSyncNote) return true;
        if (entry.note == resumeSyncNote) select(entry);
        return false;
      });
    }
#if PALA_STAGE3
    if (visibleNote < 0 && !manualRecordingRetries.empty()) {
      visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
        return !std::binary_search(manualRecordingRetries.begin(), manualRecordingRetries.end(), entry.note) ||
               !select(entry);
      });
    }
#endif
    if (visibleNote < 0) {
      visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
        return entry.note <= queueCursor || !select(entry);
      });
    }
    if (visibleNote < 0 && queueCursor > 0) {
      visitSyncQueue(false, [&](const SyncQueueEntry& entry) { return !select(entry); });
    }
    if (visibleNote > 0) queueCursor = visibleNote;
  }
#if PALA_BRIDGE_DISCOVERY
  // Wi-Fi backoff can leave no runnable Wi-Fi stage. A paired Bridge can still
  // fetch the same WAV over Bluetooth if the Wi-Fi Bridge is unavailable.
#if PALA_STAGE3
  const bool waitingAudio = visibleNote < 0 && (recorderHasUnsubmittedAudio() || recorderProcessingPending());
#else
  const bool waitingAudio = visibleNote < 0 && hasQueuedAudio();
#endif
#else
  constexpr bool waitingAudio = false;
#endif
  if (visibleNote < 0 && !waitingAudio) {
    stopWifi();
    if (backlogSyncActive || backlogScreen.link != BacklogLink::Deferred) {
      backlogSyncActive = false;
      backlogSyncTotal = 0;
      returnFromBackgroundSync();
    }
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
    return;
  }
  activeSyncNote = visibleNote;
  if (!backlogSyncActive) {
    backlogSyncActive = true;
    backlogSyncTotal = pendingBefore;
  } else if (pendingBefore > backlogSyncTotal) {
    backlogSyncTotal = pendingBefore;
  }
  int completedBefore = max(0, backlogSyncTotal - pendingBefore);
  bool transcribeOnly = false;
  const auto deferForSleep = [&] {
    if (!sleepDue()) return false;
    stopWifi();
    backlogSyncActive = false;
    backlogSyncTotal = 0;
    renderReadyHome();
    return true;
  };
  // Association and an authenticated Bridge readiness reply are separate.
#if PALA_BRIDGE_DISCOVERY
  const bool bluetoothWork = hasQueuedAudio() || (visibleNote >= 0 && indexingNote < 0);
  if (tryPreferredBluetooth(palaPreferBluetooth(), triedPreferredBluetooth, bluetoothWork)) {
    pollUsbBacklog();
    if (yieldBacklogToUsb() || deferForSleep()) return;
    triedPreferredBluetooth = true;
    stopWifi();
    // An unused preferred Bluetooth window falls through to Wi-Fi immediately.
    if (startBacklogBluetooth(0)) return;
  }
  WifiBacklog wifi = WifiBacklog::Unavailable;
  if (palaWifiEnabled() && palaHasWifi()) {
    showBacklogLink(BacklogLink::Wifi, completedBefore, backlogSyncTotal, false, indexingNote < 0);
    if (yieldBacklogToUsb()) return;
#if PALA_WIFI_TRIAL
    wifi_trial::Probe measure(visibleNote);
#endif
    if (!sleepDue()) {
      const bool associated = connectConfiguredWifi(8, 4500);
#if PALA_WIFI_TRIAL
      wifi_trial::association(associated, static_cast<uint32_t>(WiFi.localIP()));
#endif
#if PALA_STAGE3
      if (visibleNote > 0 && (!associated || notePeerCount() == 0) &&
          !sleepDue() && !::recordingRequestedDuringSync())
        delivery_journal::record(visibleNote, "wifi", "sync", "bridge_unavailable");
#endif
      if (associated && !sleepDue() && !::recordingRequestedDuringSync()) {
        bool allowIntake = false;
        int pendingNote = 0;
#if PALA_STAGE3
        if (visibleNote > 0 && syncQueueKindFor(visibleNote) == SyncQueueKind::Audio) {
          char manifest[80];
          monthly_recordings::path(manifest, sizeof(manifest), NOTES_DIR, visibleNote, "wav.parts");
          allowIntake = SD_MMC.exists(manifest);
          if (wifiAudioAccepted(visibleNote)) pendingNote = visibleNote;
        }
#endif
        const bool delivery = visibleNote > 0 && syncQueueKindFor(visibleNote) == SyncQueueKind::Organization;
        wifi = pairedWifiBacklog(false, allowIntake, delivery ? visibleNote : 0, pendingNote);
      }
    }
  }
  if (recordBeforeResumingSync()) return;
  pollUsbBacklog();
  if (yieldBacklogToUsb()) return;
  if (!sleepDue() && wifi != WifiBacklog::Unavailable && homeNoteNameNeedsRefresh()) refreshHomeNoteName();
  if (deferForSleep()) return;
  const BacklogLink link = pairedBacklogAfterWifi(wifi, visibleNote >= 0, !triedPreferredBluetooth && bluetoothWork);
  if (link != BacklogLink::Wifi) {
    stopWifi();
    if (link == BacklogLink::Bluetooth &&
        startBacklogBluetooth(BACKGROUND_RETRY_MS)) return;
#else
  showBacklogLink(BacklogLink::Wifi, completedBefore, backlogSyncTotal, false, indexingNote < 0);
  const bool connected = !sleepDue() && connectConfiguredWifi(8);
  if (deferForSleep()) return;
  if (!connected) {
#endif
    showBacklogStage(completedBefore, backlogSyncTotal, "QUEUED", indexingNote < 0);
    delay(900);
    backlogSyncActive = false;
    backlogSyncTotal = 0;
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
    returnFromBackgroundSync();
    return;
  }
#if PALA_BRIDGE_DISCOVERY
  transcribeOnly = wifiBridgeTranscriptionOnly();
  if (transcribeOnly) {
    pendingBefore = pendingTranscriptionCount();
    if (pendingBefore == 0) {
      if (!sleepDue()) refreshHomeHolidays();
      finishDrainedRecordingSync();
      stopWifi();
      backlogSyncActive = false;
      backlogSyncTotal = 0;
      nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
      returnFromBackgroundSync();
      return;
    }
    indexingNote = -1;
    visiblePhase = "DECODING";
    if (visibleNote < 0 || syncQueueKindFor(visibleNote) != SyncQueueKind::Audio) {
      visibleNote = -1;
      visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
#if PALA_STAGE3
        if (awaitingNextWifiSync(entry.note) || !recordingWorkDue(entry.note)) return true;
#else
        if (!noteQueueRetryDue(entry.note)) return true;
#endif
        if (entry.kind != SyncQueueKind::Audio) return true;
        if (visibleNote < 0 || entry.note == resumeSyncNote) visibleNote = entry.note;
        return entry.note != resumeSyncNote;
      });
    }
    backlogSyncTotal = max(backlogSyncTotal, pendingBefore);
    completedBefore = max(0, backlogSyncTotal - pendingBefore);
  }
#endif
  activeSyncNote = visibleNote;
  backlogScreen.link = BacklogLink::Deferred;
  showBacklogStage(completedBefore, backlogSyncTotal, visiblePhase, indexingNote < 0);
  if (recordBeforeResumingSync()) return;
  if (deferForSleep()) return;

  // Wi-Fi and Arduino's TCP stack must stay on the normal loop context.
  // Running this on a separate core starved IDLE0 and repeatedly crashed the
  // socket layer. Process one durable recording per bounded idle pass instead.
  palaSetBackgroundNetworkMode(true);
  rememberRecordingSyncNote(visibleNote);
#if PALA_STAGE3
  const int processed = processPendingMemories(visibleNote, 1, true, takeManualRecordingRetry(visibleNote));
#else
  const int processed = processPendingMemories(visibleNote, 1, false, false);
#endif
  palaSetBackgroundNetworkMode(false);
  if (recordBeforeResumingSync()) return;
  if (processed > 0 && syncQueueReady()) {
    interruptedSync.stageCommitted(visibleNote, syncQueueKindFor(visibleNote));
  }
  activeSyncNote = -1;
#if PALA_STAGE3
  if (processed == kWifiProcessingHandoff) {
    const auto where = std::lower_bound(wifiHandoffs.begin(), wifiHandoffs.end(), visibleNote);
    if (where == wifiHandoffs.end() || *where != visibleNote) wifiHandoffs.insert(where, visibleNote);
    wifiResultPoll.waitForBridge(millis());
    interruptedSync = {};
  }
  if (processed > 0 && syncQueueKindFor(visibleNote) == SyncQueueKind::Organization) {
    // A new transcript is durable. Probe delivery capability for this note
    // on the next loop turn, even when the intake peer only transcribes.
    backlogRequested = true;
    nextBackgroundAttemptAt = 0;
    return;
  }
  if (!wifiHandoffs.empty()) {
    bool more = false;
    bool awaitingResults = false;
    visitSyncQueue(false, [&](const SyncQueueEntry& entry) {
      const bool handedOff = awaitingNextWifiSync(entry.note);
      awaitingResults |= entry.kind == SyncQueueKind::Audio && handedOff;
      more = entry.kind != SyncQueueKind::Embedding && !handedOff && recordingWorkDue(entry.note);
      return !more;
    });
    if (!more) {
      wifiHandoffs.clear();
      // Poll another receipt round without resetting the original sync deadline.
      if (awaitingResults) nextBackgroundAttemptAt = millis() + BACKGROUND_IDLE_MS;
      else if (const auto pending = syncQueueCounts(); !pending.audio && !pending.organization)
        recordingSync.finish();
      backlogRequested = false;
      backlogSyncActive = false;
      backlogSyncTotal = 0;
      stopWifi();
      returnFromBackgroundSync();
      return;
    }
    if (processed == kWifiProcessingHandoff) {
      backlogRequested = true;
      nextBackgroundAttemptAt = 0;
      return;
    }
  }
#endif
  // Leaving the runnable queue is not proof of success: permanent errors are
  // blocked too. Do not count such a transition as a completed memory.
  if (visibleNote >= 0 && indexingNote < 0 && noteQueueState(visibleNote) == "blocked" &&
      !brainMemoryIsCurrent(visibleNote)) {
    stopWifi();
    showError(noteQueueError(visibleNote) == "no speech recognized" ? "NO SPEECH" : "PROCESSING FAILED");
    delay(900);
    backlogSyncActive = false;
    backlogSyncTotal = 0;
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
    returnFromBackgroundSync();
    return;
  }
#if PALA_WORKSPACE_CALENDAR
  if (workspaceCalendarRefreshPending() && !sleepDue() && !::recordingRequestedDuringSync())
    refreshWorkspaceCalendar();
#endif
  const auto after = syncQueueCounts();
  const int pendingAfter = transcribeOnly && !PALA_STAGE3 ? after.audio :
      indexingNote >= 0 ? (processed > 0 ? 0 : 1) : after.audio + after.organization;
  if (pendingAfter == 0) {
#if PALA_BRIDGE_DISCOVERY
    // The recording is durable. Use this paired link before closing it.
    if (!sleepDue()) refreshHomeHolidays();
#endif
    recordingSync.finish();
    stopWifi();
    showBacklogStage(backlogSyncTotal, backlogSyncTotal, "DONE", indexingNote < 0);
    delay(900);
    backlogSyncActive = false;
    backlogSyncTotal = 0;
    returnFromBackgroundSync();
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
  } else if (processed > 0) {
    showBacklogStage(max(0, backlogSyncTotal - pendingAfter), backlogSyncTotal, visiblePhase, indexingNote < 0);
    nextBackgroundAttemptAt = millis() + BACKGROUND_IDLE_MS;
  } else {
    stopWifi();
    if (indexingNote >= 0) showBacklogStage(backlogSyncTotal, backlogSyncTotal, "DONE", false);
    else showBacklogStage(max(0, backlogSyncTotal - pendingAfter), backlogSyncTotal, "QUEUED");
    delay(900);
    backlogSyncActive = false;
    backlogSyncTotal = 0;
    nextBackgroundAttemptAt = millis() + BACKGROUND_RETRY_MS;
    returnFromBackgroundSync();
  }
}

#if PALA_STAGE3 && PALA_BRIDGE_DISCOVERY
bool pollAcceptedWifiWork(const IdleSleepPolicy& sleep) {
  if (recordingSync.running() || backlogRequested || backlogSyncActive ||
      !noteCatalogReady() || !syncQueueReady() || !palaWifiEnabled() || !palaHasWifi() ||
      palaPreferBluetooth() || usbSyncActive() || bluetoothSyncActive() || bluetoothEnrollmentOpen()) return false;

  const uint32_t now = millis();
  const uint32_t idleAge = now - lastActivityMs;
  if (!wifiResultPoll.due(now, idleAge, sleep.homeMs)) return false;
  RecordingWindow microphone;
  if (::recordingRequestedDuringSync() || ::sleepInputPending()) return false;
  const int note = wifiResultPoll.nextNote(noteIndex, noteQueueRetryDue);
  wifiResultPoll.scheduled(now, note);
  if (!note) return false;

  // A passive check may use the remaining Home time. It never starts a
  // recording sync, resets activity or opens USB/BLE for fresh uploads.
  const auto canStart = [&] {
    return millis() - lastActivityMs < sleep.homeMs && !::sleepInputPending() && !::recordingRequestedDuringSync();
  };
  const auto before = syncQueueKindFor(note);
  const bool delivery = before == SyncQueueKind::Organization;
  bool mayFile = false;
  int processed = 0;
  setWifiFollowupDeadline(now, sleep.homeMs - idleAge);
  const bool associated = canStart() && connectConfiguredWifi(8, std::min<uint32_t>(4500, sleep.homeMs - idleAge));
  if ((!associated || notePeerCount() == 0) && canStart())
    delivery_journal::record(note, "wifi", "sync", "bridge_unavailable");
  const auto readiness = associated && canStart()
      ? pairedWifiBacklog(false, !delivery, delivery ? note : 0, note) : WifiBacklog::Unavailable;
  if (readiness == WifiBacklog::Ready && canStart()) {
    mayFile = !delivery && !wifiBridgeTranscriptionOnly();
    palaSetBackgroundNetworkMode(true);
    processed = processPendingNotes(note, 1, true);
    palaSetBackgroundNetworkMode(false);
  }
#if PALA_WORKSPACE_CALENDAR
  // An ASR-busy peer can still serve Workspace. Without a verified peer
  // preserve the pending request for the next available transport.
  if ((readiness == WifiBacklog::Ready || readiness == WifiBacklog::Busy) &&
      workspaceCalendarRefreshPending() && canStart())
    refreshWorkspaceCalendar();
#endif
  setWifiFollowupDeadline(0, 0);
  const auto after = syncQueueKindFor(note);
  if (processed > 0 && mayFile && after == SyncQueueKind::Organization && canStart()) {
    wifiResultPoll.deliverNext(note);
    // Preserve the association for delivery while giving Home input priority.
    return true;
  }
  stopWifi();
  if ((processed > 0 || before != after) && canStart()) renderReadyHome();
  return true;
}
#endif

bool canFollowHomeDeliveryOverBluetooth() {
#if PALA_BRIDGE_DISCOVERY
  return palaBluetoothEnabled() && !usbDataConnected && notePeerCount() > 0 &&
         (!palaWifiEnabled() || !palaHasWifi() || homeBridgeStatus.latest() == HomeBridgeLink::Bluetooth);
#else
  return false;
#endif
}

bool pollManualHomeRefresh(uint32_t homeSleepMs) {
  const uint32_t request = manualHomeRefreshRequest();
  if (!request) return false;
#if PALA_BRIDGE_DISCOVERY
  // Queued recordings get the link first. Start the metadata probe timeout
  // only when the queue yields, while preserving the normal idle sleep deadline.
  const uint32_t now = millis();
  if (!homeRefreshProbing) {
    homeRefreshProbing = true;
    homeRefreshStartedAt = now;
  }
  const uint32_t age = now - homeRefreshStartedAt;
  if (now - lastActivityMs >= homeSleepMs || age >= kHomeRefreshProbeMs) {
    completeManualHomeRefresh(request);
    return false;
  }
  if (usbSyncActive() || bluetoothSyncActive() || bluetoothEnrollmentOpen()) return true;
  if (usbDataConnected && age < 6500) {
    showManualProbe(BacklogLink::Usb);
    return true;
  }
  RecordingWindow microphone;
  const auto startBle = [] {
    if (homeRefreshTriedBluetooth || !palaBluetoothEnabled() || !notePeerCount()) return false;
    homeRefreshTriedBluetooth = true;
    if (!startBluetoothSync()) return false;
    showManualProbe(BacklogLink::Bluetooth);
    return true;
  };
  if (palaPreferBluetooth() && startBle()) return true;
  if (!homeRefreshTriedWifi && palaWifiEnabled() && palaHasWifi()) {
    homeRefreshTriedWifi = true;
    showManualProbe(BacklogLink::Wifi);
    // The panel wait pumps USB. A complete Home exchange or a fresh HELLO
    // can arrive before Wi-Fi association starts.
    if (request != manualHomeRefreshRequest()) return false;
    if (usbSyncActive() ||
#if PALA_STAGE3
        usbSyncChallengePending() ||
#endif
        ::recordingRequestedDuringSync()) {
      homeRefreshTriedWifi = false;
      return true;
    }
    // The panel wait, association and HTTP requests share the gesture and sleep deadlines.
    const uint32_t wifiStarted = millis();
    const uint32_t idleAge = wifiStarted - lastActivityMs;
    const uint32_t probeAge = wifiStarted - homeRefreshStartedAt;
    if (idleAge >= homeSleepMs || probeAge >= 35000) {
      completeManualHomeRefresh(request);
      return false;
    }
    const uint32_t budget = std::min<uint32_t>(homeSleepMs - idleAge, 35000 - probeAge);
    setWifiFollowupDeadline(wifiStarted, budget);
    const auto canContinue = [] {
      return !::recordingRequestedDuringSync() && wifiFollowupBudget(1500) == 1500;
    };
    if (canContinue() && connectConfiguredWifi(8, wifiFollowupBudget(4500)) && canContinue() &&
        pairedWifiBacklog(true) != WifiBacklog::Unavailable && canContinue()) {
      HomeRefreshResult result = HomeRefreshResult::Error;
      refreshHomeDelivery(true, &result);
      // A paired /ready alone cannot complete Home. Leave Workspace pending
      // for the next transport instead of spending its time on optional GETs.
      if (request == manualHomeRefreshRequest() && result != HomeRefreshResult::Error &&
          !::recordingRequestedDuringSync()) {
        const uint32_t remaining = wifiFollowupBudget(8500);
        if (remaining) setWifiFollowupDeadline(millis(), remaining);
#if PALA_WORKSPACE_CALENDAR
        if (canContinue()) {
          const auto workspace = refreshWorkspaceCalendar();
          if (workspace == WorkspaceCalendarWrite::Offline || workspace == WorkspaceCalendarWrite::Rejected)
            result = HomeRefreshResult::WorkspaceOffline;
        } else {
          markWorkspaceCalendarOffline();
          result = HomeRefreshResult::WorkspaceOffline;
        }
#endif
        if (!::recordingRequestedDuringSync() && completeManualHomeRefresh(request, result)) {
          if (canContinue()) refreshHomeForecast();
          if (canContinue()) refreshHomeHolidays();
          if (canContinue()) refreshHomeNoteName();
        }
      }
    }
    setWifiFollowupDeadline(0, 0);
    stopWifi();
    resetBridgeAddressCache();
    if (request != manualHomeRefreshRequest()) return false;
    if (::recordingRequestedDuringSync()) {
      homeRefreshTriedWifi = false;
      return true;
    }
  }
  if (startBle()) return true;
#endif
  completeManualHomeRefresh(request);
  return false;
}

void refreshHomeMetadataWhenIdle(uint32_t homeSleepMs) {
#if PALA_BRIDGE_DISCOVERY
  RecordingWindow microphone;
  const uint32_t now = millis();
  constexpr uint32_t metadataBudgetMs = 12000;
  const uint32_t idleAge = now - lastActivityMs;
  if (!palaWifiEnabled() || !palaHasWifi() || backlogRequested || backlogSyncActive ||
      idleAge < BACKGROUND_IDLE_MS || idleAge >= homeSleepMs || homeSleepMs - idleAge <= metadataBudgetMs ||
      (nextHomeWeatherCheckAt && static_cast<int32_t>(now - nextHomeWeatherCheckAt) < 0) ||
      !bothButtonsUp() || upperButton.pressLatched || lowerButton.pressLatched) return;
  nextHomeWeatherCheckAt = now + 15000;
  const int64_t utc = time(nullptr);
  const String day = localDayKey();
  const bool weatherDue = homeForecastNeedsRefresh(day, utc);
  const bool holidayDue = homeHolidaysNeedRefresh(day.substring(0, 4).toInt());
  const bool nameDue = homeNoteNameNeedsRefresh();
  const bool deliveryDue = homeDeliveryNeedsRefresh(now);
  const bool deliveryFollowup = homeDeliveryNeedsFollowup(now);
  const bool onCooldown = utc < retryHomeWeatherAfter && retryHomeWeatherAfter - utc <= 300;
  const bool routineDue = !onCooldown && (weatherDue || nameDue || holidayDue);
#if PALA_WORKSPACE_CALENDAR
  const bool workspaceDue = workspaceCalendarRefreshPending();
#else
  const bool workspaceDue = false;
#endif
  if ((!routineDue && !deliveryDue && !deliveryFollowup && !workspaceDue) ||
      (recordingSyncAllowed() && hasQueuedAudio())) return;
  if (routineDue) retryHomeWeatherAfter = utc + 300;
  if (deliveryDue) homeDeliveryRefreshAttempted(now);
  bool updated = false;
  // Association does not prove a paired Bridge is reachable. Bound all
  // metadata to one idle window and give pending delivery/Workspace priority.
  setWifiFollowupDeadline(now, metadataBudgetMs);
  const auto canContinue = [] {
    return !::recordingRequestedDuringSync() && wifiFollowupBudget(1500) == 1500;
  };
  if (canContinue() && connectConfiguredWifi(8, 4500) && canContinue() &&
      pairedWifiBacklog(true) != WifiBacklog::Unavailable) {
    if ((deliveryFollowup || deliveryDue) && canContinue()) updated = refreshHomeDelivery();
#if PALA_WORKSPACE_CALENDAR
    if (workspaceDue && canContinue()) refreshWorkspaceCalendar();
#endif
    if (routineDue && nameDue && canContinue()) updated = refreshHomeNoteName() || updated;
    if (routineDue && weatherDue && canContinue()) updated = refreshHomeForecast() || updated;
    if ((deliveryDue || (routineDue && holidayDue)) && canContinue()) updated = refreshHomeHolidays() || updated;
  }
#if PALA_WORKSPACE_CALENDAR
  else if (workspaceDue && !::recordingRequestedDuringSync()) markWorkspaceCalendarOffline();
#endif
  setWifiFollowupDeadline(0, 0);
  stopWifi();
  if (updated && bothButtonsUp() && !upperButton.pressLatched && !lowerButton.pressLatched) renderReadyHome();
#endif
}

void handleCompanion() {
  if (transferServerActive) transferServer.handleClient();
#if PALA_STAGE3
  if (pendingPriorityRecording()) {
    leaveCompanion();
    return;
  }
  if (bothButtonsUp()) {
    maintainArchiveMonthDeletion();
    if (pendingPriorityRecording()) {
      leaveCompanion();
      return;
    }
  }
#endif
#if PALA_RECORDER_FIRST
  if (!noteCatalogReady()
#if PALA_STAGE3
      && (!archiveMonthDeletionActive() || archiveMonthDeletionFailed())
#endif
     ) {
    RecordingWindow microphone;
    maintainNoteCatalog();
  }
#endif
  app_recovery::SafeWindow companionControlsWatch;
  if (!palaWifiEnabled()) {
    // Give the settings reply time to leave before shutting down the radio.
    delay(250);
    leaveCompanion();
    return;
  }

  const bool upperDown = digitalRead(BTN_REC) == LOW;
  const bool lowerDown = digitalRead(BTN_PWR) == LOW;
  if (upperDown || lowerDown || buttonInputPending(upperButton) || buttonInputPending(lowerButton)) {
    resetActivity();
  }
  const uint32_t now = millis();
  if (now - lastActivityMs >= idleSleepPolicy(palaIdleSleepMinutes()).companionMs) {
    app_recovery::ProtectedWindow sleeping;
    leaveCompanion();
    enterUltraSleep();
    return;
  }

  const CompanionAction action = pollBufferedCompanionControls();
  if (action == CompanionAction::Exit) {
    leaveCompanion();
    return;
  }

  const bool adjustingVolume = action == CompanionAction::Louder || action == CompanionAction::Quieter;
  if (adjustingVolume) {
    const int before = palaPlaybackVolume();
    const int volume = constrain(before + (action == CompanionAction::Louder ? 20 : -20), 20, 100);
    if (volume != before) {
      app_recovery::ProtectedWindow preferences;
      palaSetPlaybackVolume(volume);
    }
  }

  bool connectionChanged = false;
  bool batteryChanged = false;
  if (!upperDown && !lowerDown) {
    if (static_cast<int32_t>(now - nextCompanionNetworkCheckAt) >= 0) {
      nextCompanionNetworkCheckAt = now + 1000;
      connectionChanged = refreshCompanionConnection();
    }
    if (companionDisplay.batterySampleDue(now)) {
      batteryChanged = companionDisplay.updateBattery(now, readBattery().percent);
    }
  }
  const bool volumeDismissed = companionDisplay.dismissExpiredVolume(now);
  if (adjustingVolume || connectionChanged || batteryChanged || volumeDismissed) {
    redrawCompanionHome(adjustingVolume);
  }
#if !PALA_RECORDER_FIRST
  // Legacy Tasks and Calendar are not served on recorder-first firmware.
  // Scanning their index here blocks the very first HTTP request.
  if (transferServerActive && !adjustingVolume && bothButtonsUp() &&
      !buttonInputPending(upperButton) && !buttonInputPending(lowerButton) &&
      !pendingPriorityRecording()) maintainCompanionAgenda();
#endif
}

void initializeDisplay() {
  custom_lcd_spi_t config = {};
  config.cs = EPD_CS_PIN;
  config.dc = EPD_DC_PIN;
  config.rst = EPD_RST_PIN;
  config.busy = EPD_BUSY_PIN;
  config.mosi = EPD_MOSI_PIN;
  config.scl = EPD_SCK_PIN;
  config.spi_host = EPD_SPI_NUM;
  config.buffer_len = (200 * 200) / 8;

  display = new epaper_driver_display(200, 200, config);
  note_display::initialize();
  // Do not visibly clear the panel here. The first actual UI frame establishes
  // the controller base image, avoiding two slow full refreshes during wake.
}

#if PALA_USB_CARD_SERVICE
void showUsbStorageBootScreen() {
  initializeDisplay();
  showUsbCardService();
}
#endif

bool initializeStorage() {
  owner_trace::WorkScope ownerWork(owner_trace::Work::Mount);
  SD_MMC.setPins(SD_CLK, SD_CMD, SD_D0);
  markWavBoot("mount_begin");
#if PALA_STAGE3
  // Use the standard SD clock for stable 1-bit transfers on this board.
  constexpr int sdFrequency = SDMMC_FREQ_DEFAULT;
#else
  constexpr int sdFrequency = BOARD_MAX_SDMMC_FREQ;
#endif
  if (!SD_MMC.begin("/sdcard", true, false, sdFrequency)) return false;
  markWavBoot("mounted");
  if (!SD_MMC.exists(NOTES_DIR) && !SD_MMC.mkdir(NOTES_DIR)) return false;
  markWavBoot("notes_dir");
  return initializeRecordingLayout();
}

#if PALA_STAGE2_BENCH
// Fixed-size, numeric qualification data from the boot in which the question
// was shown. The next software boot reports it once for the attached logger.
struct RestartPromptTrace {
  uint32_t magic, ticket, mode, attempt, seen, draw, ok, ack, returned, armed, held, choice, at;
};
constexpr uint32_t kRestartPromptTraceMagic = 0x52505431;
RTC_NOINIT_ATTR RestartPromptTrace restartTrace;

void reportRestartPrompt(bool previous) {
  const auto& t = restartTrace;
  char line[224];
  const int size = snprintf(line, sizeof(line),
      "[RestartPrompt] prev=%u ticket=%lu mode=%u attempt=%u seen=%lu draw=%lu ok=%u ack=%lu returned=%lu armed=%lu held=%u choice=%u at=%lu\n",
      unsigned(previous), static_cast<unsigned long>(t.ticket), unsigned(t.mode), unsigned(t.attempt),
      static_cast<unsigned long>(t.seen), static_cast<unsigned long>(t.draw), unsigned(t.ok),
      static_cast<unsigned long>(t.ack), static_cast<unsigned long>(t.returned),
      static_cast<unsigned long>(t.armed), unsigned(t.held), unsigned(t.choice), static_cast<unsigned long>(t.at));
  if (size > 0 && size < static_cast<int>(sizeof(line)) && Serial.availableForWrite() >= size) {
    Serial.write(reinterpret_cast<const uint8_t*>(line), size);
  }
}

void traceRestartPresentation(NoteRestartRequest request) {
  if (restartTrace.magic != kRestartPromptTraceMagic || restartTrace.ticket != request.ticket) {
    restartTrace = {};
    restartTrace.ticket = request.ticket;
    restartTrace.seen = request.requestedAt;
    restartTrace.mode = request.mode == NoteRestartMode::Audit ? 2 : 1;
    restartTrace.magic = kRestartPromptTraceMagic;
  }
  ++restartTrace.attempt;
  restartTrace.draw = millis();
  restartTrace.ok = 0;
  restartTrace.ack = 0;
  restartTrace.returned = 0;
  restartTrace.held = 0;
  restartTrace.armed = 0;
  restartTrace.choice = 0;
  restartTrace.at = 0;
}
#endif

bool pollRestartConfirmation() {
  static NoteRestartRequest shown;
  static bool presented = false;
  static bool armed = false;
  static uint32_t lastAttemptEnd = 0;
  static uint32_t expiredShownAt = 0;
  const auto request = pendingNoteRestartRequest();
  if (!request.ticket || (state != STATE_IDLE && state != STATE_TRANSFER)) {
    if (!shown.ticket) return false;
    const bool canShow = state == STATE_IDLE || state == STATE_TRANSFER;
    if (!request.ticket && canShow && pairingView == PairingView::None && noteRestartExpired(shown.ticket)) {
      if (!expiredShownAt) {
        RecordingWindow microphone;
        showNoteRestartExpired();
        expiredShownAt = millis();
        return true;
      }
      if (millis() - expiredShownAt < 2200) return false;
    }
    shown = {};
    armed = false;
    routeHoldToPrompt(false);
    clearLatchedPresses();
    if (state == STATE_TRANSFER) redrawCompanionHome(false);
    else if (state == STATE_IDLE) {
      if (setupRequired) showSetupRequired();
      else renderReadyHome();
    }
    return true;
  }
  routeHoldToPrompt(true);
  const bool retry = !presented && button_prompt::retryDue(millis(), lastAttemptEnd);
  if (shown.ticket != request.ticket || redrawRestartPrompt || retry) {
    shown = request;
    redrawRestartPrompt = false;
    pairingView = PairingView::None;
    expiredShownAt = 0;
    armed = false;
    clearLatchedPresses();
#if PALA_STAGE2_BENCH
    traceRestartPresentation(request);
#endif
    showNoteRestartPrompt(request.mode == NoteRestartMode::Audit);
    lastAttemptEnd = millis();
    presented = note_display::lastPresentationOk();
    if (presented) {
      noteRestartDisplayed(request);
      armed = armPresentedPrompt(note_display::lastPresentationVisibleAt());
    }
#if PALA_STAGE2_BENCH
    restartTrace.ok = presented;
    restartTrace.ack = note_display::lastPresentationVisibleAt();
    restartTrace.returned = lastAttemptEnd;
    restartTrace.held = bufferedChord;
    if (armed && !bufferedChord) restartTrace.armed = millis();
    reportRestartPrompt(false);
#endif
    return true;
  }
  if (!presented) return true;
  if (!armed || bothButtonsDown()) {
    armed = armReleasedPrompt();
#if PALA_STAGE2_BENCH
    if (armed && !restartTrace.armed) restartTrace.armed = millis();
#endif
    return true;
  }
  const auto input = pollBufferedButtons(1, 1);
#if PALA_STAGE2_BENCH
  if (!bufferedChord && !restartTrace.armed) restartTrace.armed = millis();
#endif
  if (input.action == ButtonAction::Single || input.action == ButtonAction::Hold) {
#if PALA_STAGE2_BENCH
    restartTrace.choice = input.upper ? 1 : 2;
    restartTrace.at = millis();
    reportRestartPrompt(false);
#endif
    if (!answerNoteRestart(shown, !input.upper)) {
      // The request may have expired while the e-paper was refreshing.
      armed = false;
      clearLatchedPresses();
    }
  }
  return true;
}

bool pollPairingOverlay() {
  if ((state == STATE_IDLE || state == STATE_TRANSFER) && !usbSyncActive() && !bluetoothSyncActive() &&
      takeNoteBleEnableRequest()) {
    if (!bluetoothEnrollmentOpen()) stopBluetoothSync();
    startBluetoothEnrollment();
  }
  const bool ble = bluetoothEnrollmentOpen() && pollBluetoothSync() && bluetoothEnrollmentOpen();
  String peer, peerId;
  uint32_t code = 0;
  PairingView next = PairingView::None;
  if (noteUsbPairingPrompt(peer, &peerId)) next = PairingView::UsbPrompt;
  else if (noteUsbPairingOpen()) next = PairingView::UsbWait;
  else if (ble) next = bluetoothEnrollmentPrompt(code) ? PairingView::BluetoothCode : PairingView::BluetoothWait;

  if (next != PairingView::None) routeHoldToPrompt(true);
  if (next != pairingView || (next == PairingView::BluetoothCode && code != pairingDisplayedCode) ||
      (next == PairingView::UsbPrompt && peerId != pairingDisplayedPeer)) {
    clearLatchedPresses();
    pairingButtonsArmed = false;
    pairingDisplayedCode = code;
    pairingDisplayedPeer = peerId;
    pairingView = next;
    if (next == PairingView::None) routeHoldToPrompt(false);
    if (next == PairingView::UsbPrompt) showNoteUsbPairingPrompt(peer, peerId);
    else if (next == PairingView::BluetoothCode) showNoteBluetoothPairingNumber(code);
    else if (next == PairingView::BluetoothWait || next == PairingView::UsbWait) {
      showNotePairingWait(next == PairingView::BluetoothWait);
    } else if (state == STATE_TRANSFER) {
      companionControls.reset();
      refreshCompanionConnection();
      companionDisplay.dismissExpiredVolume(millis());
      redrawCompanionHome(false);
    }
    else if (setupRequired) showSetupRequired();
    else renderReadyHome();
    pairingPresented = next != PairingView::None && note_display::lastPresentationOk();
    pairingButtonsArmed = pairingPresented && armReleasedPrompt();
  }
  if (next == PairingView::None) return false;
  if (state == STATE_TRANSFER && transferServerActive) transferServer.handleClient();
  resetActivity();
  if (!pairingPresented) return true;
  if (!pairingButtonsArmed || bothButtonsDown()) {
    pairingButtonsArmed = armReleasedPrompt();
    return true;
  }
  const auto input = pollBufferedButtons(1, 1);
  if (input.action != ButtonAction::Single && input.action != ButtonAction::Hold) return true;
  if (next == PairingView::UsbPrompt) noteUsbPairingConfirm(input.upper);
  else if (next == PairingView::BluetoothCode) {
    bluetoothEnrollmentConfirm(input.upper);
    if (!input.upper) stopBluetoothSync();
  } else if (next == PairingView::UsbWait && !input.upper) noteUsbPairingConfirm(false);
  else if (next == PairingView::BluetoothWait && !input.upper) stopBluetoothSync();
  return true;
}

#if PALA_STAGE3_DIAGNOSTICS
void applyDiagnosticButtons(uint8_t level) {
  // The task and the foreground are pinned to the core owning the GPIO ISR.
  noInterrupts();
  diagnosticButtonLevels.store(level, std::memory_order_relaxed);
  latchUpperEdge();
  latchLowerEdge();
  interrupts();
}

void runDiagnosticAskRec(void*) {
  stage3_diagnostics::AskRecPlayback sequence(millis());
  while (sequence.active() && !diagnosticAskRecCancel.load() &&
         digitalRead(BTN_REC) == HIGH && digitalRead(BTN_PWR) == HIGH) {
    const uint32_t now = millis();
    const int level = sequence.next(now, diagnosticAskRecSpeech.load());
    if (level >= 0) {
      applyDiagnosticButtons(static_cast<uint8_t>(level));
      Serial.printf("[S3] dev-button at=%lu level=%d\n", (unsigned long)now, level);
    }
    vTaskDelay(std::max<TickType_t>(1, pdMS_TO_TICKS(5)));
  }
  if (diagnosticButtonLevels.load()) applyDiagnosticButtons(0);
  diagnosticAskRecActive.store(false);
  vTaskDelete(nullptr);
}

void releaseDiagnosticArchiveRec(void*) {
  // Arm the release task before injecting any press. A failed task creation
  // must never leave a synthetic REC edge in the physical input queue.
  const uint32_t duration = ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
  const uint32_t at = millis();
  while (millis() - at < duration && diagnosticArchiveRecRunning.load() &&
         digitalRead(BTN_REC) == HIGH && digitalRead(BTN_PWR) == HIGH) {
    vTaskDelay(std::max<TickType_t>(1, pdMS_TO_TICKS(5)));
  }
  if (diagnosticArchiveRecRunning.exchange(false)) applyDiagnosticButtons(0);
  vTaskDelete(nullptr);
}

bool testClipAllowed() {
  return palaDeveloperModeEnabled() && noteDeviceSerial() == "70041dd816a8" &&
         state == STATE_IDLE && !palaWifiEnabled() && !palaBluetoothEnabled() &&
         !recordingSync.running() && !bluetoothSyncActive() && syncQueueReady() &&
         !archiveMonthDeletionActive() && !pendingPriorityRecording() &&
         !diagnosticArchiveRecRunning.load() && !diagnosticAskRecActive.load();
}

void startTimedDiagnosticRecording(bool fixture, bool longClip) {
  if (diagnosticArchiveRecRunning.exchange(true)) return;
  TaskHandle_t release = nullptr;
  if (xTaskCreatePinnedToCore(releaseDiagnosticArchiveRec, "dev-archive-rec", 3072,
                              nullptr, 2, &release, xPortGetCoreID()) != pdPASS) {
    diagnosticArchiveRecRunning.store(false);
    traceDiagnostic("simulated-cancel");
    return;
  }
  applyDiagnosticButtons(1);
  const uint32_t edge = recordingPressTime();
  if (fixture) diagnosticClipEdge.store(edge);
  traceDiagnostic(fixture ? "fixture-rec" : "archive-bench-rec", edge);
  // Cross one five-minute WAV boundary, then release through the normal latch.
  const uint32_t duration = fixture && longClip ? 310000u : 2000u;
  xTaskNotify(release, fixture && !edge ? 1u : duration, eSetValueWithOverwrite);
}

void pollDiagnosticInput() {
  if (diagnosticStallAt) {
    // A paired, development-only watchdog trial. Leave the USB session
    // normally before pausing. No task lock, disk access or busy spin.
    if (millis() - *diagnosticStallAt >= 3000 || !palaDeveloperModeEnabled() ||
        state != STATE_IDLE || sleepInputPending() || recordingSync.running() ||
        bluetoothSyncActive() || pendingNoteRestartRequest().ticket ||
        pairingView != PairingView::None || archiveMonthDeletionActive()) {
      diagnosticStallAt.reset();
      traceDiagnostic("simulated-cancel");
    } else if (!usbSyncActive()) {
      diagnosticStallAt.reset();
      traceDiagnostic("watchdog-start");
      const uint32_t started = millis();
      app_recovery::SafeWindow paused;
      while (millis() - started < 95000 && bothButtonsUp() && !pendingPriorityRecording()) delay(25);
      traceDiagnostic("watchdog-return");
    }
    return;
  }
  if (!diagnosticPlayback.active()) return;
  const bool physical = digitalRead(BTN_REC) == LOW || digitalRead(BTN_PWR) == LOW;
  if (!physical && usbSyncActive() && !diagnosticButtonLevels) return;
  int level;
  if (physical || pendingNoteRestartRequest().ticket || pairingView != PairingView::None) {
    diagnosticPlayback.cancel();
    traceDiagnostic("simulated-cancel");
    level = 0;
  } else {
    level = diagnosticPlayback.next(millis(), state == STATE_TRANSFER);
    if (level < 0) return;
  }
  const bool longClip = level == stage3_diagnostics::ButtonPlayback::testLong;
  if (level == stage3_diagnostics::ButtonPlayback::testClip || longClip) {
    if (testClipAllowed() && bothButtonsUp() && usbDataConnected)
      startTimedDiagnosticRecording(true, longClip);
    else
      traceDiagnostic("simulated-cancel");
    return;
  }
  traceDiagnostic("simulated-level", static_cast<uint32_t>(level));
  applyDiagnosticButtons(static_cast<uint8_t>(level));
}
#endif

}  // namespace

#if PALA_STAGE3
bool takeManualRecordingRetry(int note) {
  const auto ticket = std::lower_bound(manualRecordingRetries.begin(), manualRecordingRetries.end(), note);
  if (ticket == manualRecordingRetries.end() || *ticket != note) return false;
  manualRecordingRetries.erase(ticket);
  return noteQueueState(note) == "retry";
}

bool recordingWorkDue(int note) {
  return noteQueueRetryDue(note) || manualRecordingRetry(note);
}
#endif

#if PALA_STAGE3_DIAGNOSTICS
bool noteButtonDown(int pin) { return buttonDown(pin); }

void noteDiagnosticSpeechStarted() {
  if (diagnosticAskRecActive.load()) diagnosticAskRecSpeech.store(true);
}

void noteDiagnosticArchiveUnlink(unsigned count) {
  traceDiagnostic("archive-bench-unlink", count);
  if (count != 1 || !palaDeveloperModeEnabled() || !bothButtonsUp() ||
      diagnosticPlayback.active() || diagnosticAskRecActive.load()) return;
  startTimedDiagnosticRecording(false, false);
}

void noteDiagnosticArchiveCompleted(unsigned count) {
  traceDiagnostic("archive-bench-complete", count);
}

void noteDiagnosticArchiveCutReady(bool restart) {
  traceDiagnostic("archive-bench-cut-ready", restart ? 1 : 0);
}
#endif

void finishDrainedRecordingSync() {
  if (!recordingSync.running() || !noteCatalogReady() || !syncQueueReady() ||
      recordingRequestedDuringSync()) return;
  const auto queue = syncQueueCounts();
#if PALA_STAGE3
  // An accepted recording stays in audio until the transcript is saved,
  // then in organization until the destination confirms delivery.
  if (queue.audio || queue.organization) return;
#else
  if (queue.audio || (queue.organization && !PALA_RECORDER_FIRST)) return;
#endif
  recordingSync.finish();
  backlogRequested = false;
  backlogSyncActive = false;
  backlogSyncTotal = 0;
  activeSyncNote = -1;
  interruptedSync = {};
}

void rememberRecordingSyncNote(int note) { interruptedSync.interrupted(note, -1); }
void finishTransportRecording(int note) { interruptedSync.stageCommitted(note, SyncQueueKind::None); }

int preferredRecordingSyncNote() { return interruptedSync.preferred(); }

uint32_t recordingPressTime() { return upperButton.lastDownAt; }

void consumeRecordingStop(uint32_t captureEdge) {
  portENTER_CRITICAL(&recordingButtonLock);
  handsFreeCapture=captureEdge;
  handsFreeUpperStop=upperButton.lastDownAt;
  handsFreeStoppedAt=millis();
  haveHandsFreeStop=true;
  portEXIT_CRITICAL(&recordingButtonLock);
}

uint32_t recordingButtonRelease(uint32_t edge) {
  portENTER_CRITICAL(&recordingButtonLock);
  const uint32_t released = upperButton.releasedDownAt == edge ? upperButton.releasedAt : 0;
  portEXIT_CRITICAL(&recordingButtonLock);
  return released;
}

bool physicalRecordingPress(uint32_t& edgeMs) {
  portENTER_CRITICAL(&recordingButtonLock);
  edgeMs = upperButton.rawAt;
  const bool single = (!haveHandsFreeStop || edgeMs!=handsFreeUpperStop) && upperButton.rawDown && !lowerButton.rawDown && !recordingChordBlocked && !promptOwnsHold;
  portEXIT_CRITICAL(&recordingButtonLock);
  return single && buttonDown(BTN_REC) && !buttonDown(BTN_PWR);
}

bool physicalRecordingHold(uint32_t& edgeMs) {
  return physicalRecordingPress(edgeMs) && millis() - edgeMs >= ButtonGesture::kHoldMs;
}

void cancelSleepFrame() {
  resetActivity();
  // Let Home process the retained press before preparing its next frame.
  homeRefreshPending = true;
}

bool sleepInputPending() {
  return pendingPriorityRecording() || !bothButtonsUp() || upperButton.pressLatched ||
         lowerButton.pressLatched || buttonInputPending(upperButton) || buttonInputPending(lowerButton);
}

bool recordingRequestedDuringSync() {
  uint32_t edgeMs;
  if (pendingPriorityRecording()) return true;
  if (!physicalRecordingHold(edgeMs) || recordingEdgeHandled(edgeMs)) return false;
  latchPriorityRecording(edgeMs);
  return true;
}

bool recordingSyncAllowed() {
#if PALA_STAGE3
  if (archiveMonthDeletionActive()) return false;
#endif
  return recordingSync.permits(palaSyncTiming(), millis(), lastActivityMs,
                               idleSleepPolicy(palaIdleSleepMinutes()));
}

#if PALA_USB_CARD_SERVICE
void pollUsbStorageRestart() {
#if PALA_STAGE3_DIAGNOSTICS
  if (!palaDeveloperModeEnabled()) return;
#endif
  if (!usbStorageRestartPending() || state != STATE_IDLE || !bothButtonsUp()) return;
  // This runs at the top level, after synchronous SD users have returned.
  // Stop admitting new physical holds before checking the independent writer.
  routeHoldToPrompt(true);
  if (!claimRecorderForUsbStorage()) {
    routeHoldToPrompt(false);
    return;
  }
#if PALA_STAGE3_DIAGNOSTICS
  String dump;
  if (dump.reserve(5600)) {
    dump = String(PALA_NOTE_VERSION) + "\n" + stage3DiagnosticStatus() + "\n";
    diagnosticEvents.visit([&](const stage3_diagnostics::Event& event) {
      dump += String(event.at) + " " + event.name + " " + event.detail + "\n";
    });
    const char* path = "/sdcard/.pala-stage3-debug.log";
    const char* temporary = "/sdcard/.pala-stage3-debug.tmp";
    if (note_transcript::writeClosed(temporary, dump.c_str(), dump.length())) {
      // FAT rename cannot overwrite a destination. A failed move leaves the
      // complete temporary dump readable over USB mass storage.
      std::remove(path);
      std::rename(temporary, path);
    }
  }
#endif
  cancelUsbSync();
  Serial.flush();
#if PALA_STAGE3
  closeArchiveSettings();
#endif
  SD_MMC.end();
  markImmediateUsbStorageBoot();
  delay(100);
  ESP.restart();
}
#endif

#if PALA_STAGE3_DIAGNOSTICS
bool takeDiagnosticClip(uint32_t edge) {
  // Only the one injected press can substitute audio. Never touch a later REC.
  return edge && diagnosticClipEdge.exchange(0) == edge;
}

bool disableStage3Diagnostics() {
  diagnosticAskRecCancel.store(true);
  diagnosticArchiveRecRunning.store(false);
  diagnosticPlayback.cancel();
  diagnosticStallAt.reset();
  diagnosticEvents.clear();
  if (diagnosticButtonLevels.load()) applyDiagnosticButtons(0);
  cancelUsbStorageRestart();
  return setNextUsbStorageBoot(false);
}

bool stage3DiagnosticInput(const String& scenario) {
  if (!palaDeveloperModeEnabled() || state != STATE_IDLE || !bothButtonsUp() || pendingPriorityRecording() ||
      buttonInputPending(upperButton) || buttonInputPending(lowerButton) ||
      pendingNoteRestartRequest().ticket || pairingView != PairingView::None) return false;
  if (diagnosticAskRecActive.load() || diagnosticArchiveRecRunning.load() ||
      diagnosticPlayback.active() || diagnosticStallAt) return false;
  if ((scenario == "test-clip" || scenario == "test-long") && !testClipAllowed()) return false;
  if (scenario == "recover" || scenario == "watchdog") {
    if (!recoveryMonitorReady || !syncQueueReady() || archiveMonthDeletionActive() ||
        recordingSync.running() || bluetoothSyncActive() || noteDeviceSerial() != "70041dd816a8") return false;
    if (scenario == "watchdog") {
      if (app_recovery::lastReason() == app_recovery::Reason::Stalled) return false;
      diagnosticStallAt = millis();
      return true;
    }
  }
  if (scenario == "ask-rec") {
    diagnosticAskRecCancel.store(false);
    diagnosticAskRecSpeech.store(false);
    diagnosticAskRecActive.store(true);
    if (xTaskCreatePinnedToCore(runDiagnosticAskRec, "dev-ask-rec", 4096, nullptr,
                                2, nullptr, xPortGetCoreID()) != pdPASS) {
      diagnosticAskRecActive.store(false);
      return false;
    }
  } else if (!diagnosticPlayback.start({scenario.c_str(), scenario.length()}, millis())) {
    return false;
  }
  resetActivity();
  traceDiagnostic("simulated-armed");
  return true;
}

String stage3DiagnosticStatus() {
  char payload[384];
  snprintf(payload, sizeof(payload),
      "ms=%lu screen=%s state=%d panel=%d usb=%d usbAuth=%d bleAuth=%d wifiMode=%d "
      "wifiStatus=%d http=%d hotspot=%d sync=%d working=%d queueReady=%d processing=%d reset=%d manual=%lu "
      "recovery=%u monitor=%u internalFree=%u dmaBlock=%u",
      static_cast<unsigned long>(millis()), diagnosticScreen, int(state),
      int(display && display->waveAcknowledged()), int(usbDataConnected), int(usbSyncActive()),
      int(bluetoothSyncActive()), int(WiFi.getMode()), int(WiFi.status()), int(transferServerActive),
      int(companionUsesHotspot), int(recordingSync.running()), int(usbSyncWorking()), int(syncQueueReady()),
      int(recorderProcessingPending()), int(esp_reset_reason()), static_cast<unsigned long>(manualHomeRefreshRequest()),
      unsigned(app_recovery::lastReason()), unsigned(recoveryMonitorReady),
      unsigned(heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)),
      unsigned(heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA)));
  return payload;
}
#endif

void setup() {
#if PALA_USB_CARD_SERVICE
#if PALA_STAGE3_DIAGNOSTICS
  // Consume armed boot requests even when Developer mode is off.
  if (takeUsbStorageBoot() && palaDeveloperModeAllowsUsbBoot()) {
#else
  if (takeUsbStorageBoot()) {
#endif
    releasePeripheralPowerHolds();
    powerOnPeripherals();
    showUsbStorageBootScreen();
    runUsbCardService();
    ESP.restart();
  }
#endif
  owner_trace::WorkScope ownerWork(owner_trace::Work::Boot);
  // FatFs converts on-card wall times through mktime(). Keep archive member
  // comparisons stable across restarts, even when the RTC cannot be read.
  setenv("TZ", LOCAL_TZ_RULE, 1);
  tzset();
  homeBridgeStatus.reset();
  // Seed a key already held at reset and retain edges throughout boot.
  pinMode(BTN_REC, INPUT_PULLUP);
  pinMode(BTN_PWR, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(BTN_REC), latchUpperEdge, CHANGE);
  attachInterrupt(digitalPinToInterrupt(BTN_PWR), latchLowerEdge, CHANGE);
  noInterrupts();
  latchUpperEdge();
  latchLowerEdge();
  interrupts();
#if (PALA_WAV_TIMING || PALA_STAGE3) && ARDUINO_USB_MODE && ARDUINO_USB_CDC_ON_BOOT
  // HWCDC drops the tail of a burst when its 256-byte RX queue fills.
  // Allow one full line with CRLF plus a queued probe while the panel is busy.
  Serial.setRxBufferSize(kUsbMaxLineBytes + 2 + 256);
  // Fit a full archive reply or the post-capture trace burst in native USB TX.
  Serial.setTxBufferSize(4096);
#endif
  Serial.begin(115200);
#if PALA_BRIDGE_DISCOVERY && ARDUINO_USB_MODE && ARDUINO_USB_CDC_ON_BOOT
  Serial.onEvent(ARDUINO_HW_CDC_BUS_RESET_EVENT,
      [](void*, esp_event_base_t, int32_t, void*) { usbBusReset.store(true); });
#endif
  delay(40);
  Serial.println("\n=== Kubo Note " FIRMWARE_VERSION " ===");
#if PALA_STAGE2_BENCH
  if (esp_reset_reason() == ESP_RST_SW && restartTrace.magic == kRestartPromptTraceMagic) reportRestartPrompt(true);
  restartTrace.magic = 0;
#endif

  releasePeripheralPowerHolds();
  palaSettingsBegin();
#if PALA_STAGE3_DIAGNOSTICS
  traceDiagnostic("boot-reset", static_cast<uint32_t>(esp_reset_reason()));
#endif
  const bool fullCheck = !PALA_RECORDER_FIRST && claimNoteStorageAuditForBoot();
  importFlashSetup();
  noteConfigSeedEntropy();
  batteryBegin();

  board.VBAT_POWER_ON();

  const bool wokeFromUltraSleep = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_EXT1;
  Serial.printf("[Wake] cause=%d boot_ms=%lu\n",
                static_cast<int>(esp_sleep_get_wakeup_cause()), (unsigned long)millis());
  if (wokeFromUltraSleep) {
    // EXT1 keeps the pin that caused wake-up even when a quick tap has already
    // been released by the time Arduino setup runs. Reading only digitalRead()
    // here lost exactly those quick lower-button taps.
    const uint64_t wakePins = esp_sleep_get_ext1_wakeup_status();
    Serial.printf("[Wake] ext1 pins=0x%llx source=%s\n",
                  static_cast<unsigned long long>(wakePins),
                  (wakePins & (1ULL << BTN_PWR)) ? "pwr" : "unknown");
  }

  if (wokeFromUltraSleep) {
    noInterrupts();
    clearButtonEdges(lowerButton);
    interrupts();
    idleInputArmed = false;
  }
  resetActivity();
  powerOnPeripherals();

  const size_t psramBytes = ESP.getPsramSize();
  Serial.printf("[HW] Flash: %u MB, PSRAM: %u MB\n",
                static_cast<unsigned>(ESP.getFlashChipSize() / (1024 * 1024)),
                static_cast<unsigned>(psramBytes / (1024 * 1024)));
  const bool supportedMemory = psramFound() && psramBytes >= 8UL * 1024UL * 1024UL;
  bool recordingReady = false;
  if (supportedMemory) {
    i2c_master_Init();
    rtcSyncSystemFromChip();
#if PALA_STAGE3_DIAGNOSTICS
    traceDiagnostic("boot-rtc", timeReady.load());
#endif
    delay(50);
    audio_bsp_init();
    audio_play_init();
    recordingReady = initializeRecordingAudio();
  }
  setupRequired = (!palaHasWifi() && !PALA_BRIDGE_DISCOVERY) || !(PALA_MAC_BRIDGE || palaHasOpenAiKey());
  const bool armBootRecording = recordingReady && !fullCheck && !setupRequired;
  if (armBootRecording) initializeRecordingPriority();
  RecordingWindow bootMicrophone(armBootRecording);
  const bool storageReady = supportedMemory && initializeStorage();
  markWavBoot("layout_done");
  if (armBootRecording) completeRecordingStorageInit(storageReady);
#if PALA_STAGE3
  if (storageReady) mountArchiveMonthDeletion();
#endif
  markWavBoot("spool_checked");
  recoveryMonitorReady = app_recovery::begin();
#if PALA_STAGE3
  if (!recoveryMonitorReady) Serial.println("[Recovery] monitor unavailable");
#endif
  {
    app_recovery::SafeWindow bootDisplay;
    initializeDisplay();
  }
  markWavBoot("display_ready");
  if (!supportedMemory || !storageReady || !recordingReady) {
    app_recovery::SafeWindow bootError;
    showBootError(!supportedMemory ? "8/8 ONLY" : !storageReady ? "SD ERROR" : "MIC ERROR");
    while (true) delay(1000);
  }
  state = STATE_IDLE;
  if (fullCheck) {
    runRequestedNoteStorageAudit(showNoteStorageAuditProgress);
    if (!setupRequired) {
      initializeRecordingPriority();
      completeRecordingStorageInit(true);
    }
  }
  if (setupRequired) showSetupRequired();
  else renderReadyHome();
  markWavBoot("home_drawn");
  // Paint Home before reading the complete legacy CSV or inspecting the queue.
  // REC during those calls can already drain I2S into a private inbox WAV.
  if (!fullCheck) {
    initializeNoteCatalog(true);
    markWavBoot("catalog_done");
    initializeSyncQueue();
    markWavBoot("queue_done");
  }
  loadHomeHolidays();
  markWavBoot("holidays_done");
  loadHomeForecast();
  markWavBoot("forecast_done");
#if PALA_WORKSPACE_CALENDAR
  loadWorkspaceCalendar();
#endif
  restoreHomeDeliveryRefresh();
  markWavBoot("delivery_done");
  refreshRecordingSpace();
  markWavBoot("space_done");
  homeRefreshPending = !setupRequired;
  if (!setupRequired) beginRecordingSync(SyncTiming::OnWake);
  if (armBootRecording) bootPanelMicrophone.emplace();
  markWavBoot("setup_done");
  stage2::homeEvent("setup_done", millis());
}

void loop() {
  app_recovery::checkpoint();
#if PALA_STAGE3
  expireArchiveSettings();
#endif
#if PALA_STAGE3_DIAGNOSTICS
  pollDiagnosticInput();
#endif
#if PALA_USB_CARD_SERVICE
  pollUsbStorageRestart();
#endif
  // A press in the last part of the Home waveform may qualify only after
  // the panel has gone idle. Preserve its inbox path through the hold.
  if (bootPanelMicrophone && !note_display::bootHomeOutstanding() &&
      !(upperButton.rawDown && note_display::inBootHome(upperButton.rawAt))) {
    bootPanelMicrophone.reset();
  }
#if PALA_STAGE3
  if (state == STATE_TRANSFER && bluetoothArchiveWindowActive() && recordingRequestedDuringSync()) {
    stopBluetoothSync();
    leaveCompanion();
    return;
  }
#endif
  if (recordBeforeResumingSync()) return;
  if (state == STATE_IDLE && pendingPriorityRecording()) {
    clearLatchedPresses();
    captureMemory();
    return;
  }
  pollUsbBacklog();
  if (pollRestartConfirmation()) { delay(5); return; }
  if (pollPairingOverlay()) {
    if (state == STATE_AQUARIUM) {
      aquarium = AquariumState{};
      state = STATE_IDLE;
      idleInputArmed = false;
    }
    delay(5);
    return;
  }
#if PALA_STAGE3
  // Keep the command pump available between HELLO and AUTH, including when
  // the existing idle deadline has expired. Physical input still takes priority.
  if (state == STATE_IDLE && usbSyncChallengePending() && !sleepInputPending()) { delay(2); return; }
#endif
  if (usbSyncActive()) {
    stopBluetoothSync();
#if PALA_STAGE3
    // An authenticated USB probe must not block the scan it is waiting for.
    if (state == STATE_IDLE && !noteCatalogReady() && !sleepInputPending() && !usbSyncWorking()) {
      RecordingWindow microphone;
      maintainNoteCatalog();
    }
#endif
    if ((backlogScreen.manualConnecting && usbSyncWorking()) ||
        (backlogScreen.link != BacklogLink::Deferred &&
         (backlogScreen.link != BacklogLink::Usb || !backlogScreen.authenticated)) ||
        (PALA_STAGE3 && backlogScreen.link == BacklogLink::Deferred && recordingSync.running() && usbSyncWorking()) ||
        (PALA_STAGE3 && backlogScreen.link == BacklogLink::Usb && recorderBacklogProgressChanged())) {
      showBacklogLink(BacklogLink::Usb, backlogScreen.completed, backlogScreen.total, true);
#if PALA_STAGE3_DIAGNOSTICS
      traceDiagnostic("panel-syncing", note_display::lastPresentationVisibleAt());
#endif
    }
    if (idleInputArmed && (digitalRead(BTN_PWR) == LOW ||
        (bothButtonsUp() && upperButton.pressLatched))) cancelUsbSync();
    if (bothButtonsUp()) idleInputArmed = true;
    if (!PALA_RECORDER_FIRST && usbSyncWorking() && !recordingSync.beforeSleep()) resetActivity();
    delay(5);
    return;
  }
  if (state == STATE_AQUARIUM) {
    handleAquarium();
    delay(8);
    return;
  }
  const bool bluetoothOpen = pollBluetoothSync();
  if (bluetoothOpen && bluetoothSyncActive()) {
    const bool organized = pollBluetoothOrganization();
    if (recordBeforeResumingSync()) return;
    int completed = backlogScreen.completed, total = backlogScreen.total;
#if PALA_STAGE3
    const bool progress = backlogScreen.link == BacklogLink::Bluetooth && recorderBacklogProgressChanged();
#else
    const bool progress = takeBluetoothBacklogProgress(completed, total);
#endif
    if (backlogScreen.link == BacklogLink::Bluetooth && (organized || progress || !backlogScreen.authenticated)) {
      showBacklogLink(BacklogLink::Bluetooth, completed, total, true);
    }
    if (organized) {
      clearLatchedPresses();
      idleInputArmed = false;
    } else if (idleInputArmed && (digitalRead(BTN_PWR) == LOW ||
               (bothButtonsUp() && upperButton.pressLatched))) stopBluetoothSync();
    else if (bothButtonsUp()) idleInputArmed = true;
    if (!PALA_RECORDER_FIRST && !bluetoothHomeDeliveryOpen() && !recordingSync.beforeSleep()) resetActivity();
    delay(5);
    return;
  }
  if (bluetoothOpen && (lowerButton.pressLatched ||
      (bothButtonsUp() && upperButton.pressLatched))) stopBluetoothSync();
#if PALA_BRIDGE_DISCOVERY
  if (!bluetoothOpen && takeBluetoothRecorderRecheck() && recordingSyncAllowed()) {
    // The scan ended while the paired Bridge still has work to return. Reopen
    // with the normal link priority after a short wait in this same schedule.
    triedPreferredBluetooth = false;
    nextBackgroundAttemptAt = millis() + BACKGROUND_IDLE_MS;
  }
#endif
  if (!bluetoothOpen && !preferUsbForBacklog()) {
    if (backlogScreen.link == BacklogLink::Bluetooth) {
      backlogScreen.link = BacklogLink::Deferred;
      takeSyncHomeChanged();
      if (state == STATE_IDLE && !setupRequired) returnFromBackgroundSync();
    } else if (takeSyncHomeChanged() && state == STATE_IDLE && !setupRequired) {
      renderReadyHome();
    }
  }

  // Companion must also be serviced on a device that still needs setup.
  if (state == STATE_TRANSFER) {
    handleCompanion();
    delay(5);
    return;
  }

  // A freshly flashed device waits transparently for the local USB setup.
  // Do not start Wi-Fi Companion automatically: opening WebSerial resets the
  // ESP32 and the browser must still be able to deliver the setup command.
  if (setupRequired) {
    if (bothButtonsDown()) {
      if (!setupCompanionHoldStartedAt) setupCompanionHoldStartedAt = millis();
      else if (millis() - setupCompanionHoldStartedAt >= COMPANION_HOLD_MS) {
        setupCompanionHoldStartedAt = 0;
        enterCompanion();
      }
    } else {
      setupCompanionHoldStartedAt = 0;
    }
    delay(5);
    return;
  }

  if (state == STATE_AGENDA) {
    handleAgenda();
    delay(8);
    return;
  }

  if (state == STATE_IDLE) {
    handleIdle();
    // Let clicks settle before starting maintenance or a blocking network stage.
    if (state != STATE_IDLE || buttonInputPending(upperButton) || buttonInputPending(lowerButton) ||
        upperButton.pressLatched || lowerButton.pressLatched || !bothButtonsUp()) {
      delay(8);
      return;
    }
    if (homeRefreshPending && !note_display::bootHomeOutstanding()) {
      homeRefreshPending = false;
      RecordingWindow microphone;
      renderReadyHome();
      return;
    }
    const auto sleep = idleSleepPolicy(palaIdleSleepMinutes());
#if PALA_STAGE3
    maintainArchiveMonthDeletion();
    if (pendingPriorityRecording() || (archiveMonthDeletionActive() && !archiveMonthDeletionFailed())) {
      delay(8);
      return;
    }
#endif
    const bool catalogWasReady = noteCatalogReady();
    const bool queueWasReady = syncQueueReady();
    bool agendaMaintenanceActive = false;
    {
      RecordingWindow microphone;
      if (!catalogWasReady) maintainNoteCatalog();
#if PALA_RECORDER_FIRST
      else recoverSpooledRecordings();
#else
      else if (!recoverSpooledRecordings()) return;
      else if (!queueWasReady) maintainSyncQueue();
      else if (!backlogSyncActive && !agendaIndexReady()) {
        agendaMaintenanceActive = maintainAgendaIndex() && !agendaIndexReady();
      }
#endif
    }
    if (pendingPriorityRecording()) return;
    if (waitingManualSync && noteCatalogReady() && syncQueueReady()) {
      resetActivity();
      beginRecordingSync(SyncTiming::Manual);
      waitingManualSync = false;
      if (!recordingSync.running()) {
        backlogRequested = false;
        if (!backlogScreen.manualConnecting) renderReadyHome();
      }
    } else if ((!catalogWasReady && noteCatalogReady()) || (!queueWasReady && syncQueueReady())) {
      if (!backlogRequested && !upperButton.pressLatched && bothButtonsUp()) renderReadyHome();
    }
    if (!waitingManualSync && recordingSync.running() && !recordingSyncAllowed()) {
      recordingSync.finish();
      backlogRequested = false;
      if (backlogSyncActive) {
        stopWifi();
        backlogSyncActive = false;
        backlogSyncTotal = 0;
        renderReadyHome();
      }
    }
#if PALA_WIFI_TRIAL
    if (wifi_trial::trace().phase == 4 && !usbSyncActive() && !bluetoothSyncActive()) {
      RecordingWindow microphone;
      auto& probe = wifi_trial::trace();
      probe.sampling = true;
      resetBridgeAddressCache();
      const bool connected = palaWifiEnabled() && connectConfiguredWifi(8, 4500);
      wifi_trial::association(connected, static_cast<uint32_t>(WiFi.localIP()));
      if (connected && !::recordingRequestedDuringSync()) pairedWifiBacklog(true);
      probe.sampling = false;
      probe.phase = 5;
      stopWifi();
      resetBridgeAddressCache();
      return;
    }
    if (!usbDataConnected && wifi_trial::takeStart()) {
      resetActivity();
      beginRecordingSync(SyncTiming::Manual);
    }
#endif
    if (afterRecordingSyncPending) {
      afterRecordingSyncPending = false;
      beginRecordingSync(SyncTiming::AfterRecording);
    }
    if (idleInputArmed && millis() - lastActivityMs >= sleep.homeMs &&
        !noteSettingsRecentlyActive(millis(), sleep.companionMs)) {
      beginRecordingSync(SyncTiming::BeforeSleep);
    }
#if PALA_STAGE3 && PALA_BRIDGE_DISCOVERY && PALA_WORKSPACE_CALENDAR
    // Keep the normal loop pumping USB before a blocking queue or radio stage.
    // Input, an open BLE link and the existing sleep and manual deadlines win.
    if (!bluetoothOpen && usbDataConnected && usbWorkspaceRetryPending() && !sleepInputPending() &&
        millis() - lastActivityMs < sleep.homeMs &&
        (!homeRefreshProbing || millis() - homeRefreshStartedAt < kHomeRefreshProbeMs)) {
      delay(2);
      return;
    }
#endif
    // Deliver queued recordings before probing separately for Home metadata.
    if (!bluetoothOpen && !backlogRequested && !backlogSyncActive && pollManualHomeRefresh(sleep.homeMs)) {
      if (pendingPriorityRecording()) return;
      delay(8);
      return;
    }
    if (!bluetoothOpen) handleBackgroundBrain(sleep);
#if PALA_STAGE3 && PALA_BRIDGE_DISCOVERY
    if (!bluetoothOpen && state == STATE_IDLE && !pendingPriorityRecording() && pollAcceptedWifiWork(sleep)) return;
#endif
    if (pendingPriorityRecording()) return;
    // The USB probe can paint Sync without starting a Wi-Fi backlog.
    // Close it after either a drained queue or a cancelled recording schedule.
    const bool finishedUsb = backlogScreen.link == BacklogLink::Usb &&
                             !recordingSync.running() && !waitingManualSync;
    if ((backlogScreen.manualConnecting || finishedUsb) && !manualHomeRefreshRequest() &&
        !backlogRequested && !backlogSyncActive && !usbSyncActive() && !bluetoothOpen) {
      RecordingWindow microphone;
      renderReadyHome();
    }
    // A panel refresh or Wi-Fi probe can service a newly authenticated USB session.
    if (usbSyncActive() || bluetoothSyncActive() || bluetoothOpen ||
        backlogScreen.link == BacklogLink::Bluetooth) {
      delay(8);
      return;
    }
    const uint32_t now = millis();
    const bool deliveryFollowupDue = homeDeliveryNeedsBluetoothFollowup(now);
    const bool deliveryWakeWindow = homeDeliveryKeepingBluetoothAwake(now);
    const bool followDeliveryOverBluetooth = (deliveryFollowupDue || deliveryWakeWindow) &&
                                              canFollowHomeDeliveryOverBluetooth();
    const bool keepAwakeForDelivery = deliveryWakeWindow && followDeliveryOverBluetooth;
#if PALA_WORKSPACE_CALENDAR
    static uint32_t nextWorkspaceBluetoothAt = 0;
    const bool workspaceBluetoothDue = workspaceCalendarRefreshPending() && canFollowHomeDeliveryOverBluetooth() &&
        (!nextWorkspaceBluetoothAt || static_cast<int32_t>(now - nextWorkspaceBluetoothAt) >= 0);
#else
    const bool workspaceBluetoothDue = false;
#endif
    const bool deliveryBluetoothDue = deliveryFollowupDue && followDeliveryOverBluetooth;
    if (state == STATE_IDLE && !backlogRequested && !backlogSyncActive &&
        (now - lastActivityMs < sleep.homeMs || keepAwakeForDelivery) &&
        (deliveryBluetoothDue || workspaceBluetoothDue)) {
      if (deliveryBluetoothDue) homeDeliveryBluetoothAttempted(now);
#if PALA_WORKSPACE_CALENDAR
      if (workspaceBluetoothDue) nextWorkspaceBluetoothAt = now + 15000;
#endif
      if (startBluetoothHomeDelivery()) return;
    }
    // A completed manual check can arrive while another screen or link is busy.
    if (state == STATE_IDLE && !backlogRequested && !backlogSyncActive &&
        backlogScreen.link == BacklogLink::Deferred && !preferUsbForBacklog() &&
        millis() - lastActivityMs < sleep.homeMs && manualHomeFeedbackNeedsRedraw()) {
      RecordingWindow microphone;
      renderReadyHome();
    }
    if (state == STATE_IDLE) refreshHomeMetadataWhenIdle(sleep.homeMs);
    if (state == STATE_IDLE && !backlogRequested && !backlogSyncActive &&
        bothButtonsUp() && !upperButton.pressLatched && !lowerButton.pressLatched && !preferUsbForBacklog()) {
      if (!PALA_RECORDER_FIRST) maintainNoteTrash();
    }
    if (state == STATE_IDLE &&
        static_cast<int32_t>(millis() - nextHomeClockCheckAt) >= 0) {
      nextHomeClockCheckAt = millis() + 60000UL;
      const String day = localDayKey();
      const auto usage = homeDeliveryCounts().codexAt(time(nullptr), palaPrefersWeeklyCodexLimit());
      if (day != displayedHomeDay || usage != displayedHomeUsage) renderReadyHome();
    }
    // A verified link may have closed without changing any other Home data.
    if (state == STATE_IDLE && backlogScreen.link == BacklogLink::Deferred &&
        !backlogSyncActive && !preferUsbForBacklog() && bothButtonsUp() &&
        !upperButton.pressLatched && !lowerButton.pressLatched && homeBridgeStatus.needsRedraw()) {
      renderReadyHome();
    }
    if (state == STATE_IDLE &&
        idleInputArmed && bothButtonsUp() && !upperButton.gesture.pending() &&
        !lowerButton.gesture.pending() && !upperButton.pressLatched && !lowerButton.pressLatched &&
        !usbSyncActive() && !bluetoothSyncActive()) {
      if (millis() - lastActivityMs >= sleep.homeMs && !recordingSyncAllowed() && !keepAwakeForDelivery &&
          noteCatalogReady() && !waitingManualSync && !agendaMaintenanceActive &&
          !noteSettingsRecentlyActive(millis(), sleep.companionMs)) {
        // The lock overlays the last e-paper frame. If a link ended without
        // updating the display, restore Home before drawing the sleep lock.
        if (manualHomeFeedbackNeedsRedraw() || backlogScreen.link != BacklogLink::Deferred ||
            backlogScreen.manualConnecting || backlogScreen.total > 0) {
          RecordingWindow microphone;
          renderReadyHome();
          return;
        }
        retainSyncQueueRecovery();
        enterUltraSleep();
      }
    }
  }
  delay(8);
}
