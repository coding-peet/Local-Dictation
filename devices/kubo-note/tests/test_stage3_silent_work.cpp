#define PALA_STAGE3 1
#define NOTES_DIR "/notes"

#include "catalog_storage.h"
#include "monthly_recordings.h"
#include "recorder_work.h"
#include "recording_parts.h"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>

namespace fs = std::filesystem;
using String = std::string;
constexpr char directory[] = "./sdcard/.pala-work";
constexpr size_t maxActive = 4096;
bool loaded = true;
std::vector<NoteEntry> noteIndex;
std::vector<int> obsolete;
enum class SyncQueueKind { None, Audio, Organization };
struct SyncQueueEntry { int note; SyncQueueKind kind; };
void refreshProcessingStatus();
extern std::vector<int> conflictingSilenceLogs;
void startRecorderWork() { loaded = false; noteIndex.clear(); obsolete.clear(); conflictingSilenceLogs.clear(); refreshProcessingStatus(); }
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

#include "stage3_silent_work.inc"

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
void checkHomeFilingCount() {
  const int first = monthly_recordings::makeId(7, capture);
  const int second = monthly_recordings::makeId(8, capture);
  captureJob(first, "");
  captureJob(second, "");
  assert(registerRecorderWork(first) && registerRecorderWork(second));
  // An audio job with no final acceptance marker may have sent only some parts.
  assert(recorderAwaitingFilingCount() == 0);
  assert(markRecorderProcessing(first) && markRecorderProcessing(first));
  assert(recorderAwaitingFilingCount() == 1);
  assert(markRecorderProcessing(second) && recorderAwaitingFilingCount() == 2);

  startRecorderWork();
  assert(loadJob(first, true) && loadJob(second, true));
  loaded = true;
  refreshProcessingStatus();
  assert(recorderAwaitingFilingCount() == 2);

  assert(note_transcript::storeOnce(archivePath(first, "txt").c_str(), "Complete transcript."));
  assert(registerRecorderWork(first) && recorderAwaitingFilingCount() == 2);
  const String digest(64, 'a');
  assert(claimRecorderDelivery(first, digest) == recorder_work::Claim::Granted);
  assert(finishRecorderDelivery(first, digest) && recorderAwaitingFilingCount() == 1);

  { std::ofstream queue(workPath(second, ".queue")); queue << "state=blocked\nerror=no speech recognized\n"; }
  assert(clearRecorderProcessing(second) && recorderAwaitingFilingCount() == 0);
  assert(recorderArchivedNoSpeech(second) && fs::exists(receiptPath(first)));
}

void run() {
  fs::create_directories(directory);
  fs::create_directories("./sdcard/notes");
  monthly_recordings::firstNewSequence = 3;
  checkHomeFilingCount();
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
int main() {
  const auto original = fs::current_path();
  const auto root = original / ("silent-work-" + std::to_string(
      std::chrono::steady_clock::now().time_since_epoch().count()));
  assert(fs::create_directory(root));
  fs::current_path(root);
  run();
  fs::current_path(original);
  fs::remove_all(root);
  std::cout << "Stage 3 silence archive, capacity and restart cases passed.\n";
}
