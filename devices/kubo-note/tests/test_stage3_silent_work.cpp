#define RTC_DATA_ATTR
#define PALA_STAGE3 1
#define PALA_BRIDGE_DISCOVERY 1
#define PALA_WORKSPACE_CALENDAR 1
#define NOTES_DIR "/notes"

#include "archive_month_job.h"
#include "catalog_storage.h"
#include "monthly_recordings.h"
#include "home_almanac.h"
#include "home_dashboard.h"
#include "home_refresh_result.h"
#include "display_pipeline.h"
#include "http_response.h"
#include "home_delivery_refresh.h"
#include "owner_trace.h"
#include "ui_locale.h"
#include "recorder_work.h"
#include "recording_parts.h"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <charconv>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <type_traits>

namespace fs = std::filesystem;
using String = std::string;
String storedHome;
bool writableHome = true;
bool completeManualHomeRefresh(uint32_t, HomeRefreshResult = HomeRefreshResult::Error);
void startManualHomeRefresh();
uint32_t manualHomeRefreshRequest();
int recorderAwaitingFilingCount();
constexpr int W = 200;
using note_ui::TextId;
enum class HomeCountIcon { None, Notes, Stopwatch };
struct HomeRow {
  int open = -1;
  TextId label = TextId::Empty;
  bool checked = false;
  HomeCountIcon icon = HomeCountIcon::None;
  String value;
} painted;
String palaUiLanguage() { return "en"; }
auto screenLanguage() { return note_ui::Language::English; }
void drawHomeOpenLabel(int, bool) {}
void drawHomeDeliveryLabel(int, bool checked, TextId text, note_ui::Language) {
  painted.label = text;
  painted.checked = checked;
}
void drawHomeDeliveryCount(int, int count, HomeCountIcon icon) {
  if (icon == HomeCountIcon::Notes) painted.open = count;
  else { painted.value = std::to_string(count); painted.icon = icon; }
}
void drawHomeDeliveryValue(int, const char* value) { painted.value = value; painted.icon = HomeCountIcon::None; }
uint32_t homeNow = 0, homeDeadline = 0;
uint32_t millis() { return homeNow; }
String localCheckTime = "2026-12-02 15:48";
String currentUtcIso() { return "2026-12-02T14:48:00Z"; }
String utcToLocalDeviceLabel(const String&) { return localCheckTime; }
namespace note_display {
bool present(Refresh, void (*)(), bool) { return true; }
}

void delay(uint32_t ms) { homeNow += ms; }
uint32_t wifiFollowupBudget(uint32_t requested) {
  return std::min(requested, homeNow < homeDeadline ? homeDeadline - homeNow : 0);
}
bool recPending = false;
bool recordingRequestedDuringSync() { return recPending; }
bool workspaceCalendarFresh() { return true; }
bool manualWorkspaceRefreshFailed() { return false; }
void requestManualWorkspaceRefresh() {}
void requestWorkspaceCalendarRefresh() {}
namespace delivery_journal {
bool needsAccount(int) { return false; }
}
struct ProviderClient {
  struct Peer { String host = "home.local", token = "test"; uint16_t port = 8443; } peer;
  String response, request;
  size_t at = 0;
  uint32_t connectDelay = 0, byteDelay = 0, nextByte = 0;
  int connects = 0;
  auto& bridge() { return peer; }
  bool connect(const char*, uint16_t, uint32_t timeout) {
    ++connects;
    delay(std::min(connectDelay, timeout));
    return connectDelay < timeout;
  }
  void setTimeout(uint32_t) {}
  size_t write(const uint8_t* data, size_t length) {
    request.assign(reinterpret_cast<const char*>(data), length);
    return length;
  }
  bool available() const { return at < response.size() && millis() >= nextByte; }
  bool connected() const { return at < response.size(); }
  int read() { nextByte = millis() + byteDelay; return response[at++]; }
};
bool palaPrefersWeeklyCodexLimit() { return false; }
String palaStoredDeliveryCounts() { return storedHome; }
bool palaStoreDeliveryCounts(const String& counts) {
  if (!writableHome) return false;
  storedHome = counts;
  return true;
}
constexpr char directory[] = "./sdcard/.pala-work";
constexpr size_t maxActive = 4096;
bool loaded = true;
std::vector<NoteEntry> noteIndex;
std::vector<int> obsolete;
std::vector<recorder_work::RetainedJob> retainedJobs;
enum class SyncQueueKind { None, Audio, Organization };
struct SyncQueueEntry { int note; SyncQueueKind kind; };
void refreshProcessingStatus();
extern std::vector<int> conflictingSilenceLogs;
void startRecorderWork();
recorder_work::Claim claimRecorderDelivery(int, const String&, const String& = String());
String recorderDeliveryStatus(int, const String& = String());
struct DirectoryEntry { char d_name[256]{}; };
struct WorkDirectory {
  std::vector<std::string> names;
  size_t position = 0;
  DirectoryEntry entry;
};
WorkDirectory* cursor = nullptr;
bool failRecorderDirectoryRead = false;
int recorderDirectoryReads = 0;
int makeWorkDirectory(const char* path) {
  fs::create_directories(path);
  return 0;
}
WorkDirectory* opendir(const char* path) {
  auto* dir = new WorkDirectory;
  for (const auto& entry : fs::directory_iterator(path)) dir->names.push_back(entry.path().filename().string());
  std::sort(dir->names.begin(), dir->names.end());
  return dir;
}
const DirectoryEntry* readdir(WorkDirectory* dir) {
  ++recorderDirectoryReads;
  if (failRecorderDirectoryRead) {
    errno = EIO;
    return nullptr;
  }
  if (dir->position == dir->names.size()) return nullptr;
  std::snprintf(dir->entry.d_name, sizeof(dir->entry.d_name), "%s", dir->names[dir->position++].c_str());
  return &dir->entry;
}
int closedir(WorkDirectory* dir) { delete dir; return 0; }
bool pendingPriorityRecording() { return false; }
struct TestSerial { void printf(const char*, ...) {} } Serial;
std::string workPath(int note, const char* suffix);
std::string archivePath(int note, const char* ext);
bool recorderArchivedNoSpeech(int note);
auto storedNoteTranscript(int note) { return note_transcript::inspect(archivePath(note, "txt").c_str()); }
bool noteHasCommittedTranscript(int note) { return note_transcript::committed(storedNoteTranscript(note)); }
String queueField(int note, const char* key, const char* archivedValue) {
  String field;
  assert(note_transcript::readField(workPath(note, ".queue").c_str(), key, field));
  return field.empty() && recorderArchivedNoSpeech(note) ? archivedValue : field;
}
String noteQueueState(int note) { return queueField(note, "state=", "blocked"); }
String noteQueueError(int note) { return queueField(note, "error=", "no speech recognized"); }
String noteMetaPath(int note) { return "/notes/note_" + std::to_string(note) + ".meta"; }
bool writeNoteMeta(int note, const char*, const char* utc) {
  std::ofstream output("./sdcard" + noteMetaPath(note)); output << utc;
  return bool(output);
}
uint32_t esp_rom_crc32_le(uint32_t, const uint8_t*, size_t) { std::abort(); }

