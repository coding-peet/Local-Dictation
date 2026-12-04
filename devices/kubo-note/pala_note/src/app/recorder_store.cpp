#include "../../config.h"
#if PALA_RECORDER_FIRST
#include "recorder_store.h"
#if PALA_STAGE3
#include "archive_month_job.h"
#include "home_delivery.h"
#include "workspace_calendar.h"
#endif
#include "stage2_bench.h"
#include "../../globals.h"
#include "../../types.h"
#include "capture_wav_recovery.h"
#include "recording_parts.h"
#include "esp_rom_crc.h"
#include "catalog_storage.h"
#include "monthly_recordings.h"
#include "notes.h"
#include "record.h"
#include <algorithm>
#include <atomic>
#include <charconv>
#include <dirent.h>

namespace {
constexpr char directory[] = "/sdcard/.pala-work";
constexpr size_t maxActive = 4096;
DIR* cursor = nullptr;
bool loaded = false;
std::vector<int> obsolete;
constexpr uint32_t recorderScanRetryMs = 1000;
bool recorderScanIoFailed = false;
uint32_t recorderScanFailedAt = 0;
// Unreadable jobs stay on the card. They can be retried on a later scan and
// must remain part of an explicitly confirmed archive-month deletion.
std::vector<recorder_work::RetainedJob> retainedJobs;
#if PALA_STAGE3
std::atomic<bool> processingActive{false};
std::atomic<int> unsubmittedAudio{-1};
std::atomic<int> awaitingFiling{-1};
bool unrecognizedJob = false;
// A readable user-modified status log and its original queue evidence both
// survive until deletion of the archive month. These IDs consume no job slot.
std::vector<int> conflictingSilenceLogs;

void refreshProcessingStatus() {
  if (!loaded) {
    unsubmittedAudio.store(-1, std::memory_order_relaxed);
    processingActive.store(false, std::memory_order_relaxed);
    awaitingFiling.store(-1, std::memory_order_relaxed);
    return;
  }
  bool processing = false;
  int waiting = 0;
  int uploads = 0;
  for (const auto& note : noteIndex) {
    processing |= note.processing;
    // An active transcript still needs organization, even after audio processing ends.
    if (note.processing || note.hasText) ++waiting;
    else ++uploads;
  }
  bool exact = !unrecognizedJob;
  for (const auto& held : retainedJobs) {
    if (held.awaiting < 0) exact = false;
    else waiting += held.awaiting;
  }
  unsubmittedAudio.store(uploads, std::memory_order_relaxed);
  processingActive.store(processing, std::memory_order_relaxed);
  awaitingFiling.store(exact ? waiting : -1, std::memory_order_relaxed);
}
#endif

std::string workPath(int note, const char* suffix) {
  return std::string(directory) + "/" + std::to_string(note) + suffix;
}

std::string archivePath(int note, const char* ext) {
  char base[80];
  monthly_recordings::path(base, sizeof(base), "/sdcard" NOTES_DIR, note, ext);
  return base;
}

std::string receiptPath(int note) { return archivePath(note, "delivery"); }

auto findWork(int note) {
  return std::lower_bound(noteIndex.begin(), noteIndex.end(), note,
      [](const NoteEntry& entry, int id) { return entry.num < id; });
}

void forgetRetainedJob(int note) {
  retainedJobs.erase(std::remove_if(retainedJobs.begin(), retainedJobs.end(),
      [note](const recorder_work::RetainedJob& held) { return held.note == note; }), retainedJobs.end());
}

bool cleanup(int note) {
  for (const char* suffix : {".claim", ".claim.bak", ".plan", ".plan.bak", ".plan.tmp", ".queue", ".queue.tmp", ".queue.bak", ".processing", ".processing.bak", ".processing.tmp", ".job"})
    if (!note_catalog::removeIfPresent(workPath(note, suffix).c_str())) return false;
  return true;
}

#if PALA_STAGE3
std::string noSpeechPath(int note) { return archivePath(note, "wav.no-speech.log"); }

bool retireNoSpeech(int note, bool boot) {
  const auto path = noSpeechPath(note);
  const auto status = recorder_work::readNoSpeechLog(path);
  if (status == recorder_work::SilenceLog::Error) return false;
  if (status == recorder_work::SilenceLog::Conflict) {
    if (std::find(conflictingSilenceLogs.begin(), conflictingSilenceLogs.end(), note) == conflictingSilenceLogs.end())
      conflictingSilenceLogs.push_back(note);
    const auto at = findWork(note);
    if (at != noteIndex.end() && at->num == note) noteIndex.erase(at);
    refreshProcessingStatus();
    return true;
  }
  return recorder_work::finishNoSpeech(path, [&] {
    // FAT directory entries must stay stable while the boot cursor is open.
    if (boot) {
      obsolete.push_back(note);
      return true;
    }
    if (!cleanup(note)) return false;
    const auto at = findWork(note);
    if (at != noteIndex.end() && at->num == note) noteIndex.erase(at);
    refreshProcessingStatus();
    return true;
  });
}
#endif

bool reservationMatches(int note, const note_catalog::Reservation& intent) {
  return intent.id == note &&
         monthly_recordings::makeId(monthly_recordings::sequence(note), intent.utc) == note;
}

bool readReceipt(const std::string& path, note_transcript::Stored state, std::string& digest) {
  auto* file = std::fopen(recorder_work::storedPath(path, state).c_str(), "rb");
  if (!file) return false;
  char bytes[65];
  const size_t count = std::fread(bytes, 1, sizeof(bytes), file);
  const bool valid = std::feof(file) && !std::ferror(file) && recorder_work::validDigest({bytes, count});
  if (std::fclose(file) != 0 || !valid) return false;
  digest.assign(bytes, count);
  return true;
}

#if PALA_STAGE3
int acceptanceMarker(int note) {
  const auto path = workPath(note, ".processing");
  const auto state = note_transcript::inspect(path.c_str());
  if (state == note_transcript::Stored::Missing) return 0;
  return note_transcript::committed(state) &&
         note_transcript::sameBytes(recorder_work::storedPath(path, state).c_str(), "accepted\n") ? 1 : -1;
}

int retainedFilingState(int note) {
  const auto path = receiptPath(note);
  const auto receipt = note_transcript::inspect(path.c_str());
  std::string digest;
  if (receipt != note_transcript::Stored::Missing)
    return note_transcript::committed(receipt) && readReceipt(path, receipt, digest) ? 0 : -1;
  if (recorderArchivedNoSpeech(note)) return 0;
  const auto claim = workPath(note, ".claim");
  if (noteHasCommittedTranscript(note) || acceptanceMarker(note) == 1 || recorder_work::readClaim(claim, digest))
    return 1;
  const auto plan = workPath(note, ".plan");
  std::string selected;
  return note_transcript::committed(note_transcript::inspect(plan.c_str())) &&
         recorder_work::plan(plan, claim, {}, selected) ? 1 : -1;
}
#endif

bool loadJob(int note, bool boot) {
  note_catalog::Reservation intent;
  const auto source = note_catalog::readReservation(workPath(note, ".job").c_str(), intent);
  if (source != note_catalog::ReservationState::Valid || !reservationMatches(note, intent)) return false;
  const auto receipt = note_transcript::inspect(receiptPath(note).c_str());
  if (receipt == note_transcript::Stored::Error) return false;
  if (note_transcript::committed(receipt)) {
    std::string digest;
    if (!readReceipt(receiptPath(note), receipt, digest)) return false;
    if (boot) obsolete.push_back(note);
    return true;
  }
  const auto wav = archivePath(note, "wav");
  if (!recording_parts::recoverTranscript(wav, archivePath(note, "txt"))) return false;
  const auto transcript = storedNoteTranscript(note);
  if (transcript == note_transcript::Stored::Error) return false;
  const bool hasText = note_transcript::committed(transcript);
  const auto audio = capture_wav::recover(wav);
  if (audio == capture_wav::State::Ready) {
    if (!recording_parts::recover(wav, esp_rom_crc32_le) && !hasText) return false;
  } else if (!hasText) {
    if (audio != capture_wav::State::Missing && audio != capture_wav::State::Empty) return false;
    // A bare reservation may predate the first PCM sample. A plan, claim
    // or transcript artifact belongs to a later stage and must survive.
    for (const char* suffix : {".plan", ".claim", ".processing", ".queue"})
      if (note_transcript::inspect(workPath(note, suffix).c_str()) != note_transcript::Stored::Missing) return false;
    struct stat journal{};
    if (::stat((wav + ".parts").c_str(), &journal) == 0) {
      // Only an empty regular journal can predate the first PCM sample.
      if ((journal.st_mode & S_IFMT) != S_IFREG || journal.st_size != 0) return false;
    } else if (errno != ENOENT) return false;
    if (recording_parts::exists(recording_parts::path(wav, 1)) != 0 ||
        recording_parts::exists(wav + ".transcript") != 0 ||
        recording_parts::exists(wav + ".transcript.pending") != 0) return false;
    if (boot) obsolete.push_back(note);
    return boot;
  }
  const String meta = String("/sdcard") + noteMetaPath(note);
  if (!capture_wav::restoreTimestamp(meta.c_str(), intent.utc,
      [&](const char* utc) { return writeNoteMeta(note, "Inbox", utc); })) return false;

  const auto at = findWork(note);
#if PALA_STAGE3
  const bool blocked = !hasText && noteQueueState(note) == "blocked";
  if (!hasText && (recorder_work::archivedNoSpeech(noSpeechPath(note)) ||
      (blocked && noteQueueError(note) == "no speech recognized"))) return retireNoSpeech(note, boot);
  // These artifacts can only follow transcription. If its TXT is missing,
  // keep the job for reconciliation rather than submitting the audio again.
  if (!hasText && (note_transcript::inspect(workPath(note, ".claim").c_str()) != note_transcript::Stored::Missing ||
                   note_transcript::inspect(workPath(note, ".plan").c_str()) != note_transcript::Stored::Missing))
    return false;
  const int accepted = hasText ? 0 : acceptanceMarker(note);
  if (accepted < 0) return false;
  const bool processing = accepted == 1;
#endif
  if (at != noteIndex.end() && at->num == note) {
    at->hasText = hasText;
#if PALA_STAGE3
    at->processing = processing;
#endif
    return true;
  }
  if (noteIndex.size() >= maxActive) return false;
  NoteEntry row{};
  row.num = note;
  strcpy(row.tag, "Inbox");
  row.hasText = hasText;
#if PALA_STAGE3
  row.processing = processing;
#endif
  noteIndex.insert(at, row);
  return true;
}

int jobNumber(std::string_view name) {
  if (name.size() < 5 || name.substr(name.size() - 4) != ".job") return 0;
  int note = 0;
  const auto* end = name.data() + name.size() - 4;
  const auto parsed = std::from_chars(name.data(), end, note);
  return parsed.ec == std::errc{} && parsed.ptr == end && monthly_recordings::sequence(note) ? note : -1;
}
}

