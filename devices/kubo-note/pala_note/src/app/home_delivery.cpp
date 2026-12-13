#include "workspace_calendar.h"
#include "../../config.h"
#include "home_delivery.h"
#include "owner_trace.h"
#include <esp_attr.h>
#include "notes.h"
#if PALA_STAGE3
#include "recorder_store.h"
#endif
#include "home_delivery_refresh.h"
#include "home_bridge_status.h"
#include "bridge_client.h"
#include "home_almanac.h"
#include "settings.h"
#include <string>

#if PALA_BRIDGE_DISCOVERY
#include <ArduinoJson.h>
#include "bridge_http_get.h"
#endif

namespace {
HomeDeliveryRefresh refreshSchedule;
bool snapshotWriteFailed = false;
String manualRamSnapshot;

String homeSnapshotPayload() {
  return manualRamSnapshot.length() ? manualRamSnapshot : palaStoredDeliveryCounts();
}
// Only the last completed gesture and its sequence survive ESP32 deep sleep.
struct RetainedManualHome {
  uint32_t generation;
  bool hasResult;
#if PALA_WORKSPACE_CALENDAR
  bool workspaceRefreshed;
#endif
  ManualHomeFeedback feedback;
};
RTC_DATA_ATTR RetainedManualHome lastManual{};

uint32_t manualPending = 0;
bool deliveredDuringManual = false;
bool homeResultChanged = false;
int lastPaintedWaiting = -1;
#if PALA_WORKSPACE_CALENDAR
bool lastPaintedWorkspaceOffline = false;

bool retainedWorkspaceOffline() {
  return lastManual.hasResult && lastManual.workspaceRefreshed && !workspaceCalendarFresh();
}
#endif

bool parseCounts(const String& payload, char (&day)[11], unsigned& delivered, unsigned& waiting) {
  int consumed = 0;
  return payload.length() <= 30 &&
         sscanf(payload.c_str(), "%10[0-9-],%9u,%9u%n", day, &delivered, &waiting, &consumed) == 3 &&
         static_cast<size_t>(consumed) == payload.length() && validForecastDate(day) &&
         delivered <= 999999999 && waiting <= 999999999;
}
}

void startManualHomeRefresh() {
  if (++lastManual.generation == 0) ++lastManual.generation;
  manualPending = lastManual.generation;
#if PALA_WORKSPACE_CALENDAR
  requestManualWorkspaceRefresh();
#endif
  deliveredDuringManual = false;
}

uint32_t manualHomeRefreshRequest() { return manualPending; }

bool completeManualHomeRefresh(uint32_t request, HomeRefreshResult result) {
  if (!request || request != manualPending) return false;
  manualPending = 0;
#if PALA_WORKSPACE_CALENDAR
  if (result != HomeRefreshResult::Error && manualWorkspaceRefreshFailed())
    result = HomeRefreshResult::WorkspaceOffline;
#endif
  if (!deliveredDuringManual) {
    ManualHomeFeedback feedback{result, {}};
    const String local = utcToLocalDeviceLabel(currentUtcIso());
    if (local.length() == 16) memcpy(feedback.localTime, local.c_str() + 11, 5);
    lastManual.feedback = feedback;
#if PALA_WORKSPACE_CALENDAR
    lastManual.workspaceRefreshed = result != HomeRefreshResult::Error &&
                                     result != HomeRefreshResult::WorkspaceOffline && workspaceCalendarFresh();
#endif
    lastManual.hasResult = true;
  }
  homeResultChanged = true;
  return true;
}

void manualHomeDeliveryCommitted() {
  // Invoked only for a newly committed receipt, including one in the same minute.
  if (manualPending) deliveredDuringManual = true;
  lastManual.hasResult = false;
  homeResultChanged = true;
}

const ManualHomeFeedback* manualHomeFeedbackForRow(int waiting) {
  lastPaintedWaiting = waiting;
  homeResultChanged = false;
#if PALA_WORKSPACE_CALENDAR
  lastPaintedWorkspaceOffline = waiting == 0 && retainedWorkspaceOffline();
  if (lastPaintedWorkspaceOffline) {
    // Preserve the last gesture and its time, but match the two cached views
    // after a wake or after the data grows stale.
    static ManualHomeFeedback cachedFeedback;
    cachedFeedback = lastManual.feedback;
    cachedFeedback.result = HomeRefreshResult::WorkspaceOffline;
    return &cachedFeedback;
  }
#endif
  return waiting == 0 && lastManual.hasResult ? &lastManual.feedback : nullptr;
}