void paintHomeRow();
bool manualHomeFeedbackNeedsRedraw();

namespace manual_poll {
struct RecordingWindow {};
enum class BacklogLink { Deferred, Usb, Bluetooth, Wifi };
void showManualProbe(BacklogLink) {}
bool usbSyncChallengePending() { return false; }
constexpr uint32_t BACKGROUND_IDLE_MS = 5000;
bool backlogRequested = false, backlogSyncActive = false;
uint32_t nextHomeWeatherCheckAt = 0;
int64_t retryHomeWeatherAfter = 0;
struct { bool pressLatched = false; } upperButton, lowerButton;
bool bothButtonsUp() { return true; }
String localDayKey() { return "2026-12-22"; }
bool homeForecastNeedsRefresh(const String&, int64_t) { return true; }
bool homeHolidaysNeedRefresh(int) { return true; }
bool homeNoteNameNeedsRefresh() { return true; }
bool homeDeliveryNeedsRefresh(uint32_t) { return true; }
bool homeDeliveryNeedsFollowup(uint32_t) { return false; }
void homeDeliveryRefreshAttempted(uint32_t) {}
bool workspaceCalendarRefreshPending() { return true; }
bool recordingSyncAllowed() { return true; }
bool queuedAudio = false;
bool hasQueuedAudio() { return queuedAudio; }
struct { BacklogLink link = BacklogLink::Deferred; bool manualConnecting = false; int total = 0; } backlogScreen;
bool slept = false;
void retainSyncQueueRecovery() {}
void enterUltraSleep() { slept = true; }
enum class WifiBacklog { Unavailable, Ready };
bool usbDataConnected = false, wifiEnabled = false, bleEnabled = false, wifiReady = false;
bool preferBle = false;
WifiBacklog wifiPeer = WifiBacklog::Ready;
enum class WorkspaceCalendarWrite { Rejected, Offline, Online };
int workspaceQueries = 0, optionalQueries = 0, idleQueries = 0, peerQueries = 0;
bool recDuringProbe = false;
uint32_t workspaceDelay = 0;
void setWifiFollowupDeadline(uint32_t start, uint32_t budget) {
  homeDeadline = budget ? start + budget : 0;
}
WorkspaceCalendarWrite refreshWorkspaceCalendar() {
  ++workspaceQueries;
  assert(homeDeadline && wifiFollowupBudget(12001) <= 12000);
  delay(std::min(workspaceDelay, wifiFollowupBudget(UINT32_MAX)));
  return WorkspaceCalendarWrite::Online;
}
void markWorkspaceCalendarOffline() {}

uint32_t lastActivityMs = 0;
int wifiQueries = 0, bleStarts = 0;
HomeRefreshResult wifiResult = HomeRefreshResult::Full;
bool usbSyncActive() { return false; }
bool bluetoothSyncActive() { return false; }
bool bluetoothEnrollmentOpen() { return false; }
bool palaBluetoothEnabled() { return bleEnabled; }
bool palaWifiEnabled() { return wifiEnabled; }
bool palaHasWifi() { return true; }
bool palaPreferBluetooth() { return preferBle; }
int notePeerCount() { return 1; }
bool startBluetoothSync() { ++bleStarts; return true; }
bool connectConfiguredWifi(int, int) { return wifiReady; }
WifiBacklog pairedWifiBacklog(bool home) {
  assert(home);
  ++peerQueries;
  if (recDuringProbe) recPending = true;
  return wifiPeer;
}
bool refreshHomeDelivery(bool manual = false, HomeRefreshResult* result = nullptr) {
  if (!manual) { ++idleQueries; return false; }
  ++wifiQueries;
  if (result) *result = wifiResult;
  return false;  // Data may be freshly verified and unchanged.
}
bool refreshHomeForecast() { ++optionalQueries; return false; }
bool refreshHomeHolidays() { ++optionalQueries; return false; }
bool refreshHomeNoteName() { ++optionalQueries; return false; }
void stopWifi() {}
void resetBridgeAddressCache() {}
void renderReadyHome() { backlogScreen = {}; paintHomeRow(); }
}

struct BatteryReading { bool valid; int percent; };
BatteryReading readBattery() { return {true, 80}; }
int paintedHeader = -1;
void showIdle(int count, int) { paintedHeader = count; }
#include "stage3_silent_work.inc"

