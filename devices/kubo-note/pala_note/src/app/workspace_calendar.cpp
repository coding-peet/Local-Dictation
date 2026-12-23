#if PALA_WORKSPACE_CALENDAR
#include "workspace_calendar.h"
#include "workspace_view_data.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <ctime>
#include <utility>
#include <vector>

#include "bridge_client.h"
#include "bridge_http_get.h"
#include "display_pipeline.h"
#include "draw.h"
#include "settings.h"
#include "ui_locale.h"
#include "home_almanac.h"
#include "note_peers.h"
#include "notes.h"
#include "storage_commit.h"
#include <SD_MMC.h>
#include <atomic>
#include <esp_attr.h>

namespace {
using workspace_view::maxRows;
using workspace_view::rowsPerPage;
using workspace_view::Status;
constexpr size_t maxBody = kWorkspaceCalendarMaxBytes;

struct Row {
  String title;
  String start;
  String end;
  bool event;
};

enum class SnapshotAccess { Data, Unavailable, Unsupported, Denied };

struct Snapshot {
  std::vector<Row> rows;
  SnapshotAccess access = SnapshotAccess::Data;
  String peerId;
  int64_t updated = 0;
  bool offline = false;
  bool truncated = false;
#if PALA_STAGE3
  std::optional<workspace_view::SavedItems> saved;
#endif
};

Snapshot calendar;
// The low bit marks a pending generation. A late reply can only finish its own generation.
RTC_DATA_ATTR std::atomic<uint32_t> refreshState{0};
WorkspaceCalendarWrite lastWorkspaceResult = WorkspaceCalendarWrite::Unsupported;

void finishWorkspaceRefresh(uint32_t request, WorkspaceCalendarWrite status) {
  const uint32_t complete = request & ~uint32_t{1};
  if (refreshState.compare_exchange_strong(request, complete)) lastWorkspaceResult = status;
}
constexpr const char* cachePath = "/.workspace-calendar.json";

bool persistCalendar(const String& body, const String& peer) {
  JsonDocument doc;
  doc["peer"] = peer;
  doc["payload"] = body;
  const String path(cachePath), temporary = path + ".tmp";
  File file = SD_MMC.open(temporary.c_str(), FILE_WRITE);
  if (!file) return false;
  const size_t expected = measureJson(doc);
  const size_t written = serializeJson(doc, file);
  file.close();
  if (written == expected && commitStoredFile(SD_MMC, path, temporary)) return true;
  SD_MMC.remove(temporary.c_str());
  return false;
}

bool usableTime(const String& value) {
  const auto day = value.substring(0, 10);
  if (!validForecastDate(day.c_str())) return false;
  if (value.length() == 10) return true;
  return value.length() == 16 && value[10] == 'T' && value[13] == ':' &&
         isDigit(value[11]) && isDigit(value[12]) &&
         isDigit(value[14]) && isDigit(value[15]) &&
         value.substring(11, 13).toInt() < 24 && value.substring(14).toInt() < 60;
}

Status snapshotStatus() {
  const bool paired = calendar.updated > 0 && !notePeerById(calendar.peerId).token.isEmpty();
  return workspace_view::cacheStatus(time(nullptr), calendar.updated, paired, calendar.offline);
}

String offlineLabel() {
  char iso[21]{};
  const time_t updated = calendar.updated;
  const tm* utc = gmtime(&updated);
  if (utc) strftime(iso, sizeof(iso), "%Y-%m-%dT%H:%M:%SZ", utc);
  const String local = utcToLocalDeviceLabel(iso);
  return "OFFLINE " + local.substring(8, 10) + "." + local.substring(5, 7) + " " + local.substring(11, 16);
}

bool parseCalendar(const String& body, const String& peer, Snapshot& next) {
  JsonDocument doc;
  if (deserializeJson(doc, body, DeserializationOption::NestingLimit(4))) return false;
  const String status = doc["status"] | "";
  if (status == "unavailable") next.access = SnapshotAccess::Unavailable;
  else if (status == "unsupported") next.access = SnapshotAccess::Unsupported;
  else if (status == "denied") next.access = SnapshotAccess::Denied;
  if (next.access != SnapshotAccess::Data) return true;
  if (status != "online" && status != "offline") return false;
  next.peerId = peer;
  next.updated = doc["updated"] | int64_t{0};
  next.offline = status == "offline";
  next.truncated = doc["truncated"] | false;
#if PALA_STAGE3
  next.saved = workspace_view::readSavedItems(doc["saved"]);
#endif
  const auto rows = doc["rows"].as<JsonArrayConst>();
  if (next.updated <= 0 || rows.isNull() || rows.size() > maxRows) return false;
  next.rows.reserve(rows.size());
  for (JsonObjectConst item : rows) {
    const String kind = item["kind"] | "";
    Row row = {item["title"] | "", item["start"] | "", item["end"] | "", kind == "event"};
    if ((kind != "task" && kind != "event") || row.title.length() > 400 ||
        !usableTime(row.start) || (row.event && !usableTime(row.end))) return false;
    next.rows.push_back(std::move(row));
  }
  return true;
}

void denyWorkspaceCalendar(const String& peer) {
  calendar = Snapshot{};
  // Replace the paired cache with a tombstone so wake cannot resurrect revoked rows.
  if (!persistCalendar("{\"status\":\"denied\"}", peer)) {
    const String path(cachePath);
    SD_MMC.remove(path.c_str());
    SD_MMC.remove((path + ".tmp").c_str());
    SD_MMC.remove((path + ".bak").c_str());
  }
}

WorkspaceCalendarWrite applyWorkspaceCalendar(const String& body, const String& peer) {
  Snapshot next;
  if (body.isEmpty() || body.length() > maxBody || !parseCalendar(body, peer, next)) {
    calendar.offline = true;
    return WorkspaceCalendarWrite::Rejected;
  }
  if (next.access == SnapshotAccess::Denied) {
    denyWorkspaceCalendar(peer);
    return WorkspaceCalendarWrite::Offline;
  }
  if (next.access != SnapshotAccess::Data) {
    calendar.offline = true;
    return next.access == SnapshotAccess::Unsupported ? WorkspaceCalendarWrite::Unsupported
                                                      : WorkspaceCalendarWrite::Offline;
  }
  // A fresh request ID can still carry a stale provider snapshot. Keep both
  // views from the last usable response, including their original expiry.
  if (calendar.peerId == peer && snapshotStatus() != Status::Unavailable &&
      (next.updated < calendar.updated ||
       workspace_view::cacheStatus(time(nullptr), next.updated, true, next.offline) == Status::Unavailable)) {
    calendar.offline = true;
    return WorkspaceCalendarWrite::Offline;
  }
  if (!persistCalendar(body, peer)) {
    calendar.offline = true;
    return WorkspaceCalendarWrite::Rejected;
  }
  calendar = std::move(next);
  return workspaceCalendarFresh() ? WorkspaceCalendarWrite::Online : WorkspaceCalendarWrite::Offline;
}

String dayTime(const Row& row) {
  String result = row.start.substring(8, 10) + "." + row.start.substring(5, 7);
  if (row.start.length() == 16) {
    result += "  " + row.start.substring(11);
    if (row.end.length() == 16 && row.start.substring(0, 10) == row.end.substring(0, 10))
      result += "-" + row.end.substring(11);
  }
  return result;
}

int fetchWorkspaceCalendar(ProviderClient& client, const char* path, uint32_t request = 0,
                           WorkspaceCalendarWrite* result = nullptr, bool fresh = false) {
  String body;
  const int status = pairedBridgeGet(client, path, {{"X-Pala-Workspace-Refresh", fresh ? "1" : ""}},
                                     {HTTP_CODE_OK}, fresh ? 7000 : 700, maxBody, body);
  if (request && request != workspaceCalendarRefreshRequest()) return status;
  WorkspaceCalendarWrite written = WorkspaceCalendarWrite::Offline;
  if (status == HTTP_CODE_OK) {
    written = applyWorkspaceCalendar(body, client.bridge().id);
  } else if (status == HTTP_CODE_UNAUTHORIZED || status == HTTP_CODE_FORBIDDEN) {
    denyWorkspaceCalendar(client.bridge().id);
  } else {
    calendar.offline = true;
    if (status == HTTP_CODE_NOT_FOUND) written = WorkspaceCalendarWrite::Unsupported;
  }
  if (result) *result = written;
  return status;
}
}

