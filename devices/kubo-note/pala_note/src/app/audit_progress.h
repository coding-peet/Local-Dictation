#pragma once

#include "storage_audit_policy.h"
#include "ui_locale.h"
#include <cstdio>

enum class NoteStorageAuditPhase : uint8_t {
  LoadCatalog, Trash, LoadQueue, CheckCatalog, Discovering, Checking, ScanOrphans,
  TaskState, AgendaKeys, AgendaStates, SortStates, SortAgenda, AgendaSources, QueueSources,
  BuildAgenda, BuildQueue, VerifyAgenda, VerifyQueue, VerifyKeys, Saving, Finished, Incomplete
};
struct NoteStorageAuditProgress {
  NoteStorageAuditPhase phase;
  uint32_t checked, total, problems, elapsedSeconds;
};
using NoteStorageAuditProgressCallback = void (*)(const NoteStorageAuditProgress&);

// These hooks are inactive outside the exclusive, physically confirmed audit.
void noteAuditWork(NoteStorageAuditPhase phase, uint32_t done, uint32_t total = 0);

namespace note_maintenance {
class AuditDisplay {
 public:
  AuditDisplay(uint32_t startedAt, NoteStorageAuditProgressCallback notify)
      : startedAt_(startedAt), notify_(notify) {}
  void update(uint32_t now, NoteStorageAuditPhase phase, uint32_t done, uint32_t total,
              uint32_t problems, bool force = false) {
    if (shown_ && !force && now - lastAt_ < 3000) return;
    shown_ = true;
    lastAt_ = now;
    if (notify_) notify_({phase, done, total, problems, (now - startedAt_) / 1000});
  }
 private:
  uint32_t startedAt_, lastAt_ = 0;
  NoteStorageAuditProgressCallback notify_;
  bool shown_ = false;
};

struct AuditCaption { const char* phase; const char* unit; };
inline AuditCaption auditCaption(NoteStorageAuditPhase phase, note_ui::Language language = note_ui::Language::English) {
  using note_ui::TextId;
  auto labels = [language](TextId text, TextId unit) -> AuditCaption {
    return {note_ui::epaperText(language, text), note_ui::epaperText(language, unit)};
  };
  using P = NoteStorageAuditPhase;
  switch (phase) {
    case P::LoadCatalog: return labels(TextId::AuditLoadCatalog, TextId::UnitRows);
    case P::Trash: return labels(TextId::AuditTrash, TextId::UnitEntries);
    case P::LoadQueue: return labels(TextId::AuditLoadQueue, TextId::UnitRows);
    case P::CheckCatalog: return labels(TextId::AuditCheckCatalog, TextId::UnitRows);
    case P::Discovering: return labels(TextId::AuditDiscovering, TextId::UnitFiles);
    case P::Checking: return labels(TextId::AuditChecking, TextId::UnitNotes);
    case P::ScanOrphans: return labels(TextId::AuditScanOrphans, TextId::UnitFiles);
    case P::TaskState: return labels(TextId::AuditTaskState, TextId::UnitRows);
    case P::AgendaKeys: return labels(TextId::AuditAgendaKeys, TextId::UnitKeys);
    case P::AgendaStates: return labels(TextId::AuditAgendaStates, TextId::UnitRows);
    case P::SortStates: return labels(TextId::AuditSortStates, TextId::UnitKeys);
    case P::SortAgenda: return labels(TextId::AuditSortAgenda, TextId::UnitKeys);
    case P::AgendaSources: return labels(TextId::AuditAgendaSources, TextId::UnitNotes);
    case P::QueueSources: return labels(TextId::AuditQueueSources, TextId::UnitNotes);
    case P::BuildAgenda: return labels(TextId::AuditBuildAgenda, TextId::UnitNotes);
    case P::BuildQueue: return labels(TextId::AuditBuildQueue, TextId::UnitNotes);
    case P::VerifyAgenda: return labels(TextId::AuditVerifyAgenda, TextId::UnitNotes);
    case P::VerifyQueue: return labels(TextId::AuditVerifyQueue, TextId::UnitNotes);
    case P::VerifyKeys: return labels(TextId::AuditVerifyKeys, TextId::UnitKeys);
    case P::Saving: return labels(TextId::AuditSaving, TextId::UnitNotes);
    case P::Finished: return labels(TextId::AuditFinished, TextId::UnitNotes);
    case P::Incomplete: return labels(TextId::AuditIncomplete, TextId::UnitNotes);
  }
  return labels(TextId::AuditStorage, TextId::UnitItems);
}

inline void auditCountText(const NoteStorageAuditProgress& frame, char* text, size_t capacity,
                           note_ui::Language language = note_ui::Language::English) {
  const auto done = static_cast<unsigned long>(frame.checked);
  if (frame.total && (frame.checked < frame.total || frame.phase == NoteStorageAuditPhase::Finished)) {
    std::snprintf(text, capacity, "%lu / %lu %s", done, static_cast<unsigned long>(frame.total),
                  auditCaption(frame.phase, language).unit);
  } else {
    std::snprintf(text, capacity, "%lu %s", done, auditCaption(frame.phase, language).unit);
  }
}

inline unsigned auditBarPercent(const NoteStorageAuditProgress& frame) {
  if (frame.phase == NoteStorageAuditPhase::Finished) return 100;
  if (!frame.total) return 0;
  const auto percent = uint64_t{frame.checked} * 100 / frame.total;
  return percent > 99 ? 99 : static_cast<unsigned>(percent);
}

template<class Arm, class Restart>
bool executeConfirmedRestart(NoteRestartMode mode, bool accepted, uint32_t& cookie, uint32_t token,
                             Arm markRunning, Restart restart) {
  if (!accepted) return true;
  cookie = 0;
  if (mode == NoteRestartMode::Audit) {
    if (!markRunning()) return false;
    cookie = token;
  }
  restart();
  return true;
}

// Consume the retained cookie *before* long SD operations. Persist Incomplete
// first so every power cut thereafter already has the correct Settings state.
template<class Report, class Save>
bool claimAuditBoot(bool cookie, bool softwareReset, Report& report, Save save) {
  const bool claimed = shouldRunConfirmedAudit(cookie, softwareReset, report.state);
  if (report.state != AuditState::Running) return false;
  report.state = AuditState::Incomplete;
  return save(report) && claimed;
}

template<class Report, class Save>
bool finishAudit(bool verified, Report& report, Save save) {
  if (verified) {
    report.state = AuditState::Complete;
    if (save(report)) return true;
  }
  report.state = AuditState::Incomplete;
  save(report);
  return false;
}

constexpr AuditState visibleAuditState(AuditState state, bool active) {
  if (active) return AuditState::Running;
  return state == AuditState::Running ? AuditState::Incomplete : state;
}
}  // namespace note_maintenance