bool manualHomeFeedbackNeedsRedraw() {
#if PALA_STAGE3
  if (lastPaintedWaiting != recorderAwaitingFilingCount()) return true;
#endif
#if PALA_WORKSPACE_CALENDAR
  if (lastPaintedWaiting == 0 && lastPaintedWorkspaceOffline != retainedWorkspaceOffline()) return true;
#endif
  return homeResultChanged;
}

HomeDeliveryCounts homeDeliveryCounts() {
  HomeDeliveryCounts counts;
  const String stored = homeSnapshotPayload();
  if (parseHomeDashboard({stored.c_str(), stored.length()}, counts)) {
    if (snapshotWriteFailed) {
      counts.generalOpen = -1;
      counts.lastDelivery[0] = '\0';
    }
    return counts;
  }
  char day[11]{};
  unsigned delivered = 0, waiting = 0;
  if (parseCounts(stored, day, delivered, waiting)) counts.waiting = waiting;
  return counts;
}

void invalidateRecorderHomeDelivery() {
  refreshSchedule.invalidate();
  // The next paired read supplies the verified list count and local time.
  // Preserve independent fields, including both Codex allowance windows.
  const String stored = homeSnapshotPayload();
  std::string payload(stored.c_str(), stored.length());
  HomeDeliveryCounts counts;
  if (!parseHomeDashboard(payload, counts) || (counts.generalOpen < 0 && !counts.lastDelivery[0])) return;
  const auto openEnd = payload.find(',', 3);
  const auto timeStart = payload.find(',', openEnd + 1) + 1;
  payload.replace(timeStart, payload.find(',', timeStart) - timeStart, "-");
  payload.replace(3, openEnd - 3, "-1");
  snapshotWriteFailed = !palaStoreDeliveryCounts(payload.c_str());
  manualRamSnapshot = "";
}

void restoreHomeDeliveryRefresh() {
  owner_trace::WorkScope ownerWork(owner_trace::Work::Delivery);
  const int waiting = homeDeliveryCounts().waiting;
  if (waiting > 0) refreshSchedule.received(millis(), waiting);
}

static bool storeHomeSnapshot(const String& payload, bool& changed, bool manual) {
  char day[11]{};
  unsigned delivered = 0, waiting = 0;
  HomeDeliveryCounts dashboard;
  const bool dashboardFormat = parseHomeDashboard({payload.c_str(), payload.length()}, dashboard);
  if (dashboardFormat) waiting = dashboard.waiting;
  else if (!parseCounts(payload, day, delivered, waiting)) return false;
  const String stored = homeSnapshotPayload();
  changed = payload != stored;
  HomeDeliveryCounts previous;
  if (changed && dashboardFormat && parseHomeDashboard({stored.c_str(), stored.length()}, previous)) {
    const auto now = time(nullptr);
    const bool weekly = palaPrefersWeeklyCodexLimit();
    changed = dashboard.generalOpen != previous.generalOpen || dashboard.waiting != previous.waiting ||
              strcmp(dashboard.lastDelivery, previous.lastDelivery) != 0 ||
              dashboard.codexAt(now, weekly) != previous.codexAt(now, weekly);
  }
  if (palaStoreDeliveryCounts(payload)) {
    manualRamSnapshot = "";
  } else if (manual) {
    // A valid reply remains available while awake if the local settings write fails.
    manualRamSnapshot = payload;
  } else {
    return false;
  }
  changed |= snapshotWriteFailed;
  snapshotWriteFailed = false;
  refreshSchedule.received(millis(), waiting);
  return true;
}

bool storeHomeDelivery(const String& payload, bool& changed) {
  return storeHomeSnapshot(payload, changed, false);
}

static std::size_t usageSeparator(const std::string& dashboard) {
  const auto openEnd = dashboard.find(',', 3);
  const auto waitingEnd = dashboard.find(',', openEnd + 1);
  return dashboard.find(',', waitingEnd + 1);
}