void checkManualPoll() {
  using namespace manual_poll;
  wifiEnabled = wifiReady = true;
  lastActivityMs = homeNow;
  requestManualHomeRefresh();
  homeNow += 40000; // A long backlog ran before Home could use its first probe.
  lastActivityMs = homeNow;
  pollManualHomeRefresh(60000);
  assert(wifiQueries == 1 && !manualHomeRefreshRequest());
  assert(workspaceQueries == 1 && optionalQueries == 3 && !homeDeadline);
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed);

  wifiResult = HomeRefreshResult::Error;
  bleEnabled = true;
  requestManualHomeRefresh();
  pollManualHomeRefresh(60000);
  assert(manualHomeRefreshRequest() && bleStarts == 1);
  // A valid /ready followed by a failed /home must yield directly to BLE.
  assert(workspaceQueries == 1 && optionalQueries == 3 && !homeDeadline);
  homeNow += 35001; // No peer returned an authenticated receipt.
  pollManualHomeRefresh(60000);
  assert(!manualHomeRefreshRequest());
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshError);

  // REC during the readiness probe must cancel before a Home or Workspace GET.
  recDuringProbe = true;
  requestManualHomeRefresh();
  assert(pollManualHomeRefresh(60000));
  assert(manualHomeRefreshRequest() && wifiQueries == 2 && !homeRefreshTriedWifi);
  assert(workspaceQueries == 1 && optionalQueries == 3 && !homeDeadline);
  recPending = recDuringProbe = false;
  wifiResult = HomeRefreshResult::Full;
  workspaceDelay = 9000;
  lastActivityMs = homeNow;
  assert(!pollManualHomeRefresh(60000));
  assert(!manualHomeRefreshRequest() && workspaceQueries == 2 && optionalQueries == 3 && !homeDeadline);
  assert(homeNow - lastActivityMs == 8500);
  workspaceDelay = 0;

  // A Wi-Fi association by itself must not authorize idle metadata requests.
  wifiPeer = WifiBacklog::Unavailable;
  peerQueries = workspaceQueries = optionalQueries = 0;
  queuedAudio = true;
  refreshHomeMetadataWhenIdle(60000);
  assert(!peerQueries && !idleQueries && !workspaceQueries && !optionalQueries);
  queuedAudio = false;
  homeNow += 15000;
  refreshHomeMetadataWhenIdle(60000);
  assert(peerQueries == 1 && !idleQueries && !workspaceQueries && !optionalQueries && !homeDeadline);
  wifiPeer = WifiBacklog::Ready;
  retryHomeWeatherAfter = 0;
  homeNow += 15000;
  refreshHomeMetadataWhenIdle(60000);
  assert(peerQueries == 2 && idleQueries == 1 && workspaceQueries == 1 && optionalQueries == 3 && !homeDeadline);

  wifiReady = bleEnabled = false;
  requestManualHomeRefresh();
  pollManualHomeRefresh(60000);
  assert(!manualHomeRefreshRequest());
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshError);

  // A late manual result stays on the last Home image and does not hold sleep.
  bleEnabled = preferBle = true;
  lastActivityMs = homeNow;
  requestManualHomeRefresh();
  pollManualHomeRefresh(15000);
  homeNow += 16000;
  localCheckTime = "2026-12-02 21:09";
  pollManualHomeRefresh(15000);
  assert(!manualHomeRefreshRequest());
  sleepAtIdleDeadline();
  if (!slept) sleepAtIdleDeadline();  // Allow the normal pre-lock Home repaint.
  assert(slept);
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshError && painted.value == "21:09");
}


constexpr char capture[] = "2026-11-25T12:30:00Z";
void captureJob(int note, std::string_view reason = "no speech recognized") {
  assert(reserveRecorderWork(note, capture));
  fs::create_directories(fs::path(archivePath(note,"wav")).parent_path());
  std::array<uint8_t, 46> wav{
      'R','I','F','F', 38,0,0,0,'W','A','V','E','f','m','t',' ',16,0,0,0,1,0,1,0,
      0x80,0x3e,0,0,0,0x7d,0,0,2,0,16,0,'d','a','t','a',2,0,0,0,0,0};
  std::ofstream(archivePath(note,"wav"),std::ios::binary).write(
      reinterpret_cast<const char*>(wav.data()),wav.size());
  if (!reason.empty()) {
    std::ofstream queue(workPath(note,".queue"));
    queue << "state=blocked\nerror=" << reason << "\n";
  }
}
void checkPassiveHomeHttp() {
  const auto homeGet = [](ProviderClient& client, const char* path, String& body) {
    return passiveBridgeGet(client, path, {{"X-Pala-Home", "1"}}, {200}, 5500, 96, body);
  };
  const auto readyGet = [](ProviderClient& client, String& body) {
    return passiveBridgeGet(client, "/pala/ready", {{"X-Pala-Receipts", "1"}, {"X-Pala-Home", ""},
        {"X-Pala-Result", "42"}, {"X-Pala-Delivery", "1"}, {"X-Pala-Reasons", "1"}, {"X-Pala-Note", "42"}},
        {200, 409, 502, 503}, 2000, 160, body);
  };
  String payload;
  ProviderClient slow;
  slow.response = "HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\ncomplete";
  slow.byteDelay = 40;
  homeNow = 0;
  homeDeadline = 1600;
  assert(homeGet(slow, "/pala/home?v=4", payload) == -1);
  assert(homeNow == homeDeadline && payload.empty() && slow.at > slow.response.find("\r\n\r\n"));
  assert(homeGet(slow, "/pala/home?v=3", payload) == -1 && slow.connects == 1);

  ProviderClient oldBridge;
  homeNow = 0;
  homeDeadline = 2000;
  oldBridge.response = "HTTP/1.1 404 Not Found\r\n";
  oldBridge.byteDelay = 30;
  assert(homeGet(oldBridge, "/pala/home?v=4", payload) == 404);
  assert(homeGet(oldBridge, "/pala/home?v=3", payload) == -1 && oldBridge.connects == 1);

  ProviderClient ready;
  homeNow = 0;
  ready.response = slow.response;
  assert(homeGet(ready, "/pala/home?v=3", payload) == 200 && payload == "complete");
  assert(ready.request.find("X-Pala-Home: 1\r\n") != String::npos);
  assert(ready.request.find("Host: home.local:8443\r\n") != String::npos);

  ProviderClient busy;
  busy.response = "HTTP/1.1 503 Service Unavailable\r\nContent-Length: 15\r\n\r\n{\"ready\":false}";
  payload.clear();
  assert(readyGet(busy, payload) == 503 && payload == "{\"ready\":false}");
  assert(busy.request.find("X-Pala-Home") == String::npos);
  assert(busy.request.find("X-Pala-Result: 42\r\n") != String::npos);
  assert(busy.request.find("Authorization: Bearer test\r\n") != String::npos);

  ProviderClient refused;
  const String reason = "{\"reason\":\"processing_disabled\"}";
  refused.response = "HTTP/1.1 409 Conflict\r\nContent-Length: " + std::to_string(reason.size()) + "\r\n\r\n" + reason;
  assert(readyGet(refused, payload) == 409 && payload == reason);

  ProviderClient oversized;
  oversized.response = "HTTP/1.1 200 OK\r\nContent-Length: 161\r\n\r\n" + String(161, 'x');
  payload.clear();
  assert(readyGet(oversized, payload) == -1 && payload.empty());

  ProviderClient slowReady;
  slowReady.response = busy.response;
  slowReady.byteDelay = 40;
  assert(readyGet(slowReady, payload) == -1 && homeNow == homeDeadline && payload.empty());
}

