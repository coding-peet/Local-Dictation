#define PALA_STAGE3 1
#define PALA_WORKSPACE_CALENDAR 1
#define RTC_DATA_ATTR
// Exercises the production persistence, parser and wake loader extracted by
// prepare_stage3_archive_host.py, with a bounded in-memory SD implementation.
#include <ArduinoJson.h>
#include "workspace_view_data.h"
#include "workspace_calendar.h"
#include "home_refresh_result.h"
#include "storage_commit.h"
#include <atomic>
#include <cassert>
#include <map>
#include <memory>
#include <string>
#include <vector>

constexpr size_t maxBody = kWorkspaceCalendarMaxBytes;
using workspace_view::maxRows;
struct File {
  std::shared_ptr<std::string> data;
  size_t cursor = 0;
  explicit operator bool() const { return bool(data); }
  bool isDirectory() const { return false; }
  size_t size() const { return data->size(); }
  void close() {}
  size_t write(uint8_t byte) { data->push_back(char(byte)); return 1; }
  size_t write(const uint8_t* bytes, size_t length) {
    data->append(reinterpret_cast<const char*>(bytes), length); return length;
  }
  int read() { return cursor < data->size() ? uint8_t((*data)[cursor++]) : -1; }
  size_t readBytes(char* bytes, size_t count) {
    size_t n = 0;
    while (n < count && cursor < data->size()) bytes[n++] = (*data)[cursor++];
    return n;
  }
};
constexpr bool FILE_WRITE = true, FILE_READ = false;
struct Card {
  std::map<std::string, std::shared_ptr<std::string>> files;
  bool writable = true;
  File open(const char* path, bool write) {
    if (write) {
      if (!writable) return {};
      files[path] = std::make_shared<std::string>();
    }
    auto at = files.find(path);
    return {at == files.end() ? nullptr : at->second};
  }
  bool exists(const char* path) { return files.count(path); }
  bool remove(const char* path) { return files.erase(path); }
  bool rename(const char* from, const char* to) {
    if (!files.count(from) || files.count(to)) return false;
    files[to] = files[from]; files.erase(from); return true;
  }
} SD_MMC;
bool paired = true;
struct Peer { std::string token; };
Peer notePeerById(const std::string& id) { return {paired && id == "bridge-a" ? "token" : ""}; }
bool usableTime(const std::string& time) { return time.size() == 10 || time.size() == 16; }
constexpr int HTTP_CODE_OK = 200, HTTP_CODE_UNAUTHORIZED = 401;
constexpr int HTTP_CODE_FORBIDDEN = 403, HTTP_CODE_NOT_FOUND = 404;
struct ProviderClient {
  struct Bridge { std::string id = "bridge-a", token = "token"; } peer;
  const Bridge& bridge() { return peer; }
  void setHandshakeTimeout(int) {}
};
int responseCode = HTTP_CODE_OK;
std::string responseBody;
std::string requestHeader;
void (*duringGet)() = nullptr;
struct BridgeGetHeader { const char* name; std::string value; };
int pairedBridgeGet(ProviderClient&, const char*, std::initializer_list<BridgeGetHeader> headers,
                    std::initializer_list<int>, uint16_t, size_t bodyLimit, std::string& body) {
  for (const auto& header : headers) {
    if (std::string(header.name) == "X-Pala-Workspace-Refresh") requestHeader = header.value;
  }
  if (duringGet) duringGet();
  if (responseBody.size() <= bodyLimit) body = responseBody;
  return responseCode;
}
using workspace_view::Status;
int64_t workspaceNow = 100010;
std::string currentUtcIso() { return "2026-12-10T10:16:00Z"; }
std::string utcToLocalDeviceLabel(const std::string&) { return "2026-12-10 11:16"; }
int recorderAwaitingFilingCount() { return 0; }
#include "workspace_cache_actual.inc"

