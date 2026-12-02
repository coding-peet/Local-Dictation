#if PALA_STAGE3

#include "archive_month.h"
#include "archive_settings.h"
#include "note_config.h"
#include "record.h"
#include "recorder_store.h"
#include "usb_sync.h"
#if PALA_STAGE3_DIAGNOSTICS
#include "note_button.h"
#include "note_peers.h"
#include "settings.h"
#include "stage2_bench.h"
#endif

#include <array>
#include <dirent.h>
#include <sys/stat.h>
#include <unistd.h>

namespace {
using namespace archive_month;
Job job("/sdcard/.pala-archive-delete-v1");
SpaceRefresh capacity;
bool mounted = false, failed = false;
std::optional<ArchiveMonthConfirmation> confirmation;
uint32_t promptedAt = 0;
constexpr uint32_t confirmationLifetimeMs = 120000;
#if PALA_STAGE3_DIAGNOSTICS
constexpr int diagnosticFixtureMonth = 208807;
unsigned diagnosticFixtureUnlinks = 0;
bool diagnosticFixtureArmed = false;

enum class DiagnosticRecovery { None, Restart, PowerCut };
constexpr int diagnosticRecoveryMonth = 208809;
DiagnosticRecovery diagnosticRecovery = DiagnosticRecovery::None;
std::optional<uint32_t> diagnosticCutAt;

template<size_t N>
bool consumeDiagnosticMarker(const char* path, const char (&expected)[N]) {
  auto* file = std::fopen(path, "rb");
  if (!file) return false;
  char bytes[N];
  const size_t length = std::fread(bytes, 1, sizeof(bytes), file);
  const bool valid = length == N - 1 && std::feof(file) && !std::memcmp(bytes, expected, N - 1);
  return std::fclose(file) == 0 && valid && std::remove(path) == 0;
}

void armDiagnosticFixture() {
  if (!palaDeveloperModeEnabled() || !noteDeviceSerial().equalsIgnoreCase("70041dd816a8")) return;
  diagnosticFixtureArmed = consumeDiagnosticMarker("/sdcard/.pala-stage3-archive-rec-fixture-v1",
                                                    "DEV-ARCHIVE-REC-208807\n");
  constexpr char path[] = "/sdcard/.pala-stage3-archive-recovery-fixture-v1";
  if (consumeDiagnosticMarker(path, "DEV-ARCHIVE-RESTART-208809\n"))
    diagnosticRecovery = DiagnosticRecovery::Restart;
  else if (consumeDiagnosticMarker(path, "DEV-ARCHIVE-POWER-208809\n"))
    diagnosticRecovery = DiagnosticRecovery::PowerCut;
}
#endif

std::string monthPath(Month month) {
  char date[8];
  std::snprintf(date, sizeof(date), "%06d", month.key);
  return std::string(month.legacy ? "/sdcard/notes/" : "/sdcard/recordings/") + date;
}

bool storageBusy() {
  return pendingPriorityRecording() || usbSyncActive() || bluetoothSyncActive();
}

bool scanMonth(Month month, const Visitor& visit) {
  if (!mounted || storageBusy() || !recorderArchiveMonthReadable(month)) return false;
  const auto directory = monthPath(month);
  DIR* handle = opendir(directory.c_str());
  if (!handle) return false;
  bool done = false;
  while (!storageBusy()) {
    errno = 0;
    const auto* entry = readdir(handle);
    if (!entry) { done = errno == 0; break; }
    const std::string_view name(entry->d_name);
    if (name == "." || name == "..") continue;
    if (!validFilename(name)) break;
    const std::string filename(name);
    struct stat info{};
    if (::stat((directory + "/" + filename).c_str(), &info) != 0 || !S_ISREG(info.st_mode) ||
        !visit({filename, 0, Pending::None, static_cast<uint64_t>(info.st_size),
                static_cast<uint64_t>(info.st_mtime)})) break;
  }
  if (closedir(handle) != 0 || !done) return false;
  bool complete = true;
  const bool ready = visitRecorderWork(false, [&](const SyncQueueEntry& row) {
    if (storageBusy()) { complete = false; return false; }
    if (!belongsToMonth(month, row.note)) return true;
    Pending phase = Pending::None;
    if (row.kind == SyncQueueKind::Audio) phase = Pending::Audio;
    else if (row.kind == SyncQueueKind::Organization) phase = Pending::Delivery;
    complete = visit({"", row.note, phase});
    return complete;
  }, true);
  return ready && complete && !storageBusy();
}

bool removeMember(Month month, const Member& member) {
  if (member.note) return discardRecorderArchiveWork(member.note);
  const std::string path = monthPath(month) + "/" + member.name;
  struct stat info{};
  if (::stat(path.c_str(), &info) != 0) return errno == ENOENT;
  // This also protects a subdirectory or a different file kind introduced
  // after the confirmation, even if it matches an approved filename.
  if (!S_ISREG(info.st_mode) || static_cast<uint64_t>(info.st_size) != member.size ||
      static_cast<uint64_t>(info.st_mtime) != member.modified) return true;
  if (::unlink(path.c_str()) != 0) return false;
#if PALA_STAGE3_DIAGNOSTICS
  if (diagnosticFixtureArmed && !month.legacy && month.key == diagnosticFixtureMonth)
    noteDiagnosticArchiveUnlink(++diagnosticFixtureUnlinks);
  if (diagnosticRecovery != DiagnosticRecovery::None && !month.legacy && month.key == diagnosticRecoveryMonth) {
    diagnosticCutAt = millis();
    noteDiagnosticArchiveCutReady(diagnosticRecovery == DiagnosticRecovery::Restart);
  }
#endif
  return true;
}

void finishMonth(Month month) {
  // New captures may now be present. Removing a nonempty directory fails
  // without touching its contents.
  ::rmdir(monthPath(month).c_str());
}

std::string newToken() {
  std::array<uint8_t, 16> entropy{};
  if (!noteConfigRandom(entropy.data(), entropy.size())) return {};
  constexpr char digits[] = "0123456789abcdef";
  std::string token;
  token.reserve(entropy.size() * 2);
  for (uint8_t byte : entropy) {
    token.push_back(digits[byte >> 4]);
    token.push_back(digits[byte & 15]);
  }
  return token;
}
} // namespace