void checkSparseHomeReply() {
  const String baseline = "h4,3,0,10:32,1795000900,75,1795003600,29,1795259200";
  bool changed = false;
  assert(storeHomeDelivery(baseline, changed));
  assert(storeManualHomeDelivery("h2,-1,0,-", changed) && !changed && storedHome == baseline);
  assert(storeManualHomeDelivery("h4,-1,0,-,1795000900,70,1795003600,29,1795259200", changed));
  assert(homeDeliveryCounts().generalOpen == 3 && homeDeliveryCounts().fiveHours.remaining == 70);
  assert(String(homeDeliveryCounts().lastDelivery) == "10:32");
  assert(storeManualHomeDelivery("h2,0,0,-", changed));
  assert(homeDeliveryCounts().generalOpen == 0 && homeDeliveryCounts().fiveHours.remaining == 70);
  assert(homeDeliveryCounts().sampleExpiresAt == 1795000900);
  const String persisted = storedHome;
  assert(!storeManualHomeDelivery("h4,4,-1,-,broken", changed) && storedHome == persisted);

  writableHome = false;
  assert(storeManualHomeDelivery("h2,2,0,-", changed) && changed);
  assert(storedHome == persisted && homeDeliveryCounts().generalOpen == 2);
  localCheckTime = "2026-12-02 10:42";
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed && painted.value == "10:42");
  writableHome = true;
  assert(storeHomeDelivery(baseline, changed));
}

