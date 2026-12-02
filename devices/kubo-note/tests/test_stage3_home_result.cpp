#include "stage3_archive_host.h"
#include "home_refresh_result.h"
#include <cassert>

constexpr bool PALA_RECORDER_FIRST = true;
enum class Link { Usb, Bluetooth };
Link owner = Link::Usb;
String replyText, sessionPeer = "paired-a", manualDashboard;
uint32_t pending = 17;
bool homeChanged = false, writable = true;
HomeRefreshResult outcome = HomeRefreshResult::Error;
int savedEvents = 0;

void reply(const String& value) { replyText = value; }
const char* journalLink() { return "usb"; }
namespace delivery_journal {
void record(int, const char*, const char*, const char*) { ++savedEvents; }
}
uint32_t manualHomeRefreshRequest() { return pending; }
bool completeManualHomeRefresh(uint32_t id, HomeRefreshResult result) {
  if (!id || id != pending) return false;
  pending = 0;
  outcome = result;
  return true;
}
bool storeHomeDelivery(const String&, bool& changed) { changed = true; return writable; }
bool storeManualHomeDelivery(const String& value, bool& changed) {
  if (!writable) return false;
  manualDashboard = value;
  changed = false;
  return true;
}
// The transport tests exercise real HMAC. Give each role its own fixed-width fixture proof.
String proof(String role) { role.resize(64, '.'); return role; }

#include "stage3_home_result.inc"

void report(const String& value) { reportHomeResult(value, proof("home-result " + value)); }

int main() {
  const String dashboard = "h2,17,0,-";
  const auto store = [](const String& value) { return storeDeliveryCounts(value, proof("delivery " + value)); };
  const auto save = [&] { return store(dashboard); };
  reportHomeRequest();
  assert(replyText == "HOME 17");
  report("17,full");
  assert(pending == 17 && replyText == "ERROR DELIVERY");
  writable = false;
  assert(!save());
  report("17,partial");
  assert(pending == 17 && replyText == "ERROR DELIVERY");

  writable = true;
  assert(save());
  reportHomeResult("17,full", proof("home-result 17,partial"));
  assert(pending == 17 && replyText == "ERROR AUTH");
  sessionPeer = "paired-b";
  report("17,full");
  assert(pending == 17 && replyText == "ERROR DELIVERY");
  sessionPeer = "paired-a";
  for (const String value : {"0,full", "16,full", "017,full", "4294967296,full", "17,unknown",
                             "17,partial,full", "17error", "17,"}) {
    report(value);
    assert(replyText == "ERROR DELIVERY" && pending == 17 && !savedEvents);
  }
  report("17,full");
  assert(pending == 0 && savedEvents == 1 && outcome == HomeRefreshResult::Full && homeChanged);
  assert(replyText == "HOME-RESULT-SAVED 17,full " + proof("home-result-saved 17,full"));
  report("17,full");
  assert(replyText == "ERROR DELIVERY" && savedEvents == 1);

  pending = 18;
  reportHomeRequest();
  assert(save());
  pending = 19;
  report("19,full");
  assert(pending == 19 && replyText == "ERROR DELIVERY");
  reportHomeRequest();
  assert(save());
  report("19,partial");
  assert(!pending && outcome == HomeRefreshResult::Full && savedEvents == 2);
  pending = 20;
  reportHomeRequest();
  assert(store("2026-12-02,2,0"));
  report("20,partial");
  assert(pending == 20 && replyText == "ERROR DELIVERY");
  report("20,error");
  assert(!pending && outcome == HomeRefreshResult::Error && savedEvents == 2);

  pending = 21;
  reportHomeRequest();
  assert(save());
  report("21,error");
  assert(!pending && outcome == HomeRefreshResult::Full && savedEvents == 3);
  assert(manualDashboard == dashboard);

  pending = 22;
  reportHomeRequest();
  assert(save());
  report("22,failed");
  assert(!pending && outcome == HomeRefreshResult::Error && savedEvents == 3);

  pending = 23;
  manualDashboard = "";
  reportHomeRequest();
  const String manual = "m,23,h2,-1,0,-";
  assert(!storeDeliveryCounts(manual, proof("delivery m,22,h2,-1,0,-")));
  assert(replyText == "ERROR AUTH" && manualDashboard.isEmpty());
  assert(!store("m,22,h2,-1,0,-"));
  assert(replyText == "ERROR BUSY" && manualDashboard.isEmpty());
  assert(!store("m,023,h2,-1,0,-"));
  assert(replyText == "ERROR SAVE" && manualDashboard.isEmpty());
  assert(!store("m,23,h3,-1,0,-,8,1795000900"));
  assert(replyText == "ERROR SAVE" && manualDashboard.isEmpty());
  owner = Link::Bluetooth;
  assert(!store(manual) && replyText == "ERROR BUSY" && manualDashboard.isEmpty());
  owner = Link::Usb;
  writable = false;
  assert(!store(manual) && replyText == "ERROR SAVE");
  report("23,full");
  assert(replyText == "ERROR DELIVERY" && pending == 23);
  writable = true;
  assert(store(manual));
  assert(manualDashboard == "h2,-1,0,-");
  assert(replyText == "DELIVERY-SAVED " + manual + " " + proof("delivery-saved " + manual));
  reportLegacyHomeSaved("23", "");
  assert(replyText == "ERROR COMMAND" && pending == 23);
  report("23,full");
  assert(!pending && outcome == HomeRefreshResult::Full && savedEvents == 4);
  assert(!store(manual) && replyText == "ERROR BUSY");

  pending = 24;
  assert(save());  // Routine dashboard delivered before the watcher reads HOME-REQUEST.
  reportHomeRequest();
  reportLegacyHomeSaved("24", "");
  assert(replyText == "OK" && !pending && outcome == HomeRefreshResult::Error && savedEvents == 4);

  pending = 25;
  reportHomeRequest();
  assert(save());
  reportLegacyHomeSaved("25", "");
  assert(replyText == "OK" && !pending && outcome == HomeRefreshResult::Full && savedEvents == 5);

  pending = 987654321;
  reportHomeRequest();
  const String fullDashboard = "h4,999999999,999999999,19:32,1795000900,100,1795000900,100,1795000900";
  const String longReply = "m,987654321," + fullDashboard;
  assert(longReply.size() > 72);
  assert(!store(fullDashboard + "1234") && replyText == "ERROR DELIVERY");
  assert(store(longReply) && manualDashboard == fullDashboard);
  report("987654321,failed");
  assert(!pending && outcome == HomeRefreshResult::Error && savedEvents == 5);
}