void startRecorderWork() {
  if (cursor) { closedir(cursor); cursor = nullptr; }
  loaded = false;
  obsolete.clear();
  retainedJobs.clear();
  noteIndex.clear();
#if PALA_STAGE3
  unrecognizedJob = false;
  conflictingSilenceLogs.clear();
  refreshProcessingStatus();
#endif
}

bool recorderWorkReady() { return loaded; }
bool recorderWorkStorageUnavailable() { return recorderScanIoFailed; }

static bool deferRecorderScan() {
  startRecorderWork();
  recorderScanIoFailed = true;
  recorderScanFailedAt = millis();
  return false;
}

void retryRetainedRecorderWork() {
  bool retry = !retainedJobs.empty();
#if PALA_STAGE3
  retry |= unrecognizedJob;
#endif
  if (loaded && retry) startRecorderWork();
}

bool scanRecorderWorkSlice() {
  if (loaded) return true;
  if (recorderScanIoFailed && millis() - recorderScanFailedAt < recorderScanRetryMs) return false;
  if (!cursor) {
    if (::mkdir(directory, 0777) != 0 && errno != EEXIST) return deferRecorderScan();
    cursor = opendir(directory);
    if (!cursor) return deferRecorderScan();
  }
  for (int examined = 0; examined < 4 && !pendingPriorityRecording(); ++examined) {
    errno = 0;
    const auto* entry = readdir(cursor);
    if (!entry) {
      const bool complete = !errno;
      const bool closed = closedir(cursor) == 0;
      cursor = nullptr;
      if (!complete || !closed) return deferRecorderScan();
      // Wait until after the directory scan to delete from FAT.
      for (int note : obsolete) {
        if (!cleanup(note)) {
          retainedJobs.push_back({note, 0});
          Serial.printf("[Storage] cleanup deferred for job %d\n", note);
        }
      }
      obsolete.clear();
      loaded = true;
      recorderScanIoFailed = false;
#if PALA_STAGE3
      refreshProcessingStatus();
#endif
      return true;
    }
    const int note = jobNumber(entry->d_name);
    if (note < 0) {
#if PALA_STAGE3
      unrecognizedJob = true;
#endif
      Serial.printf("[Storage] unrecognized job filename: %s\n", entry->d_name);
    } else if (note > 0 && !loadJob(note, true)) {
#if PALA_STAGE3
      retainedJobs.push_back({note, retainedFilingState(note)});
#else
      retainedJobs.push_back({note, -1});
#endif
      Serial.printf("[Storage] retained unreadable job %d\n", note);
    }
  }
  return false;
}

