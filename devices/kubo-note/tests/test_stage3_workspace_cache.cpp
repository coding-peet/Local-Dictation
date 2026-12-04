#define PALA_STAGE3 1
// Exercises the production persistence, parser and wake loader extracted by
// prepare_stage3_archive_host.py, with a bounded in-memory SD implementation.
#include <ArduinoJson.h>
#include "workspace_view_data.h"
#include "storage_commit.h"
#include <atomic>
#include <cassert>
#include <map>
#include <memory>
#include <string>
#include <vector>

constexpr int maxBody = 32768;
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
  std::string url(const char*) { return "https://bridge"; }
  const Bridge& bridge() { return peer; }
};
int responseCode = HTTP_CODE_OK;
std::string responseBody;
struct HTTPClient {
  void setConnectTimeout(int) {}
  void setTimeout(int) {}
  bool begin(ProviderClient&, const std::string&) { return true; }
  void addHeader(const char*, const std::string&) {}
  int GET() { return responseCode; }
  int getSize() { return static_cast<int>(responseBody.size()); }
  std::string getString() { return responseBody; }
  void end() {}
};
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
  assert(calendar.saved);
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