void checkHomeFilingCount() {
  const int first = monthly_recordings::makeId(7, capture);
  const int second = monthly_recordings::makeId(8, capture);
  captureJob(first, "");
  captureJob(second, "");
  assert(registerRecorderWork(first) && registerRecorderWork(second));
  // An audio job with no final acceptance marker may have sent only some parts.
  assert(recorderAwaitingFilingCount() == 0);
  paintHomeHeader();
  assert(paintedHeader == 2);
  assert(markRecorderProcessing(first) && markRecorderProcessing(first));
  assert(recorderAwaitingFilingCount() == 1);
  paintHomeHeader();
  assert(paintedHeader == 1);
  assert(markRecorderProcessing(second) && recorderAwaitingFilingCount() == 2);
  paintHomeHeader();
  assert(paintedHeader == 0);

  bool homeChanged = false;
  assert(storeHomeDelivery("h2,9,0,11:27", homeChanged));
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  startRecorderWork();
  assert(recorderAwaitingFilingCount() == -1);
  paintHomeRow();
  assert(painted.open == 9 && !painted.checked && painted.value == "-");
  assert(!manualHomeFeedbackNeedsRedraw());
  while (!scanRecorderWorkSlice()) assert(recorderAwaitingFilingCount() == -1);
  assert(recorderAwaitingFilingCount() == 2);
  paintHomeHeader();
  assert(paintedHeader == 0);
  assert(manualHomeFeedbackNeedsRedraw());
  paintHomeRow();
  assert(painted.label == TextId::HomeWaiting && !manualHomeFeedbackNeedsRedraw());
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Partial));

  paintHomeRow();
  assert(painted.open == 9 && !painted.checked && painted.label == TextId::HomeWaiting &&
         painted.icon == HomeCountIcon::Stopwatch && painted.value == "2");

  // A provider error after acceptance is unresolved, also on the next boot.
  { std::ofstream queue(workPath(first, ".queue")); queue << "state=blocked\nerror=authorization failed\n"; }
  assert(clearRecorderProcessing(first) && recorderAwaitingFilingCount() == 2);
  startRecorderWork();
  while (!scanRecorderWorkSlice()) assert(recorderAwaitingFilingCount() == -1);
  assert(recorderAwaitingFilingCount() == 2);
  assert(note_transcript::storeOnce(archivePath(first, "txt").c_str(), "Complete transcript."));
  assert(registerRecorderWork(first) && recorderAwaitingFilingCount() == 2);
  paintHomeHeader();
  assert(paintedHeader == 0);
  const String digest(64, 'a');
  assert(claimRecorderDelivery(first, digest) == recorder_work::Claim::Granted);
  bool changed = false;
  const String previous = "h4,9,2,14:31,1795000900,32,1795003600,29,1795259200";
  assert(storeHomeDelivery(previous, changed) && changed);
  assert(!finishRecorderDelivery(first, String(64, 'b')) && storedHome == previous);
  // Receipt before completion, including a final timestamp in the same minute.
  startManualHomeRefresh();
  assert(finishRecorderDelivery(first, digest) && recorderAwaitingFilingCount() == 1);
  paintHomeHeader();
  assert(paintedHeader == 0);
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackNeedsRedraw()); // The paired re-read must also repaint the delivery.
  auto snapshot = homeDeliveryCounts();
  assert(snapshot.generalOpen == -1 && !snapshot.lastDelivery[0]);
  assert(snapshot.waiting == 2 && snapshot.fiveHours.remaining == 32);
  // A confirmed receipt can land just as the passive Wi-Fi window expires.
  assert(homeDeliveryNeedsRefresh(millis()));
  // Persist the unknown fields through a reset, then accept a real same-minute result.
  assert(parseHomeDashboard(storedHome, snapshot) && snapshot.generalOpen == -1 && !snapshot.lastDelivery[0]);
  const String updated = "h2,10,0,14:31";
  assert(storeHomeDelivery(updated, changed) && changed);
  assert(finishRecorderDelivery(first, digest) && storedHome == updated);
  snapshot = homeDeliveryCounts();
  assert(snapshot.generalOpen == 10 && String(snapshot.lastDelivery) == "14:31");

  { std::ofstream queue(workPath(second, ".queue")); queue << "state=blocked\nerror=no speech recognized\n"; }
  assert(clearRecorderProcessing(second) && recorderAwaitingFilingCount() == 0);
  assert(recorderArchivedNoSpeech(second) && fs::exists(receiptPath(first)));
  paintHomeRow();
  assert(painted.open == 10 && painted.checked && painted.label == TextId::Delivered && painted.value == "14:31");

  // A historical receipt replay during a later check cannot claim that check.
  startManualHomeRefresh();
  const auto superseded = manualHomeRefreshRequest();
  startManualHomeRefresh();
  assert(!completeManualHomeRefresh(superseded, HomeRefreshResult::Full));
  const auto request = manualHomeRefreshRequest();
  assert(finishRecorderDelivery(first, digest));
  assert(completeManualHomeRefresh(request, HomeRefreshResult::Full));
  assert(!completeManualHomeRefresh(request, HomeRefreshResult::Error));
  homeNow += 30000;  // Still on the transfer screen.
  assert(manualHomeFeedbackNeedsRedraw());
  paintHomeRow();
  assert(String(note_ui::text(note_ui::Language::Slovak, painted.label)) == "Obnovené");
  assert(!painted.checked && painted.value == "15:48" && painted.open == 10);
  // Two background refreshes and passage into another day keep the manual time.
  homeNow += 86400000;
  localCheckTime = "2026-12-03 08:05";
  assert(storeHomeDelivery("h2,3,0,14:31", changed) && changed);
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed && painted.value == "15:48" && painted.open == 3);
  assert(storeHomeDelivery("h2,2,0,11:00", changed) && changed);
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed && painted.value == "15:48" && painted.open == 2);
  assert(!manualHomeFeedbackNeedsRedraw());

  // Starting another request leaves the last completed result until its outcome is known.
  startManualHomeRefresh();
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed && painted.value == "15:48");
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Partial));
  paintHomeRow();
  assert(String(note_ui::text(note_ui::Language::Slovak, painted.label)) == "Obnovené");
  assert(painted.value == "08:05");
  startRecorderWork();
  paintHomeRow();
  assert(painted.value == "-" && !manualHomeFeedbackNeedsRedraw());
  while (!scanRecorderWorkSlice()) {}
  assert(recorderAwaitingFilingCount() == 0 && manualHomeFeedbackNeedsRedraw());
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshed && painted.value == "08:05");

  localCheckTime = "time not set";
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest()));
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshError && painted.value == "-");
  localCheckTime = "2026-12-03 08:07";
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest()));
  paintHomeRow();
  assert(painted.label == TextId::HomeRefreshError && painted.value == "08:07");

  // A failed snapshot write must hide old values without blocking the receipt.
  const int third = monthly_recordings::makeId(9, capture);
  captureJob(third, "");
  assert(note_transcript::storeOnce(archivePath(third, "txt").c_str(), "Third transcript."));
  assert(registerRecorderWork(third) && claimRecorderDelivery(third, digest) == recorder_work::Claim::Granted);
  // Late receipt supersedes even a result that has already reached Home.
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  writableHome = false;
  assert(finishRecorderDelivery(third, digest));
  paintHomeRow();
  assert(painted.open == -1 && !painted.checked && painted.value == "-");
  writableHome = true;
  assert(storeHomeDelivery(updated, changed) && changed);
  paintHomeRow();
  assert(painted.open == 10 && painted.checked && painted.value == "14:31");
}