void loadWorkspaceCalendar() {
  calendar = Snapshot{};
  const String path(cachePath);
  if (!recoverStoredFile(SD_MMC, path)) return;
  File file = SD_MMC.open(cachePath, FILE_READ);
  // The JSON envelope escapes the original body, which can double its size.
  if (!file || file.isDirectory() || file.size() > 2 * maxBody + 256) return;
  JsonDocument doc;
  if (deserializeJson(doc, file, DeserializationOption::NestingLimit(2))) return;
  const String peer = doc["peer"] | "";
  const String body = doc["payload"] | "";
  if (peer.isEmpty() || notePeerById(peer).token.isEmpty() || body.length() > maxBody) return;
  Snapshot restored;
  if (parseCalendar(body, peer, restored) && restored.updated > 0) {
    // A restored snapshot has not contacted the provider in this wake cycle.
    restored.offline = true;
    calendar = std::move(restored);
  }
}

void requestWorkspaceCalendarRefresh() {
  uint32_t current = refreshState.load();
  while (!refreshState.compare_exchange_weak(current, (current | uint32_t{1}) + uint32_t{2})) {}
}

void requestManualWorkspaceRefresh() {
  lastWorkspaceResult = WorkspaceCalendarWrite::Pending;
  requestWorkspaceCalendarRefresh();
}

