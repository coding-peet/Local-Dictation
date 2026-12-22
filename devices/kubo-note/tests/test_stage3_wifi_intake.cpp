#define PALA_STAGE3 1
#define PALA_BRIDGE_DISCOVERY 1
#define PALA_WORKSPACE_CALENDAR 1

#include <ArduinoJson.h>
#include "recording_parts.h"
#include "wifi_result_poll.h"
#include "sleep_policy.h"
#include "backlog_transport.h"
#include "transcript_response.h"
#include <cassert>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>

struct String : std::string {
  using std::string::string;
  using std::string::operator=;
  void trim() {}
  bool isEmpty() const { return empty(); }
};

struct { void println(const char*) {} } Serial;
struct Peer { String id; };
Peer selectedWifiBridge() { return {"paired-bridge"}; }
bool permanentCloudFailure, transcriptionHadNoSpeech;

std::string fixtureMount;
String preview;
bool processing;
note_transcript::Stored storedNoteTranscript(int) {
  return preview.empty() ? note_transcript::Stored::Missing : note_transcript::Stored::Primary;
}
bool reconcileNoteTranscript(int) { return !preview.empty(); }
bool markRecorderProcessing(int) { return processing = true; }
bool saveNoteTranscript(int, const String& text) { preview = text; return !preview.empty(); }

enum class Reply { Ready, Pending, Silent, InvalidCrc, Incomplete, Missing };
int uploads;
std::vector<Reply> replies;
std::vector<unsigned> requested;
JsonDocument simulatedReply(unsigned part, unsigned count, uint32_t crc) {
  requested.push_back(part);
  assert(crc == 100 + part);
  JsonDocument doc;
  const Reply reply = replies.at(part);
  if (reply == Reply::Missing) { doc["missing"] = true; return doc; }
  if (reply == Reply::Incomplete) return doc;
  doc["part"] = part;
  doc["count"] = count;
  doc["crc"] = reply == Reply::InvalidCrc ? 0 : crc;
  if (reply == Reply::Pending || reply == Reply::InvalidCrc) doc["pending"] = true;
  else {
    static const char* words[] = {"one", "two", "three"};
    doc["piece"] = reply == Reply::Silent ? "" : words[part];
    if (part + 1 == count) doc["text"] = reply == Reply::Silent ? "" : "delivery preview";
  }
  return doc;
}

enum class SyncQueueKind { None, Audio, Organization, Embedding };
struct SyncQueueEntry { int note; SyncQueueKind kind; };
struct {
  bool active = true;
  bool running() const { return active; }
  void finish() { active = false; }
} recordingSync;
constexpr int kWifiProcessingHandoff = -1;
constexpr uint32_t BACKGROUND_IDLE_MS = 8000;
std::vector<SyncQueueEntry> queue;
int blocked, interruptedSync, nextBackgroundAttemptAt, backlogSyncTotal, activeSyncNote;
struct QueueCounts { int audio = 0, organization = 0; };
QueueCounts syncQueueCounts() {
  QueueCounts counts;
  for (const auto& entry : queue) {
    if (entry.kind == SyncQueueKind::Audio) ++counts.audio;
    if (entry.kind == SyncQueueKind::Organization) ++counts.organization;
  }
  return counts;
}
bool home, backlogRequested, backlogSyncActive;
int stoppedWifi = 0;
void stopWifi() { ++stoppedWifi; }
void returnFromBackgroundSync() { home = true; }
int retrying = 0;
bool noteQueueRetryDue(int note) { return note != blocked && note != retrying; }
std::string noteQueueState(int note) { return note == retrying ? "retry" : "blocked"; }