bool reserveRecorderWork(int note, const String& utc) {
  if (!loaded || noteIndex.size() >= maxActive) return false;
  const auto job = workPath(note, ".job");
  note_catalog::Reservation prior;
  const auto source = note_catalog::readReservation(job.c_str(), prior);
  if (source == note_catalog::ReservationState::Missing)
    return note_catalog::reserveRecording(job, note, utc.c_str());
  return source == note_catalog::ReservationState::Valid && prior.id == note && utc == prior.utc;
}

bool registerRecorderWork(int note) {
  if (!loaded || !loadJob(note, false)) return false;
  forgetRetainedJob(note);
#if PALA_STAGE3
  refreshProcessingStatus();
#endif
  return true;
}

bool visitRecorderWork(bool newestFirst, const std::function<bool(const SyncQueueEntry&)>& visit,
                       bool includeArchived) {
  if (!loaded) return false;
  for (size_t i = 0; i < noteIndex.size(); ++i) {
    const auto& row = noteIndex[newestFirst ? noteIndex.size() - 1 - i : i];
    if (!visit({row.num, row.hasText ? SyncQueueKind::Organization : SyncQueueKind::Audio})) return true;
  }
#if PALA_STAGE3
  if (includeArchived) {
    for (int note : conflictingSilenceLogs)
      if (!visit({note, SyncQueueKind::None})) return true;
    for (const auto& held : retainedJobs)
      if (!visit({held.note, SyncQueueKind::None})) return true;
  }
#endif
  return true;
}

