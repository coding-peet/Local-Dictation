#define PALA_STAGE3 1
#define PALA_RECORDER_FIRST 1
#define PALA_BRIDGE_DISCOVERY 1
#define FIRMWARE_VERSION "2.0.0-stage3-rc6"

#include <ArduinoJson.h>
#include "battery.h"
#include "memory_telemetry.h"
#include "settings_errors.h"
#include <cassert>
#include <string>

struct String : std::string {
  using std::string::string;
  bool isEmpty() const { return empty(); }
};
enum class NoteConfigTransport { Usb, Bluetooth, Web };
constexpr int WIFI_AP = 1;
struct { int getMode() const { return 0; } } WiFi;
const char* csrf = "fixture";
struct { unsigned audio, organization; } counts{UINT32_MAX, UINT32_MAX};
auto syncQueueCounts() { return counts; }
bool syncQueueReady() { return true; }
BatteryReading readBattery() { return {4100, 100, true, 1}; }
MemoryTelemetry readMemoryTelemetry() { return {{100,100,100},{100,100,100}}; }
uint32_t recordingTotalMiB() { return UINT32_MAX; }
uint32_t recordingUsedMiB() { return UINT32_MAX; }
int palaWifiProfileCount() { return 5; }
int notePeerCount() { return 5; }
bool bluetoothEnrollmentAvailable() { return true; }
const char* palaNoteName() { return "123456789012345678901234"; }
const char* palaUiLanguage() { return "sk"; }
bool palaPrefersWeeklyCodexLimit() { return false; }
bool noteAccessConfigured() { return true; }
bool noteAccessPasswordRequired() { return true; }
const char* palaDisplayPages() { return "TECNM"; }
int palaIdleSleepMinutes() { return 99; }
int palaSyncTiming() { return 3; }
bool palaDisplayPagesWrap() { return false; }
bool palaWifiEnabled() { return true; }
bool palaPreferBluetooth() { return false; }
bool palaBluetoothEnabled() { return true; }
const char* palaBridgeAddress() { return "192.168.255.255:65535"; }
struct Peer { const char* id; };
Peer notePeerAt(int) { return {"fixture"}; }
void addPeer(JsonArray rows, int) { rows.add<JsonObject>()["id"] = "fixture"; }
void addWifi(JsonArray rows, int) { rows.add<JsonObject>()["ssid"] = "fixture"; }
void fillResult(JsonDocument& result, const note_error::Message*) { result["ok"] = false; }

#include "archive_settings_version.inc"

static JsonDocument serialized(NoteConfigTransport link, bool health) {
  JsonDocument request, result;
  request["pagedHealth"] = true;
  if (health) request["section"] = "health";
  result["ok"] = true;
  getSettings(request.as<JsonVariantConst>(), link, result);
  std::string wire;
  serializeJson(result, wire);
  assert(!result.overflowed());
  if (link == NoteConfigTransport::Bluetooth)
    assert(wire.size() + sizeof("PALA_CONFIG_V1 ") + 1 <= 496);
  JsonDocument reply;
  assert(!deserializeJson(reply, wire) && reply["ok"] == true);
  return reply;
}

int main() {
  const auto base = serialized(NoteConfigTransport::Bluetooth, false);
  assert(base["device"]["archiveVersion"].isNull() && base["pageCounts"]["health"] == 1);
  const auto health = serialized(NoteConfigTransport::Bluetooth, true);
  assert(health["health"]["archiveVersion"] == 2 && health["device"].isNull());
  assert(health["health"]["pendingAudio"] == UINT32_MAX && health["enableBlePairing"] == true);
  assert(serialized(NoteConfigTransport::Usb, false)["device"]["archiveVersion"] == 1);
  assert(serialized(NoteConfigTransport::Web, false)["device"]["archiveVersion"].isNull());
}