struct Row { int num; bool processing; bool hasText; };
std::vector<Row> noteIndex;
std::vector<int> processedNotes, readinessNotes;
int nextResult = 0, now = 0;
uint32_t lastActivityMs = 0;
bool inputPending = false, bluetoothPreferred = false, localOnly = false;
uint32_t followupBudget;
uint32_t millis() { return now; }
bool noteCatalogReady() { return true; }
bool syncQueueReady() { return true; }
bool palaWifiEnabled() { return true; }
bool palaHasWifi() { return true; }
bool palaPreferBluetooth() { return bluetoothPreferred; }
bool wifiBridgeTranscriptionOnly() { return localOnly; }
void setWifiFollowupDeadline(uint32_t, uint32_t budget) { followupBudget = budget; }
bool usbSyncActive() { return false; }
bool bluetoothSyncActive() { return false; }
bool bluetoothEnrollmentOpen() { return false; }
struct RecordingWindow {};
WifiBacklog probeStatus = WifiBacklog::Ready;
bool recDuringProbe = false, recRequested = false, workspacePending = false;
int workspaceQueries = 0;
bool workspaceCalendarRefreshPending() { return workspacePending; }
void refreshWorkspaceCalendar() { ++workspaceQueries; workspacePending = false; }
bool recordingRequestedDuringSync() { return inputPending || recRequested; }
bool sleepInputPending() { return inputPending; }
bool associated = true;
int remainingAfterConnect = -1;
bool connectConfiguredWifi(int, uint32_t) {
  if (remainingAfterConnect >= 0) now = lastActivityMs + idleSleepPolicy(0).homeMs - remainingAfterConnect;
  return associated;
}
int notePeerCount() { return 1; }
namespace delivery_journal {
std::vector<int> unavailable;
void record(int note, std::string_view transport, std::string_view stage, std::string_view reason) {
  assert(transport == "wifi" && stage == "sync" && reason == "bridge_unavailable");
  unavailable.push_back(note);
}
}
WifiBacklog pairedWifiBacklog(bool homeOnly, bool intake, int delivery, int pendingNote) {
  assert(pendingNote == (delivery ? delivery : 42) && followupBudget > 0);
  assert(!homeOnly && (intake != (delivery > 0)));
  readinessNotes.push_back(delivery);
  recRequested = recDuringProbe;
  return probeStatus;
}
void palaSetBackgroundNetworkMode(bool) {}
void renderReadyHome() { home = true; }
SyncQueueKind syncQueueKindFor(int note) {
  for (const auto& entry : queue) if (entry.note == note) return entry.kind;
  return SyncQueueKind::None;
}
int processPendingNotes(int note, int count, bool exact) {
  assert(count == 1 && exact);
  processedNotes.push_back(note);
  if (nextResult > 0) {
    for (auto& entry : queue) if (entry.note == note) {
      entry.kind = entry.kind == SyncQueueKind::Audio ? SyncQueueKind::Organization : SyncQueueKind::None;
      for (auto& row : noteIndex) if (row.num == note) {
        row.processing = false;
        row.hasText = entry.kind == SyncQueueKind::Organization;
      }
    }
  }
  return nextResult;
}
template<class Visit> void visitSyncQueue(bool, Visit visit) {
  for (const auto& entry : queue) if (!visit(entry)) break;
}

#include "stage3_wifi_intake.inc"

#include "home_refresh_result.h"