#if PALA_STAGE3
bool markRecorderProcessing(int note) {
  if (!loaded) return false;
  const auto at = findWork(note);
  if (at == noteIndex.end() || at->num != note || at->hasText) return false;
  if (at->processing) return true;
  if (!note_transcript::storeOnce(workPath(note, ".processing").c_str(), "accepted\n")) return false;
  at->processing = true;
  refreshProcessingStatus();
#if PALA_WORKSPACE_CALENDAR
  requestWorkspaceCalendarRefresh();
#endif
  return true;
}

bool recorderArchivedNoSpeech(int note) {
  return monthly_recordings::sequence(note) && recorder_work::archivedNoSpeech(noSpeechPath(note));
}

bool clearRecorderProcessing(int note) {
  const auto at = findWork(note);
  if (!loaded) return false;
  if (at == noteIndex.end() || at->num != note)
    return recorderArchivedNoSpeech(note) ||
           std::find(conflictingSilenceLogs.begin(), conflictingSilenceLogs.end(), note) != conflictingSilenceLogs.end();
  if (!at->hasText && noteQueueState(note) == "blocked" && noteQueueError(note) == "no speech recognized") {
    if (retireNoSpeech(note, false)) return true;
    // Revisit a failed publication or cleanup before offering new work.
    startRecorderWork();
    return false;
  }
  // Other blocked or retryable jobs still have no final result. Keep their
  // durable acceptance marker until a transcript or terminal silence is known.
  return true;
}