int main() {
  const std::string body = R"({"status":"online","updated":100000,"truncated":false,"rows":[{"kind":"task","title":"Appointment","start":"2026-12-03","end":""}],"saved":{"title":"Notes","truncated":false,"rows":[{"title":"First note","completed":false}]}})";
  loadWorkspaceCalendar();
  assert(calendar.updated == 0);
  assert(persistCalendar(body, "bridge-a"));
  calendar = Snapshot{}; // Simulate lost RAM during deep sleep.
  loadWorkspaceCalendar();
  assert(calendar.updated == 100000 && calendar.offline);
  assert(calendar.rows.size() == 1 && calendar.rows[0].title == "Appointment");
  assert(calendar.saved && calendar.saved->rows.size() == 1);
  assert(calendar.saved->rows[0] == "First note");
  ProviderClient client;
  responseBody = R"({"status":"unavailable"})";
  fetchWorkspaceCalendar(client, "/calendar");
  assert(calendar.saved && calendar.offline);
  loadWorkspaceCalendar();
  assert(calendar.saved && calendar.saved->rows[0] == "First note");
  responseBody = "invalid network JSON";
  fetchWorkspaceCalendar(client, "/calendar");
  assert(calendar.saved);
  responseCode = 500;
  fetchWorkspaceCalendar(client, "/calendar");
  assert(calendar.saved && calendar.offline);
  responseCode = HTTP_CODE_UNAUTHORIZED;
  fetchWorkspaceCalendar(client, "/calendar");
  assert(!calendar.saved);
  loadWorkspaceCalendar();
  assert(!calendar.saved && !calendar.updated);
  assert(persistCalendar(body, "bridge-a"));
  loadWorkspaceCalendar();

  requestWorkspaceCalendarRefresh();
  const uint32_t firstRequest = workspaceCalendarRefreshRequest();
  requestWorkspaceCalendarRefresh();
  const uint32_t replacementRequest = workspaceCalendarRefreshRequest();
  assert(firstRequest && replacementRequest && firstRequest != replacementRequest);
  assert(storePairedWorkspaceCalendar(body, "bridge-a", firstRequest) == WorkspaceCalendarWrite::Rejected);
  assert(storePairedWorkspaceCalendar(body, "foreign-bridge", replacementRequest) == WorkspaceCalendarWrite::Rejected);
  assert(workspaceCalendarRefreshRequest() == replacementRequest);
  assert(storePairedWorkspaceCalendar(R"({"status":"unavailable"})", "bridge-a", replacementRequest) ==
         WorkspaceCalendarWrite::Offline);
  assert(!workspaceCalendarRefreshPending() && calendar.offline && calendar.saved->rows[0] == "First note");
  assert(manualWorkspaceRefreshFailed());
  requestManualWorkspaceRefresh();
  assert(manualWorkspaceRefreshFailed());
  const auto pendingOnWake = workspaceCalendarRefreshRequest();
  loadWorkspaceCalendar();
  assert(workspaceCalendarRefreshRequest() == pendingOnWake);
  assert(storePairedWorkspaceCalendar(R"({"status":"denied"})", "bridge-a", pendingOnWake) ==
         WorkspaceCalendarWrite::Offline);
  loadWorkspaceCalendar();
  assert(!calendar.saved && !calendar.updated && manualWorkspaceRefreshFailed());
  assert(persistCalendar(body, "bridge-a"));
  loadWorkspaceCalendar();

  responseCode = HTTP_CODE_OK;
  responseBody = body;
  requestWorkspaceCalendarRefresh();
  duringGet = requestWorkspaceCalendarRefresh;
  assert(refreshWorkspaceCalendar() == WorkspaceCalendarWrite::Offline);
  assert(workspaceCalendarRefreshPending() && calendar.offline);
  duringGet = nullptr;
  assert(refreshWorkspaceCalendar() == WorkspaceCalendarWrite::Online);
  assert(requestHeader == "1" && !workspaceCalendarRefreshPending());

  // A dashboard receipt with a still-pending Workspace read is not full success.
  startManualHomeRefresh();
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackForRow(0)->result == HomeRefreshResult::WorkspaceOffline);

  // The Note checks the freshness of the saved data at the same clock used by
  // both Workspace views, even if the Bridge stamped the payload online.
  workspaceNow = 100240;
  startManualHomeRefresh();
  assert(storePairedWorkspaceCalendar(body, "bridge-a", workspaceCalendarRefreshRequest()) ==
         WorkspaceCalendarWrite::Offline);
  assert(snapshotStatus() == Status::Offline);
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackForRow(0)->result == HomeRefreshResult::WorkspaceOffline);
  workspaceNow = 99998;  // A fresh Bridge response can lead the Note clock by two seconds.
  startManualHomeRefresh();
  assert(storePairedWorkspaceCalendar(body, "bridge-a", workspaceCalendarRefreshRequest()) ==
         WorkspaceCalendarWrite::Online);
  assert(snapshotStatus() == Status::Online);
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackForRow(0)->result == HomeRefreshResult::Full);
  loadWorkspaceCalendar();  // A successful time may persist, but both views are now cached.
  assert(snapshotStatus() == Status::Offline);
  const auto* afterWake = manualHomeFeedbackForRow(0);
  assert(afterWake->result == HomeRefreshResult::WorkspaceOffline);
  assert(std::string(afterWake->localTime) == "11:16");
  workspaceNow = 100010;

  // A current request can return an older provider cache. It must not roll
  // back a newer paired Agenda and Saved items, even across another wake.
  const std::string older = R"({"status":"offline","updated":99500,"rows":[],"saved":{"title":"Old","truncated":false,"rows":[]}})";
  requestManualWorkspaceRefresh();
  assert(storePairedWorkspaceCalendar(older, "bridge-a", workspaceCalendarRefreshRequest()) ==
         WorkspaceCalendarWrite::Offline);
  assert(manualWorkspaceRefreshFailed() && !workspaceCalendarRefreshPending());
  assert(calendar.updated == 100000 && calendar.offline && calendar.rows.size() == 1);
  loadWorkspaceCalendar();
  assert(calendar.saved && calendar.saved->rows.size() == 1 && calendar.saved->rows[0] == "First note");
  responseBody = R"({"status":"online","updated":100500,"rows":[]})";
  requestWorkspaceCalendarRefresh();
  assert(refreshWorkspaceCalendar() == WorkspaceCalendarWrite::Offline);
  loadWorkspaceCalendar();
  assert(calendar.updated == 100000 && calendar.rows.size() == 1);
  workspaceNow = 186400;
  assert(snapshotStatus() == Status::Unavailable);
  workspaceNow = 100010;

  const std::string calendarOnly = R"({"status":"online","updated":100000,"truncated":false,"rows":[]})";
  startManualHomeRefresh();
  assert(storePairedWorkspaceCalendar(calendarOnly, "bridge-a", workspaceCalendarRefreshRequest()) ==
         WorkspaceCalendarWrite::Offline);
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackForRow(0)->result == HomeRefreshResult::WorkspaceOffline);

  // An unconfigured Bridge can still refresh the ordinary Home dashboard.
  SD_MMC.remove(cachePath);
  loadWorkspaceCalendar();
  startManualHomeRefresh();
  assert(storePairedWorkspaceCalendar(R"({"status":"unsupported"})", "bridge-a",
                                     workspaceCalendarRefreshRequest()) == WorkspaceCalendarWrite::Unsupported);
  assert(completeManualHomeRefresh(manualHomeRefreshRequest(), HomeRefreshResult::Full));
  assert(manualHomeFeedbackForRow(0)->result == HomeRefreshResult::Full);

  assert(persistCalendar(body, "bridge-a"));
  loadWorkspaceCalendar();
  SD_MMC.writable = false;
  assert(!persistCalendar("broken replacement", "bridge-a"));
  loadWorkspaceCalendar();
  assert(calendar.saved && calendar.saved->rows[0] == "First note");
  SD_MMC.writable = true;
  assert(SD_MMC.rename(cachePath, (std::string(cachePath) + ".bak").c_str()));
  loadWorkspaceCalendar(); // Recover interrupted atomic commit.
  assert(calendar.rows.size() == 1);
  paired = false;
  loadWorkspaceCalendar();
  assert(calendar.updated == 0 && !calendar.saved);
  paired = true;
  assert(persistCalendar(body, "other-bridge"));
  loadWorkspaceCalendar();
  assert(calendar.updated == 0);
  assert(persistCalendar("invalid JSON", "bridge-a"));
  loadWorkspaceCalendar();
  assert(calendar.updated == 0);
}