bool storeManualHomeDelivery(const String& payload, bool& changed) {
  const String stored = homeSnapshotPayload();
  const std::string previous(stored.c_str(), stored.length());
  const std::string incoming(payload.c_str(), payload.length());
  HomeDeliveryCounts update, existing;
  const bool hasExisting = parseHomeDashboard(previous, existing);
  if (!parseHomeDashboard(incoming, update)) {
    // A legacy Bridge can return just date and queue counters.
    char day[11]{};
    unsigned delivered = 0, waiting = 0;
    if (!parseCounts(payload, day, delivered, waiting)) return false;
    if (!hasExisting) return storeHomeSnapshot(payload, changed, true);
    changed = false;
    return true;
  }

  // The Bridge omits fields it could not reread. Keep the Note's last sample,
  // including its original allowance expiry and the preceding delivery time.
  if (hasExisting && !snapshotWriteFailed) {
    if (update.generalOpen < 0) update.generalOpen = existing.generalOpen;
    if (!update.lastDelivery[0]) memcpy(update.lastDelivery, existing.lastDelivery, sizeof(update.lastDelivery));
  }
  const std::string& usage = incoming.compare(0, 3, "h2,") == 0 && hasExisting ? previous : incoming;
  const auto separator = usageSeparator(usage);
  const std::string merged = usage.substr(0, 3) + std::to_string(update.generalOpen) + "," +
      std::to_string(update.waiting) + "," + (update.lastDelivery[0] ? update.lastDelivery : "-") +
      (separator == std::string::npos ? "" : usage.substr(separator));
  return storeHomeSnapshot(merged.c_str(), changed, true);
}

void homeDeliveryRefreshAttempted(uint32_t now) {
  refreshSchedule.attempted(now);
}

bool homeDeliveryNeedsRefresh(uint32_t now) {
  return refreshSchedule.needsRoutineRefresh(now);
}

bool homeDeliveryNeedsFollowup(uint32_t now) {
  return refreshSchedule.needsFollowup(now);
}

bool homeDeliveryNeedsBluetoothFollowup(uint32_t now) {
  return refreshSchedule.needsBluetoothFollowup(now);
}

void homeDeliveryBluetoothAttempted(uint32_t now) {
  refreshSchedule.bluetoothAttempted(now);
}

bool homeDeliveryKeepingBluetoothAwake(uint32_t now) {
  return refreshSchedule.keepAwakeForBluetooth(now);
}

void refreshHomeDeliveryAfterSubmission() {
  // The Bridge stages the Google write before replying. Confirmation can follow later.
  refreshSchedule.submitted(millis());
  refreshHomeDelivery();
}

bool refreshHomeDelivery(bool manual, HomeRefreshResult* result) {
  if (result) *result = HomeRefreshResult::Error;
#if PALA_BRIDGE_DISCOVERY
  const uint32_t request = manual ? manualHomeRefreshRequest() : 0;
  ProviderClient client;
  client.setHandshakeTimeout(2);
  String payload;
  const auto get = [&](const char* path) {
    return pairedBridgeGet(client, path, {{"X-Pala-Home", manual ? "1" : ""},
                                         {"X-Pala-Refresh", manual ? "2" : ""}}, {200},
                           manual ? 5500 : 2000, manual ? 144 : 96, payload);
  };
  int status = get("/pala/home?v=4");
  if (status == 403 || status == 404) status = get("/pala/home?v=3");
  if (status == 403 || status == 404) status = get("/pala/home");
  if (status == 403 || status == 404) status = get("/pala/delivery");
  if (status != 200 || !payload.length() || (manual && request != manualHomeRefreshRequest())) return false;
  JsonDocument document;
  if (deserializeJson(document, payload) || !document["counts"].is<const char*>()) return false;
  bool changed = false;
  const char* counts = document["counts"].as<const char*>();
  const bool accepted = manual ? storeManualHomeDelivery(counts, changed) : storeHomeDelivery(counts, changed);
  if (!accepted) return false;
  if (manual && result) *result = HomeRefreshResult::Full;
  homeBridgeStatus.verified(HomeBridgeLink::Wifi);
  return changed;
#else
  return false;
#endif
}