int recorderUnsubmittedAudioCount() { return unsubmittedAudio.load(std::memory_order_relaxed); }

bool recorderHasUnsubmittedAudio() { return recorderUnsubmittedAudioCount() != 0; }

bool recorderProcessingPending() { return processingActive.load(std::memory_order_relaxed); }
int recorderAwaitingFilingCount() { return awaitingFiling.load(std::memory_order_relaxed); }

bool recorderArchiveMonthReadable(archive_month::Month month) {
  if (!loaded) return false;
  for (const auto& held : retainedJobs) {
    const int note = held.note;
    if (pendingPriorityRecording()) return false;
    if (!archive_month::belongsToMonth(month, note)) continue;
    // A verified terminal receipt permits deletion after interrupted cleanup.
    // Other unreadable work has unknown pending counts and needs recovery first.
    const auto path = receiptPath(note);
    const auto state = note_transcript::inspect(path.c_str());
    std::string digest;
    if (!note_transcript::committed(state) || !readReceipt(path, state, digest)) return false;
  }
  return true;
}

bool discardRecorderArchiveWork(int note) {
  if (!monthly_recordings::sequence(note) || !cleanup(note)) return false;
  forgetRetainedJob(note);
  const auto conflict = std::find(conflictingSilenceLogs.begin(), conflictingSilenceLogs.end(), note);
  if (conflict != conflictingSilenceLogs.end()) conflictingSilenceLogs.erase(conflict);
  const auto at = findWork(note);
  if (at != noteIndex.end() && at->num == note) noteIndex.erase(at);
  refreshProcessingStatus();
  return true;
}
#endif

SyncQueueCounts recorderWorkCounts() {
  SyncQueueCounts result;
  visitRecorderWork(false, [&](const SyncQueueEntry& entry) {
    if (entry.kind == SyncQueueKind::Audio) ++result.audio;
    else ++result.organization;
    return true;
  });
  return result;
}

bool recorderDeliveryPlan(int note, const String& proposed, String& selected) {
  if (!loaded || !monthly_recordings::sequence(note) || !noteHasCommittedTranscript(note)) return false;
  const auto at = findWork(note);
  if (at == noteIndex.end() || at->num != note || !at->hasText) return false;
  std::string plan;
  if (!recorder_work::plan(workPath(note, ".plan"), workPath(note, ".claim"),
                           {proposed.c_str(), proposed.length()}, plan)) return false;
  selected = plan.c_str();
  return true;
}