bool workspaceCalendarFresh() {
  if (snapshotStatus() != Status::Online) return false;
#if PALA_STAGE3
  return calendar.saved.has_value();
#else
  return true;
#endif
}

bool manualWorkspaceRefreshFailed() {
  // A dashboard-only Bridge is supported, provided there is no offline
  // Workspace snapshot for this result to be mistaken for.
  if (lastWorkspaceResult == WorkspaceCalendarWrite::Unsupported) return calendar.updated != 0;
  return lastWorkspaceResult != WorkspaceCalendarWrite::Online || !workspaceCalendarFresh();
}

uint32_t workspaceCalendarRefreshRequest() {
  const uint32_t state = refreshState.load();
  return state & 1 ? state : 0;
}

bool workspaceCalendarRefreshPending() { return workspaceCalendarRefreshRequest() != 0; }
void markWorkspaceCalendarOffline() { calendar.offline = true; }

WorkspaceCalendarWrite storePairedWorkspaceCalendar(const String& body, const String& peer, uint32_t request) {
  if (!request || request != workspaceCalendarRefreshRequest() || notePeerById(peer).token.isEmpty())
    return WorkspaceCalendarWrite::Rejected;
  const auto status = applyWorkspaceCalendar(body, peer);
  finishWorkspaceRefresh(request, status);
  return status;
}

WorkspaceCalendarWrite refreshWorkspaceCalendar() {
  const uint32_t request = workspaceCalendarRefreshRequest();
  if (!request) return WorkspaceCalendarWrite::Unsupported;
  ProviderClient client;
  client.setHandshakeTimeout(1);
  WorkspaceCalendarWrite result = WorkspaceCalendarWrite::Offline;
#if PALA_STAGE3
  const int status = fetchWorkspaceCalendar(client, "/pala/workspace-calendar?v=2", request, &result, true);
  if (status == HTTP_CODE_NOT_FOUND && request == workspaceCalendarRefreshRequest())
#endif
    fetchWorkspaceCalendar(client, "/pala/workspace-calendar", request, &result);
  finishWorkspaceRefresh(request, result);
  return result;
}

int workspaceCalendarPages() {
  if (snapshotStatus() == Status::Unavailable || calendar.rows.empty()) return 1;
  return (calendar.rows.size() + rowsPerPage - 1) / rowsPerPage;
}