namespace home_wifi_test {
struct ProviderClient { void setHandshakeTimeout(int) {} };
struct BridgeGetHeader { const char* name; String value; };
enum class HomeBridgeLink { Wifi };
struct { void verified(HomeBridgeLink) {} } homeBridgeStatus;
int httpStatus = 200;
bool storageOk = true;
bool changed = false;
String body;
bool manualHeaders = false;
bool supersedeRequest = false;
uint32_t request = 17;
uint32_t manualHomeRefreshRequest() { return request; }
int pairedBridgeGet(ProviderClient&, const char*, std::initializer_list<BridgeGetHeader> headers,
                    std::initializer_list<int>, uint16_t, size_t limit, String& payload) {
  bool home = false, result = false;
  for (const auto& header : headers) {
    if (std::string_view(header.name) == "X-Pala-Home") home = header.value == "1";
    if (std::string_view(header.name) == "X-Pala-Refresh") result = header.value == "2";
  }
  assert(home == manualHeaders && result == manualHeaders);
  assert(limit >= body.size());
  payload = body;
  if (supersedeRequest) ++request;
  return httpStatus;
}
bool storeHomeDelivery(const String& counts, bool& redraw) {
  redraw = changed;
  return storageOk && counts == "h2,3,0,09:15";
}

bool storeManualHomeDelivery(const String& counts, bool& redraw) {
  return storeHomeDelivery(counts, redraw);
}

#include "stage3_home_wifi.inc"

void checkResults() {
  manualHeaders = true;
  for (const auto [value, expected] : {
      std::pair{"full", HomeRefreshResult::Full}, {"partial", HomeRefreshResult::Full},
      {"error", HomeRefreshResult::Full}, {"unknown", HomeRefreshResult::Full}}) {
    body = (std::string("{\"counts\":\"h2,3,0,09:15\",\"refresh\":\"") + value + "\"}").c_str();
    HomeRefreshResult outcome = HomeRefreshResult::Full;
    assert(!refreshHomeDelivery(true, &outcome) && outcome == expected);  // same values
  }
  body = "{\"counts\":\"h2,3,0,09:15\"}";
  HomeRefreshResult plainReply = HomeRefreshResult::Error;
  assert(!refreshHomeDelivery(true, &plainReply) && plainReply == HomeRefreshResult::Full);
  for (const auto* response : {"{", "{\"refresh\":\"full\"}",
                               "{\"counts\":\"bad\",\"refresh\":\"full\"}"}) {
    body = response;
    HomeRefreshResult outcome = HomeRefreshResult::Full;
    refreshHomeDelivery(true, &outcome);
    assert(outcome == HomeRefreshResult::Error);
  }
  body = "{\"counts\":\"h2,3,0,09:15\",\"refresh\":\"full\"}";
  HomeRefreshResult outcome = HomeRefreshResult::Full;
  storageOk = false;
  assert(!refreshHomeDelivery(true, &outcome) && outcome == HomeRefreshResult::Error);
  storageOk = true;
  httpStatus = 503;
  outcome = HomeRefreshResult::Full;
  assert(!refreshHomeDelivery(true, &outcome) && outcome == HomeRefreshResult::Error);
  httpStatus = 200;
  supersedeRequest = true;
  changed = true;
  assert(!refreshHomeDelivery(true, &outcome) && outcome == HomeRefreshResult::Error);
  supersedeRequest = false;
  manualHeaders = false;
  assert(refreshHomeDelivery(false, &outcome) && outcome == HomeRefreshResult::Error);
}
}  // namespace home_wifi_test


String makeTake(unsigned count) {
  static unsigned sequence = 0;
  const String wav(("/note" + std::to_string(++sequence) + ".wav").c_str());
  for (unsigned i = 0; i < count; ++i)
    assert(recording_parts::append(fixtureMount + wav.c_str(), i,
        {i + 1 == count ? 2U : recording_parts::partBytes, 100 + i}));
  assert(recording_parts::seal(fixtureMount + wav.c_str(), count, false));
  processing = false;
  preview.clear();
  return wav;
}

void check(const String& wav, WifiTranscription expected, std::vector<unsigned> queries) {
  requested.clear();
  assert(transcribeRecording(wav, 42, processing) == expected);
  assert(requested == queries);
}