void checkRetainedFilingEvidence() {
  localCheckTime = "2026-12-03 09:12";
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Partial));
  const int held = monthly_recordings::makeId(20, capture);
  captureJob(held, "");
  assert(registerRecorderWork(held) && markRecorderProcessing(held));
  assert(fs::remove(archivePath(held, "wav")));
  const auto marker = workPath(held, ".processing");
  fs::rename(marker, marker + ".bak");
  startRecorderWork();
  while (!scanRecorderWorkSlice()) assert(recorderAwaitingFilingCount() == -1);
  assert(noteIndex.empty() && recorderAwaitingFilingCount() == 1);
  paintHomeRow();
  assert(painted.label == TextId::HomeWaiting && painted.value == "1");

  std::ofstream(marker) << "damaged";
  retryRetainedRecorderWork();
  while (!scanRecorderWorkSlice()) {}
  assert(recorderAwaitingFilingCount() == -1);
  assert(discardRecorderArchiveWork(held) && recorderAwaitingFilingCount() == 0);
  paintHomeRow();  // No delivery took place, so the last check becomes visible again.
  assert(painted.label == TextId::HomeRefreshed && painted.value == "09:12");

  // A claim or selected plan proves that the Bridge had the full transcript.
  // Recovery must not re-offer the WAV if the TXT and acceptance marker were lost.
  for (const char* suffix : {".claim", ".plan"}) {
    captureJob(held, "");
    std::ofstream(workPath(held, suffix)) << (String(suffix) == ".claim" ? String(64, 'b') : "V2");
    startRecorderWork();
    while (!scanRecorderWorkSlice()) {}
    assert(noteIndex.empty() && recorderAwaitingFilingCount() == 1);
    std::ofstream(workPath(held, suffix)) << "damaged";
    retryRetainedRecorderWork();
    while (!scanRecorderWorkSlice()) {}
    assert(noteIndex.empty() && recorderAwaitingFilingCount() == -1);
    assert(discardRecorderArchiveWork(held));
  }
}