recorder_work::Claim claimRecorderDelivery(int note, const String& digest, const String& attemptOwner) {
  if (!loaded || !noteHasCommittedTranscript(note)) return recorder_work::Claim::Error;
  const auto at = findWork(note);
  if (at == noteIndex.end() || at->num != note || !at->hasText) return recorder_work::Claim::Error;
  if (note_transcript::inspect(receiptPath(note).c_str()) != note_transcript::Stored::Missing)
    return recorder_work::Claim::Error;
  return recorder_work::claim(workPath(note, ".claim"), {digest.c_str(), digest.length()},
                              {attemptOwner.c_str(), attemptOwner.length()});
}

String recorderDeliveryStatus(int note, const String& attemptOwner) {
  const std::string_view candidate(attemptOwner.c_str(), attemptOwner.length());
  if (!monthly_recordings::sequence(note) || (!candidate.empty() && !recorder_work::validOwner(candidate)))
    return "ERROR NOTE";
  if (!loaded) return "ERROR SAVE";
  const auto path = receiptPath(note);
  const auto receipt = note_transcript::inspect(path.c_str());
  if (receipt == note_transcript::Stored::Error) return "ERROR SAVE";
  std::string digest;
  if (note_transcript::committed(receipt)) {
    if (!readReceipt(path, receipt, digest)) return "ERROR SAVE";
    return String("STATUS DELIVERED ") + digest.c_str();
  }

  note_catalog::Reservation intent;
  const auto job = note_catalog::readReservation(workPath(note, ".job").c_str(), intent);
  if (job == note_catalog::ReservationState::Missing) return "ERROR NOTE";
  if (job != note_catalog::ReservationState::Valid || !reservationMatches(note, intent)) return "ERROR SAVE";
  const auto claim = workPath(note, ".claim");
  const auto state = note_transcript::inspect(claim.c_str());
  if (state == note_transcript::Stored::Missing) return "STATUS UNCLAIMED";
  if (!note_transcript::committed(state) || !recorder_work::readClaim(claim, digest)) return "ERROR SAVE";
  const char* ownership = "";
  if (!candidate.empty()) {
    if (digest.size() == 64) ownership = " LEGACY";
    else ownership = std::string_view(digest).substr(65) == candidate ? " LOCAL" : " PEER";
  }
  digest.resize(64);
  return String("STATUS PENDING ") + digest.c_str() + ownership;
}

bool finishRecorderDelivery(int note, const String& digest) {
  if (!loaded || !monthly_recordings::sequence(note) || !noteHasCommittedTranscript(note)) return false;
#if PALA_STAGE2_BENCH
  const auto claim = workPath(note, ".claim");
  if (note_transcript::inspect(receiptPath(note).c_str()) == note_transcript::Stored::Missing &&
      recorder_work::matchesClaim(claim, digest.c_str())) {
    if (stage2::loseReceipt(note)) return false;
    stage2::cutWindow(stage2::Point::Receipt, note);
  }
#endif
#if PALA_STAGE3
  const auto beforeNewReceipt = invalidateRecorderHomeDelivery;
  const auto afterNewReceipt = manualHomeDeliveryCommitted;
#else
  constexpr auto beforeNewReceipt = nullptr;
  constexpr auto afterNewReceipt = nullptr;
#endif
  if (!recorder_work::complete(workPath(note, ".claim"), receiptPath(note), {digest.c_str(), digest.length()},
                               beforeNewReceipt, afterNewReceipt))
    return false;
  // The committed receipt is authoritative even when a later unlink fails.
  // Stop offering this row before attempting cleanup; boot or manual recovery
  // will retry any remaining sidecars without issuing another write grant.
  const auto at = findWork(note);
  if (at != noteIndex.end() && at->num == note) noteIndex.erase(at);
  forgetRetainedJob(note);
  if (!cleanup(note)) {
    retainedJobs.push_back({note, 0});
    Serial.printf("[Storage] delivered job %d awaits cleanup\n", note);
  }
#if PALA_STAGE3
  refreshProcessingStatus();
#if PALA_WORKSPACE_CALENDAR
  requestWorkspaceCalendarRefresh();
#endif
#endif
  return true;
}

#endif