void receipts() {
  using R = Reply;
  using T = WifiTranscription;
  for (const auto& mixed : std::vector<std::vector<R>>{
           {R::Pending, R::Pending, R::Pending}, {R::Pending, R::Ready, R::Ready},
           {R::Ready, R::Pending, R::Ready}, {R::Ready, R::Ready, R::Pending}}) {
    const auto wav = makeTake(3);
    const auto archive = fixtureMount + wav.c_str() + ".transcript";
    replies = mixed;
    check(wav, T::Pending, {0, 1, 2});
    assert(processing && preview.empty() && !std::filesystem::exists(archive));
    replies = {R::Ready, R::Ready, R::Pending};
    check(wav, T::Pending, {2});
    replies = {R::Ready, R::Ready, R::Ready};
    check(wav, T::Ready, {2, 0, 1, 2});
    assert(preview == "delivery preview");
    std::ifstream file(archive);
    std::string text;
    std::getline(file, text);
    assert(text == "one two three" && file.peek() == EOF);
    check(wav, T::Ready, {});
  }
  const auto broken = makeTake(3);
  replies = {R::Pending, R::InvalidCrc, R::Ready};
  check(broken, T::Failed, {0, 1});
  assert(!processing);
  replies = {R::Ready, R::Pending, R::Incomplete};
  check(broken, T::Failed, {0, 1, 2});
  assert(!processing && preview.empty());

  const auto single = makeTake(1);
  replies = {R::Pending};
  check(single, T::Pending, {0});
  replies = {R::Missing};
  check(single, T::Failed, {0});
  assert(processing && uploads == 0);
  replies = {R::Ready};
  check(single, T::Ready, {0});
  const auto silence = makeTake(1);
  replies = {R::Pending};
  check(silence, T::Pending, {0});
  replies = {R::Silent};
  check(silence, T::Failed, {0});
  assert(transcriptionHadNoSpeech && preview.empty());
}

void resetQueue(std::initializer_list<SyncQueueEntry> entries) {
  wifiHandoffs.clear();
  queue = entries;
  home = backlogRequested = false;
  recordingSync.active = backlogSyncActive = true;
  blocked = 0;
}

void queues() {
  using K = SyncQueueKind;
  resetQueue({{42,K::Audio}, {47,K::Audio}, {53,K::Audio}});
  for (int note : {47, 53}) {
    advanceQueue(note, kWifiProcessingHandoff, false);
    assert(recordingSync.active && !home && backlogRequested && nextBackgroundAttemptAt == 0);
  }
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(recordingSync.active && home && !backlogRequested && !backlogSyncActive);
  assert(nextBackgroundAttemptAt == now + BACKGROUND_IDLE_MS);
  assert(wifiHandoffs.empty());  // The next pass may collect each receipt.
  resetQueue({{42,K::Audio}, {47,K::Organization}});
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(recordingSync.active && !home);
  queue.pop_back();
  advanceQueue(47, 1, false);
  assert(recordingSync.active && home && wifiHandoffs.empty());
  resetQueue({{42,K::Audio}, {47,K::Organization}});
  advanceQueue(42, kWifiProcessingHandoff, true);
  assert(recordingSync.active && !home);  // Another note is ready for a delivery-capable peer.
  // Receipt collection changed this exact recording into a delivery job.
  // The intake peer's transcription-only setting must not drop the new stage.
  resetQueue({{42,K::Organization}, {51,K::Audio}});
  nextBackgroundAttemptAt = 60000;
  advanceQueue(42, 1, true);
  assert(recordingSync.active && backlogRequested && nextBackgroundAttemptAt == 0);
  resetQueue({{42,K::Audio}, {48,K::Audio}});
  blocked = 48;
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(home);
}

void drainedSyncWaitsForDelivery() {
  using K = SyncQueueKind;
  resetQueue({{42,K::Audio}});
  finishDrainedRecordingSync();
  assert(recordingSync.active);  // Accepted audio still awaits its transcript.
  queue[0].kind = K::Organization;
  finishDrainedRecordingSync();
  assert(recordingSync.active);  // Saved transcript still awaits delivery.
  queue.clear();
  finishDrainedRecordingSync();
  assert(!recordingSync.active);
}

