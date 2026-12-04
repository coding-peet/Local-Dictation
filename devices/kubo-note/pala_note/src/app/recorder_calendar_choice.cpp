#include "../../config.h"
#if PALA_RECORDER_FIRST
#include "recorder_calendar_choice.h"
#include "recorder_store.h"
#include "recorder_work.h"
#include "date_validation.h"
#include "ui.h"
#include "rtc.h"
#include "notes.h"
#include <utility>
#include <mbedtls/base64.h>

bool decodeRecorderDateChoice(const String& wire, RecorderDateChoice& result) {
  const int first = wire.indexOf(' '), second = wire.indexOf(' ', first + 1);
  if (first < 0 || second < 0) return false;
  RecorderDateChoice next;
  next.plan = wire.substring(0, first);
  next.start = wire.substring(first + 1, second);
  next.end = wire.substring(second + 1);
  if (!recorder_work::validPlan({next.plan.c_str(), next.plan.length()}) ||
      !next.plan.startsWith("V2.") || next.start.length() != 16 || next.end.length() != 16 ||
      !validUtcTimestamp((next.start + ":00Z").c_str()) ||
      !validUtcTimestamp((next.end + ":00Z").c_str()) || next.end <= next.start) return false;
  String encoded = next.plan.substring(3);
  encoded.replace('-', '+');
  encoded.replace('_', '/');
  while (encoded.length() % 4) encoded += '=';
  unsigned char bytes[91]{};
  size_t length = 0;
  if (mbedtls_base64_decode(bytes, 90, &length,
          reinterpret_cast<const unsigned char*>(encoded.c_str()), encoded.length()) || !length) return false;
  bytes[length] = 0;
  const String decoded(reinterpret_cast<const char*>(bytes));
  const String stamp = next.start.substring(0, 4) + next.start.substring(5, 7) +
      next.start.substring(8, 10) + next.start.substring(11, 13) + next.start.substring(14, 16);
  if (!decoded.startsWith("C1 " + stamp + " ")) return false;
  const int durationEnd = decoded.indexOf(' ', 16);
  const int leadEnd = decoded.indexOf(' ', durationEnd + 1);
  if (durationEnd < 0 || leadEnd < 0) return false;
  next.minutes = decoded.substring(durationEnd + 1, leadEnd).toInt();
  next.title = decoded.substring(leadEnd + 1);
  if (next.title.isEmpty()) return false;
  result = std::move(next);
  return true;
}

bool selectRecorderCalendarDate(int note, const RecorderDateChoice& first,
                                const RecorderDateChoice& second, String& selected,
                                bool (*serviceConnection)()) {
  if (!recorderDeliveryPlan(note, "", selected)) return false;
  if (!selected.isEmpty()) return selected == first.plan || selected == second.plan;
  if (first.title != second.title || (serviceConnection && !serviceConnection())) return false;
  int choice;
  if (first.plan == second.plan) {
    const int accepted = confirmCalendarEvent(first.title, {first.start, first.end},
                                              first.minutes, serviceConnection);
    choice = accepted == 1 ? 0 : -1;
  } else {
    choice = chooseCalendarEventDate(first.title, {first.start, first.end},
                                    {second.start, second.end}, serviceConnection);
  }
  if (choice < 0 || (serviceConnection && !serviceConnection())) return false;
  const RecorderDateChoice& chosen = choice == 0 ? first : second;
  String now = utcToLocalDeviceLabel(rtcUtcIso());
  if (now.length() != 16) return false;
  now[10] = 'T';
  if (chosen.start <= now) return false;
  return recorderDeliveryPlan(note, chosen.plan, selected) && selected == chosen.plan;
}
#endif
