#include "home_holidays.h"
#include "owner_trace.h"
#include "holiday_calendar.h"
#include "home_bridge_status.h"
#include "bridge_http_get.h"
#include "settings.h"

#if PALA_BRIDGE_DISCOVERY
#include <ArduinoJson.h>
#include <HTTPClient.h>
#endif

namespace {
HolidayCalendar calendar;
}

void loadHomeHolidays() {
  owner_trace::WorkScope ownerWork(owner_trace::Work::Holidays);
  const auto stored = palaSavedHolidays();
  parseHolidaySnapshot({stored.c_str(), stored.length()}, calendar);
}

bool homeHolidayFor(int year, int month, int day) {
  return calendar.contains(year, month, day);
}

bool homeHolidaysNeedRefresh(int currentYear) {
  return validCalendarDate(currentYear, 1, 1) && calendar.year != currentYear;
}

bool storeHomeHolidays(const String& snapshot, bool& changed) {
  HolidayCalendar candidate;
  if (!parseHolidaySnapshot({snapshot.c_str(), snapshot.length()}, candidate)) return false;
  changed = snapshot != palaSavedHolidays();
  if (changed && !palaStoreHolidays(snapshot)) return false;
  calendar = candidate;
  return true;
}

bool refreshHomeHolidays() {
#if PALA_BRIDGE_DISCOVERY
  ProviderClient client;
  client.setHandshakeTimeout(2);
  String payload;
  if (pairedBridgeGet(client, "/pala/holidays", {}, {HTTP_CODE_OK}, 2000, kHolidaySnapshotMaxBytes + 32, payload) != HTTP_CODE_OK ||
      !payload.length()) return false;
  JsonDocument document;
  if (deserializeJson(document, payload) || !document["holidays"].is<const char*>()) return false;
  bool changed = false;
  if (!storeHomeHolidays(document["holidays"].as<String>(), changed)) return false;
  homeBridgeStatus.verified(HomeBridgeLink::Wifi);
  return changed;
#else
  return false;
#endif
}