void awakeFollowup() {
  using K = SyncQueueKind;
  const auto sleep = idleSleepPolicy(0);
  resetQueue({{40,K::Audio},{42,K::Audio},{53,K::Audio}});
  // Rebuild from the durable marker after a deep sleep under manual-only timing.
  noteIndex = {{40,false,false},{42,true,false},{53,false,false}};
  recordingSync.active = backlogSyncActive = false;
  wifiResultPoll = {};
  nextResult = kWifiProcessingHandoff;
  now = 7999;
  assert(!pollAcceptedWifiWork(sleep));
  now = 8000;
  assert(pollAcceptedWifiWork(sleep));
  assert((processedNotes == std::vector<int>{42}));
  now = 23999;
  assert(!pollAcceptedWifiWork(sleep));
  now = 24000;
  nextResult = 1;
  assert(pollAcceptedWifiWork(sleep));
  assert((processedNotes == std::vector<int>{42,42}));
  const int stopped = stoppedWifi;
  assert(pollAcceptedWifiWork(sleep));
  assert(home && stoppedWifi == stopped+1 && followupBudget == 0);
  assert((processedNotes == std::vector<int>{42,42,42}));
  assert((readinessNotes == std::vector<int>{0,0,42}));
  now = 60000;
  noteIndex[0].processing = true;
  assert(!pollAcceptedWifiWork(sleep));  // Sleep wins over another ready item.
  lastActivityMs = now;
  inputPending = true;
  assert(!pollAcceptedWifiWork(sleep));
  assert(processedNotes.size() == 3);
  inputPending = false;
  // An old archived or locally supplied transcript alone cannot authorize filing.
  noteIndex = {{40,false,false},{42,false,true},{53,false,false}};
  lastActivityMs = now = 120000;
  assert(!pollAcceptedWifiWork(sleep));
  assert(processedNotes.size() == 3);
  noteIndex = {{40,false,false},{42,true,false},{53,false,false}};
  queue = {{40,K::Audio},{42,K::Audio},{53,K::Audio}};
  lastActivityMs = now = 240000;
  bluetoothPreferred = true;
  assert(!pollAcceptedWifiWork(sleep));
  bluetoothPreferred = false;
  localOnly = true;
  assert(pollAcceptedWifiWork(sleep));
  assert(!pollAcceptedWifiWork(sleep));
  assert((processedNotes == std::vector<int>{42,42,42,42}));
  assert(readinessNotes.back() == 0 && followupBudget == 0);
  localOnly = false;
  noteIndex = {{42,true,false}};
  queue = {{42,K::Audio}};
  associated = false;
  workspacePending = true;
  lastActivityMs = now = 360000;
  assert(pollAcceptedWifiWork(sleep));
  assert((delivery_journal::unavailable == std::vector<int>{42}));
  assert(workspacePending && workspaceQueries == 0);
  remainingAfterConnect = 0;
  lastActivityMs = now = 480000;
  assert(pollAcceptedWifiWork(sleep));
  assert(delivery_journal::unavailable.size() == 1 && followupBudget == 0);
  assert(processedNotes.size() == 4);
  // Neither AP association alone nor a cancelled probe consumes Workspace.
  remainingAfterConnect = -1;
  associated = true;
  probeStatus = WifiBacklog::Unavailable;
  lastActivityMs = now = 600000;
  assert(pollAcceptedWifiWork(sleep));
  assert(workspacePending && !workspaceQueries && processedNotes.size() == 4);
  probeStatus = WifiBacklog::Ready;
  recDuringProbe = true;
  lastActivityMs = now = 720000;
  assert(pollAcceptedWifiWork(sleep));
  assert(workspacePending && !workspaceQueries && processedNotes.size() == 4);
  // A verified, ASR-busy peer may still serve the calendar while audio waits.
  recDuringProbe = recRequested = false;
  probeStatus = WifiBacklog::Busy;
  lastActivityMs = now = 840000;
  assert(pollAcceptedWifiWork(sleep));
  assert(!workspacePending && workspaceQueries == 1 && processedNotes.size() == 4 && !followupBudget);
  manualRecordingRetries = {40,42};
  retrying = 42;
  blocked = 40;
  assert(recordingWorkDue(42) && !recordingWorkDue(40));
  assert(takeManualRecordingRetry(42) && !takeManualRecordingRetry(42));
  assert(!recordingWorkDue(42) && !takeManualRecordingRetry(40));
  retrying = 53;
  assert(!recordingWorkDue(53));
}

int main() {
  home_wifi_test::checkResults();
  fixtureMount = "wifi-intake-" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
  assert(std::filesystem::create_directory(fixtureMount));
  receipts();
  queues();
  drainedSyncWaitsForDelivery();
  awakeFollowup();
  std::filesystem::remove_all(fixtureMount);
  std::cout << "Stage 3 Wi-Fi receipt and queue cases passed.\n";
}