void mountArchiveMonthDeletion() {
  mounted = true;
  const bool pending = job.active();
#if PALA_STAGE3_DIAGNOSTICS
  if (pending) armDiagnosticFixture();
#else
  (void)pending;
#endif
}

bool archiveMonthDeletionActive() { return mounted && job.active(); }
bool archiveMonthDeletionFailed() { return failed; }

void maintainArchiveMonthDeletion() {
  const bool deleting = !failed && archiveMonthDeletionActive();
  if ((!deleting && !capacity.pending()) || storageBusy()) return;
  RecordingWindow microphone;
  if (!deleting) {
    capacity.service(storageBusy, refreshRecordingSpace);
    return;
  }
#if PALA_STAGE3_DIAGNOSTICS
  if (diagnosticCutAt) {
    const uint32_t elapsed = millis() - *diagnosticCutAt;
    if (diagnosticRecovery == DiagnosticRecovery::Restart && elapsed >= 1500) {
      stage2::configure("clock-fail-next-boot", 0);
      ESP.restart();
      return;
    }
    if (elapsed < 120000) return;
    diagnosticCutAt.reset();
    diagnosticRecovery = DiagnosticRecovery::None;
  }
  const auto progress = job.advance(removeMember, finishMonth, [] { return diagnosticCutAt || storageBusy(); });
#else
  const auto progress = job.advance(removeMember, finishMonth, storageBusy);
#endif
  capacity.observe(progress);
#if PALA_STAGE3_DIAGNOSTICS
  if (diagnosticFixtureArmed && progress == Progress::Completed) {
    noteDiagnosticArchiveCompleted(diagnosticFixtureUnlinks);
    diagnosticFixtureArmed = false;
  }
#endif
  if (progress == archive_month::Progress::Error) {
    failed = true;
    Serial.println("[Archive] Cannot replay the month deletion journal.");
  }
}

void cancelArchiveMonthConfirmation() { confirmation.reset(); }

std::optional<ArchiveMonthConfirmation> prepareArchiveMonthDeletion(archive_month::Month month) {
  cancelArchiveMonthConfirmation();
  if (!mounted || archiveMonthDeletionActive()) return {};
  RecordingWindow microphone;
  const auto inventory = archive_month::preview(month, scanMonth);
  if (!inventory) return {};
  auto token = newToken();
  if (token.empty()) return {};
  promptedAt = millis();
  confirmation = ArchiveMonthConfirmation{month, *inventory, std::move(token)};
  return confirmation;
}

archive_month::Stage confirmArchiveMonthDeletion(archive_month::Month month, std::string_view token) {
  using archive_month::Stage;
  auto approved = std::exchange(confirmation, std::nullopt);
  if (!approved || !(approved->month == month) || approved->token != token ||
      millis() - promptedAt >= confirmationLifetimeMs) return Stage::Changed;
  if (storageBusy() || !mounted || archiveMonthDeletionActive()) return Stage::Unavailable;
  RecordingWindow microphone;
  closeArchiveSettings();
  return job.stage(month, approved->inventory, scanMonth, [](std::FILE* file) {
    return !storageBusy() && ::fsync(::fileno(file)) == 0;
  });
}
#endif
