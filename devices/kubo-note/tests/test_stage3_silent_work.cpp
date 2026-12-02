#define PALA_STAGE3 1
#define NOTES_DIR "/notes"

#include "archive_month_job.h"
#include "catalog_storage.h"
#include "monthly_recordings.h"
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

namespace fs = std::filesystem;
using String = std::string;
constexpr char directory[] = "./sdcard/.pala-work";
constexpr size_t maxActive = 4096;
bool loaded = true;
std::vector<NoteEntry> noteIndex;
std::vector<int> obsolete;
std::vector<int> retainedJobs;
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
int main() {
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
  fs::current_path(original);
  fs::remove_all(root);
  std::cout << "Stage 3 silence archive, capacity and restart cases passed.\n";
}
