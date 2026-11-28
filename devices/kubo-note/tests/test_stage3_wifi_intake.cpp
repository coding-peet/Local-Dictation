#define PALA_STAGE3 1
#define PALA_BRIDGE_DISCOVERY 1

#include <ArduinoJson.h>
#include "recording_parts.h"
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

enum class Reply { Ready, Pending, Silent, InvalidCrc, Incomplete };
std::vector<Reply> replies;
std::vector<unsigned> requested;
JsonDocument simulatedReply(unsigned part, unsigned count, uint32_t crc) {
  requested.push_back(part);
  assert(crc == 100 + part);
  JsonDocument doc;
  const Reply reply = replies.at(part);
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

enum class SyncQueueKind { Audio, Organization, Embedding };
struct SyncQueueEntry { int note; SyncQueueKind kind; };
struct { bool running = true; void finish() { running = false; } } recordingSync;
constexpr int kWifiProcessingHandoff = -1;
std::vector<SyncQueueEntry> queue;
int blocked, interruptedSync, nextBackgroundAttemptAt, backlogSyncTotal;
bool home, backlogRequested, backlogSyncActive;
void stopWifi() {}
void returnFromBackgroundSync() { home = true; }
bool noteQueueRetryDue(int note) { return note != blocked; }
template<class Visit> void visitSyncQueue(bool, Visit visit) {
  for (const auto& entry : queue) if (!visit(entry)) break;
}

#include "stage3_wifi_intake.inc"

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
  recordingSync.running = backlogSyncActive = true;
  blocked = 0;
}

void queues() {
  using K = SyncQueueKind;
  resetQueue({{42,K::Audio}, {47,K::Audio}, {53,K::Audio}});
  for (int note : {47, 53}) {
    advanceQueue(note, kWifiProcessingHandoff, false);
    assert(recordingSync.running && !home && backlogRequested && nextBackgroundAttemptAt == 0);
  }
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(!recordingSync.running && home && !backlogRequested && !backlogSyncActive);
  assert(awaitingNextWifiSync(42) && awaitingNextWifiSync(47) && awaitingNextWifiSync(53));
  resetQueue({{42,K::Audio}, {47,K::Organization}});
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(recordingSync.running && !home);
  queue.pop_back();
  advanceQueue(47, 1, false);
  assert(!recordingSync.running && home);
  resetQueue({{42,K::Audio}, {47,K::Organization}});
  advanceQueue(42, kWifiProcessingHandoff, true);
  assert(!recordingSync.running && home);
  resetQueue({{42,K::Audio}, {48,K::Audio}});
  blocked = 48;
  advanceQueue(42, kWifiProcessingHandoff, false);
  assert(home);
}

int main() {
  fixtureMount = "wifi-intake-" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
  assert(std::filesystem::create_directory(fixtureMount));
  receipts();
  queues();
  std::filesystem::remove_all(fixtureMount);
  std::cout << "Stage 3 Wi-Fi receipt and queue cases passed.\n";
}