void run() {
  fs::create_directories(directory);
  fs::create_directories("./sdcard/notes");
  monthly_recordings::firstNewSequence = 3;
  checkPassiveHomeHttp();
  checkHomeFilingCount();
  checkManualPoll();
  checkRetainedFilingEvidence();
  checkSparseHomeReply();
  const int legacy = monthly_recordings::makeId(2,capture);
  const int current = monthly_recordings::makeId(3,capture);
  const int next = monthly_recordings::makeId(4,capture);
  const int blocked = monthly_recordings::makeId(5,capture);

  // An older firmware left its terminal status and job in the active directory.
  captureJob(legacy);
  assert(loadJob(legacy, true) && noteIndex.empty() && obsolete == std::vector<int>{legacy});
  assert(fs::exists(workPath(legacy,".job")) && recorderArchivedNoSpeech(legacy));
  assert(noSpeechPath(legacy).find("/notes/202611/") != std::string::npos);
  // Simulate restart after status publication and after partial active cleanup.
  fs::remove(workPath(legacy,".queue"));
  obsolete.clear();
  assert(loadJob(legacy, true) && obsolete == std::vector<int>{legacy});
  assert(cleanup(legacy) && !fs::exists(workPath(legacy,".job")));
  assert(noteQueueState(legacy) == "blocked" && noteQueueError(legacy) == "no speech recognized");
  assert(fs::file_size(archivePath(legacy,"wav")) == 46);

  captureJob(current, "");
  for (unsigned index=1; index<maxActive; ++index) noteIndex.push_back({int(index), "", true, false});
  assert(loadJob(current, false) && noteIndex.size() == maxActive);
  assert(markRecorderProcessing(current) && recorderProcessingPending());
  assert(!reserveRecorderWork(next,capture));
  { std::ofstream queue(workPath(current,".queue")); queue << "state=blocked\nerror=no speech recognized\n"; }
  assert(clearRecorderProcessing(current) && clearRecorderProcessing(current));
  assert(noteIndex.size() == maxActive-1 && !recorderProcessingPending() && reserveRecorderWork(next,capture));
  assert(!fs::exists(workPath(current,".job")) && !fs::exists(workPath(current,".processing")));
  assert(noSpeechPath(current).find("/recordings/202611/") != std::string::npos);
  assert(recorderArchivedNoSpeech(current) && fs::file_size(archivePath(current,"wav")) == 46);
  assert(!fs::exists(archivePath(current,"txt")) && !fs::exists(archivePath(current,"delivery")));

  captureJob(blocked, "authorization failed");
  assert(loadJob(blocked, false) && clearRecorderProcessing(blocked));
  assert(fs::exists(workPath(blocked,".job")) && !recorderArchivedNoSpeech(blocked));
  { std::ofstream queue(workPath(blocked,".queue")); queue << "state=blocked\nerror=no speech recognized\n"; }
  { std::ofstream conflict(noSpeechPath(blocked)); conflict << "unrecognized existing log"; }
  assert(clearRecorderProcessing(blocked) && clearRecorderProcessing(blocked) && loaded);
  assert(fs::exists(workPath(blocked,".job")) && fs::exists(workPath(blocked,".queue")));
  assert(fs::file_size(archivePath(blocked, "wav")) == 46);
  assert(note_transcript::sameBytes(noSpeechPath(blocked).c_str(), "unrecognized existing log"));
  auto parked = [&](bool includeArchived) {
    bool found = false;
    assert(visitRecorderWork(false, [&](const SyncQueueEntry& row) {
      if (row.note == blocked) { found = true; assert(row.kind == SyncQueueKind::None); }
      return true;
    }, includeArchived));
    return found;
  };
  assert(!parked(false) && parked(true));
  startRecorderWork();
  assert(loadJob(blocked, true) && noteIndex.empty() && obsolete.empty());
  loaded = true;
  assert(!parked(false) && parked(true));
  assert(discardRecorderArchiveWork(blocked) && !parked(true));
  assert(!fs::exists(workPath(blocked, ".job")) && !fs::exists(workPath(blocked, ".queue")));

  // An unwritable temporary path is an I/O error. Never discard the work.
  const int failure = monthly_recordings::makeId(6,capture);
  captureJob(failure, "");
  assert(loadJob(failure, false));
  { std::ofstream queue(workPath(failure,".queue")); queue << "state=blocked\nerror=no speech recognized\n"; }
  assert(fs::create_directory(noSpeechPath(failure) + ".tmp"));
  assert(!clearRecorderProcessing(failure) && !loaded);
  assert(fs::exists(workPath(failure,".job")) && fs::exists(workPath(failure,".queue")));
}
void testInterruptedCleanupAndBootRecovery() {
  fs::create_directories(directory);
  fs::create_directories("./sdcard/notes");
  monthly_recordings::firstNewSequence = 3;
  const int delivered = monthly_recordings::makeId(109, capture);
  const int pending = monthly_recordings::makeId(110, capture);
  const int corrupt = monthly_recordings::makeId(111, capture);
  const String digest(64, 'a');
  loaded = true;
  for (int id : {delivered, pending}) {
    captureJob(id, "");
    assert(note_transcript::storeOnce(archivePath(id, "txt").c_str(), "Test transcript"));
    assert(registerRecorderWork(id));
    assert(claimRecorderDelivery(id, digest) == recorder_work::Claim::Granted);
    std::ofstream(workPath(id, ".plan")) << "V2";
  }

  // Read-only diagnosis must distinguish the active claim from an intact receipt
  // even when cleanup has already removed the job. Damaged evidence fails closed.
  assert(recorderDeliveryStatus(pending) == "STATUS PENDING " + digest);
  const String candidate(32, 'f');
  assert(recorderDeliveryStatus(pending, candidate) == "STATUS PENDING " + digest + " LEGACY");
  assert(recorderDeliveryStatus(pending, "bad") == "ERROR NOTE");
  const int probe = monthly_recordings::makeId(113, capture);
  assert(recorderDeliveryStatus(probe) == "ERROR NOTE");
  captureJob(probe, "");
  assert(recorderDeliveryStatus(probe) == "STATUS UNCLAIMED");
  assert(!fs::exists(workPath(probe, ".claim")) && !fs::exists(receiptPath(probe)));
  fs::rename(workPath(pending, ".claim"), workPath(pending, ".claim.bak"));
  assert(recorderDeliveryStatus(pending) == "STATUS PENDING " + digest);
  std::ofstream(workPath(probe, ".claim")) << digest << '.' << std::string(32, 'f');
  assert(recorderDeliveryStatus(probe) == "STATUS PENDING " + digest);
  assert(recorderDeliveryStatus(probe, candidate) == "STATUS PENDING " + digest + " LOCAL");
  assert(recorderDeliveryStatus(probe, String(32, '0')) == "STATUS PENDING " + digest + " PEER");
  std::ofstream(workPath(probe, ".claim")) << digest << ".bad";
  assert(recorderDeliveryStatus(probe) == "ERROR SAVE");
  std::ofstream(receiptPath(probe)) << "bad";
  assert(recorderDeliveryStatus(probe) == "ERROR SAVE");
  assert(fs::remove(workPath(probe, ".job")));
  assert(fs::remove(receiptPath(probe)));
  assert(recorderDeliveryStatus(probe) == "ERROR NOTE");
  std::ofstream(workPath(probe, ".job")) << "bad";
  assert(recorderDeliveryStatus(probe) == "ERROR SAVE");
  assert(fs::remove(workPath(probe, ".job")));
  assert(fs::remove(workPath(probe, ".claim")));

  // Force cleanup to fail after removing the first sidecars.
  const auto blocker = workPath(delivered, ".plan.tmp");
  fs::create_directory(blocker);
  std::ofstream(blocker + "/busy") << "busy";
  finishRecorderDelivery(delivered, digest);
  assert(note_transcript::sameBytes(receiptPath(delivered).c_str(), digest));
  assert(claimRecorderDelivery(delivered, digest) != recorder_work::Claim::Granted);
  assert(claimRecorderDelivery(delivered, String(64, 'b')) != recorder_work::Claim::Granted);

  const archive_month::Month currentMonth{202611, false};
  const archive_month::Month otherMonth{202610, false};
  const archive_month::Month legacyMonth{202611, true};
  // A receipt is terminal even if unlinking the sidecars was interrupted.
  assert(recorderAwaitingFilingCount() == 1);
  assert(recorderArchiveMonthReadable(currentMonth));
  assert(fs::remove(archivePath(pending, "wav")));
  std::ofstream(workPath(corrupt, ".job")) << "bad";
  std::ofstream(workPath(corrupt, ".claim")) << digest;
  std::ofstream(archivePath(corrupt, "txt")) << "Undelivered transcript";
  const int segmented = monthly_recordings::makeId(114, capture);
  captureJob(segmented, "");
  const auto missingWav = archivePath(segmented, "wav");
  assert(recording_parts::append(missingWav, 0, {2, 0}) && recording_parts::seal(missingWav, 1, false));
  assert(fs::remove(missingWav));
  const int initial = monthly_recordings::makeId(115, capture);
  captureJob(initial, "");
  assert(recording_parts::startJournal(archivePath(initial, "wav")));
  assert(fs::remove(archivePath(initial, "wav")));
  startRecorderWork();
  for (int n = 0; n < 40 && !loaded; ++n) scanRecorderWorkSlice();
  assert(loaded && noteIndex.size() == 1 && noteIndex.front().num == pending && noteIndex.front().hasText);
  assert(fs::exists(workPath(pending, ".plan")) && fs::exists(workPath(corrupt, ".job")));
  assert(!recorderArchiveMonthReadable(currentMonth));
  assert(recorderArchiveMonthReadable(otherMonth) && recorderArchiveMonthReadable(legacyMonth));
  assert(fs::exists(workPath(segmented, ".job")) && !fs::exists(workPath(initial, ".job")));
  assert(fs::file_size(missingWav + ".parts") == 32);
  assert(note_transcript::sameBytes(workPath(corrupt, ".claim").c_str(), digest));
  assert(claimRecorderDelivery(pending, digest) == recorder_work::Claim::Reconcile);
  const int noAudioOrText = monthly_recordings::makeId(112, capture);
  captureJob(noAudioOrText, "");
  assert(fs::remove(archivePath(noAudioOrText, "wav")));
  assert(note_transcript::storeOnce(workPath(noAudioOrText, ".claim").c_str(), digest));
  retryRetainedRecorderWork();
  assert(!loaded);
  for (int n = 0; n < 40 && !loaded; ++n) scanRecorderWorkSlice();
  assert(loaded && fs::exists(workPath(noAudioOrText, ".job")));
  assert(note_transcript::sameBytes(workPath(noAudioOrText, ".claim").c_str(), digest));
  assert(fs::remove(workPath(corrupt, ".job")));
  fs::remove(blocker + "/busy");
  fs::remove(blocker);
  assert(finishRecorderDelivery(delivered, digest));
  assert(!fs::exists(workPath(delivered, ".job")));
  fs::rename(receiptPath(delivered), receiptPath(delivered) + ".bak");
  assert(recorderDeliveryStatus(delivered) == "STATUS DELIVERED " + digest);
  assert(recorderDeliveryStatus(delivered, candidate) == "STATUS DELIVERED " + digest);
  assert(!fs::exists(receiptPath(delivered)));
}
// The native runner starts a fresh process per phase. Only this RTC record
// crosses the sleep boundary; request, redraw and display state start over.
void checkDeepSleep(std::string_view phase, std::string_view name, const fs::path& image) {
  const std::pair<HomeRefreshResult, TextId> cases[] = {
    {HomeRefreshResult::Full, TextId::HomeRefreshed},
    {HomeRefreshResult::Partial, TextId::HomeRefreshed},
    {HomeRefreshResult::Error, TextId::HomeRefreshError}
  };
  assert(name == "full" || name == "partial" || name == "error" || name == "delivered");
  const auto [result, label] = cases[name == "partial" ? 1 : name == "error" ? 2 : 0];
  static_assert(std::is_trivially_copyable_v<decltype(lastManual)>);
  if (phase == "sleep") {
    bool changed = false;
    assert(storeHomeDelivery("h2,4,0,14:31", changed));
    refreshProcessingStatus();  // A cold boot with an older saved dashboard.
    paintHomeRow();
    assert(painted.label == TextId::Delivered && painted.value == "14:31");
    localCheckTime = "2026-12-02 23:59";
    startManualHomeRefresh();
    assert(completeManualHomeRefresh(manualHomeRefreshRequest(), result));
    if (name == "delivered") manualHomeDeliveryCommitted();
    startManualHomeRefresh();  // Simulate a second request interrupted by sleep.
    assert(manualHomeRefreshRequest() == 2);
    std::ofstream output(image, std::ios::binary);
    output.write(reinterpret_cast<const char*>(&lastManual), sizeof(lastManual));
    output.close();
    assert(output);
    return;
  }
  assert(phase == "wake");
  std::ifstream input(image, std::ios::binary);
  input.read(reinterpret_cast<char*>(&lastManual), sizeof(lastManual));
  assert(input && input.peek() == std::char_traits<char>::eof());
  input.close();
  assert(!manualHomeRefreshRequest() && !completeManualHomeRefresh(2));
  localCheckTime = "2026-12-03 08:05";
  bool changed = false;
  assert(storeHomeDelivery("h2,4,0,14:31", changed));
  restoreHomeDeliveryRefresh();
  paintHomeRow();  // The catalog has not established the queue count yet.
  assert(painted.value == "-");
  refreshProcessingStatus();  // Empty, fully scanned synthetic queue.
  assert(manualHomeFeedbackNeedsRedraw());
  paintHomeRow();
  assert(painted.label == (name == "delivered" ? TextId::Delivered : label));
  assert(painted.value == (name == "delivered" ? "14:31" : "23:59"));
  startManualHomeRefresh();
  assert(manualHomeRefreshRequest() != 1 && manualHomeRefreshRequest() != 2);
  assert(!completeManualHomeRefresh(2, HomeRefreshResult::Full));
}
void testRecorderScanRecoversFromSectorReadFailure() {
  const auto original = fs::current_path();
  fs::create_directory("recorder-sector-fault");
  fs::current_path("recorder-sector-fault");
  fs::create_directory("sdcard");
  startRecorderWork();
  const auto attempts = recorderDirectoryReads;
  failRecorderDirectoryRead = true;
  assert(!scanRecorderWorkSlice());
  assert(!recorderWorkReady() && recorderWorkStorageUnavailable());
  assert(recorderDirectoryReads == attempts + 1);
  assert(!scanRecorderWorkSlice());
  assert(recorderDirectoryReads == attempts + 1);
  homeNow += recorderScanRetryMs;
  failRecorderDirectoryRead = false;
  assert(scanRecorderWorkSlice());
  assert(recorderWorkReady() && !recorderWorkStorageUnavailable());
  assert(recorderDirectoryReads == attempts + 2);
  fs::current_path(original);
}

int main(int argc, char** argv) {
  if (argc == 4) {
    checkDeepSleep(argv[1], argv[2], argv[3]);
    return 0;
  }
  assert(argc == 1);
  const auto original = fs::current_path();
  const auto root = original / ("silent-work-" + std::to_string(
      std::chrono::steady_clock::now().time_since_epoch().count()));
  assert(fs::create_directory(root));
  fs::current_path(root);
  run();
  fs::create_directory("interrupted");
  fs::current_path("interrupted");
  startRecorderWork();
  testInterruptedCleanupAndBootRecovery();
  testRecorderScanRecoversFromSectorReadFailure();
  fs::current_path(original);
  fs::remove_all(root);
  std::cout << "Stage 3 silence archive, capacity and restart cases passed.\n";
}