void showWorkspaceCalendar(int page) {
  const auto language = note_ui::languageFromCode(palaUiLanguage().c_str()).value_or(note_ui::Language::English);
  auto label = [language](note_ui::TextId id) { return note_ui::epaperText(language, id); };
  clearWhite();
  drawStr(10, 8, label(note_ui::TextId::Calendar), 1, BLACK);
  hline(10, 29, 180, BLACK);
  const Status availability = snapshotStatus();
  if (availability == Status::Unavailable) {
    drawStrC(W / 2, 78, label(note_ui::TextId::Unavailable), 1, BLACK);
    drawStrC(W / 2, 100, label(note_ui::TextId::RefreshFromHome), 1, BLACK);
  } else {
    String status;
    if (availability == Status::Offline) {
      status = offlineLabel();
    } else if (calendar.truncated) {
      status = String(label(note_ui::TextId::FirstItems)) + " " + String(maxRows);
    }
    if (!status.isEmpty()) drawStrFit(10, 35, 180, status.c_str(), 1, BLACK);
    if (calendar.rows.empty()) drawStrC(W / 2, 85, label(note_ui::TextId::NoUpcomingItems), 1, BLACK);
    for (int line = 0; line < rowsPerPage; ++line) {
      const auto index = page * rowsPerPage + line;
      if (index < 0 || index >= static_cast<int>(calendar.rows.size())) break;
      const auto& row = calendar.rows[index];
      const int y = 54 + 38 * line;
      const String when = dayTime(row) + "  " + label(row.event ? note_ui::TextId::Event : note_ui::TextId::Task);
      drawStrFit(10, y, 180, when.c_str(), 1, BLACK);
      const String title = normalizeForDisplay(row.title);
      drawStrFit(10, y + 16, 180, title.isEmpty() ? label(note_ui::TextId::Untitled) : title.c_str(), 1, BLACK);
    }
  }
  hline(10, 174, 180, BLACK);
  if (page + 1 < workspaceCalendarPages()) drawStr(10, 181, label(note_ui::TextId::Next), 1, BLACK);
#if PALA_STAGE3
  else drawStr(10, 181, label(note_ui::TextId::SavedItems), 1, BLACK);
#endif
  drawStr(145, 181, label(note_ui::TextId::Home), 1, BLACK);
  note_display::present(note_display::Refresh::Regular, nullptr, true);
}

#if PALA_STAGE3
int workspaceSavedItemsPages() {
  return workspace_view::savedPages(snapshotStatus() != Status::Unavailable && calendar.saved
                                       ? &*calendar.saved : nullptr);
}

void showWorkspaceSavedItems(int page) {
  const auto language = note_ui::languageFromCode(palaUiLanguage().c_str()).value_or(note_ui::Language::English);
  auto label = [language](note_ui::TextId id) { return note_ui::epaperText(language, id); };
  clearWhite();
  drawStr(10, 8, label(note_ui::TextId::SavedItems), 1, BLACK);
  hline(10, 29, 180, BLACK);
  const Status availability = snapshotStatus();
  if (!calendar.saved || availability == Status::Unavailable) {
    drawStrC(W / 2, 78, label(note_ui::TextId::Unavailable), 1, BLACK);
    drawStrC(W / 2, 100, label(note_ui::TextId::RefreshFromHome), 1, BLACK);
  } else {
    const auto& list = *calendar.saved;
    const String listName = normalizeForDisplay(list.title.c_str());
    if (!listName.isEmpty()) drawStrFit(10, 33, 180, listName.c_str(), 1, BLACK);
    if (availability == Status::Offline) {
      const auto status = offlineLabel();
      drawStrFit(10, 50, 145, status.c_str(), 1, BLACK);
    }
    if (list.truncated) drawStrFit(159, 50, 31, "32+", 1, BLACK);
    if (list.rows.empty()) drawStrC(W / 2, 86, label(note_ui::TextId::NoOpenItems), 1, BLACK);
    for (int row = 0; row < rowsPerPage; ++row) {
      const auto index = page * rowsPerPage + row;
      if (index < 0 || index >= static_cast<int>(list.rows.size())) break;
      const int y = 68 + row * 35;
      auto title = normalizeForDisplay(list.rows[index].c_str());
      if (title.isEmpty()) title = label(note_ui::TextId::Untitled);
      constexpr int titleWidth = 180;
      const auto firstLine = workspace_view::firstTitleLine(
          {title.c_str(), title.length()}, [](std::string_view prefix) {
            return textW(std::string(prefix).c_str(), 1) <= titleWidth;
          });
      drawStrFit(10, y, titleWidth, title.substring(0, firstLine).c_str(), 1, BLACK);
      if (firstLine < title.length()) {
        auto remainder = title.substring(firstLine);
        remainder.trim();
        drawStrFit(10, y + 15, titleWidth, remainder.c_str(), 1, BLACK);
      }
    }
  }
  hline(10, 174, 180, BLACK);
  if (page + 1 < workspaceSavedItemsPages()) drawStr(10, 181, label(note_ui::TextId::Next), 1, BLACK);
  drawStr(145, 181, label(note_ui::TextId::Home), 1, BLACK);
  note_display::present(note_display::Refresh::Regular, nullptr, true);
}
#endif
#endif
