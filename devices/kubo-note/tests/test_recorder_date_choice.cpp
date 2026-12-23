#define NOMINMAX
#include <Windows.h>
#include <wincrypt.h>
#include <algorithm>
#include <string>
#include <utility>
#include "date_validation.h"
class String : public std::string {
 public:
  using std::string::string;
  String(std::string s) : std::string(std::move(s)) {}
  bool isEmpty() const { return empty(); }
  int toInt() const { return std::stoi(*this); }
  String substring(size_t first) const { return substr(first); }
  String substring(size_t first, size_t end) const { return substr(first, end-first); }
  int indexOf(char c, size_t first=0) const { auto i=find(c,first); return i==npos ? -1 : int(i); }
  bool startsWith(const String& prefix) const { return rfind(prefix,0)==0; }
  void replace(char a, char b) { std::replace(begin(),end(),a,b); }
  friend String operator+(const String& a,const String& b) {
    return static_cast<const std::string&>(a)+static_cast<const std::string&>(b);
  }
  friend String operator+(const String& a,const char* b) { return a+String(b); }
  friend String operator+(const char* a,const String& b) { return String(a)+b; }
};
#include "recorder_work.h"
#include <cassert>

// The host uses the Windows standard Base64 decoder for the production parser.
int mbedtls_base64_decode(unsigned char* out, size_t capacity, size_t* length,
                         const unsigned char* data, size_t size) {
  DWORD bytes = static_cast<DWORD>(capacity);
  const bool ok = CryptStringToBinaryA(reinterpret_cast<const char*>(data), static_cast<DWORD>(size),
                                      CRYPT_STRING_BASE64, out, &bytes, nullptr, nullptr);
  *length = bytes;
  return ok ? 0 : -1;
}

struct RecorderDateChoice { String plan, title, start, end; int minutes=-1; };
String stored;
String clockNow="2032-04-03 01:00";
String rtcUtcIso() { return "fixture"; }
String utcToLocalDeviceLabel(const String&) { return clockNow; }
int answer=-1, prompts=0, confirmations=0;
String confirmedStart;
bool elapseDuringPrompt=false;
bool writable=true;
bool recorderDeliveryPlan(int, const String& proposed, String& selected) {
  if (!proposed.isEmpty() && stored.isEmpty()) {
    if (!writable) return false;
    stored=proposed;
  }
  selected=stored;
  return true;
}
struct CalendarProposalTime { String start,end; };
int chooseCalendarEventDate(const String& title,const CalendarProposalTime& first,
                            const CalendarProposalTime& second, bool (*service)()) {
  if (service && !service()) return -1;
  assert(title=="Test agendy Kubo");
  assert(first.start=="2032-04-03T15:00" && second.start=="2032-04-04T15:00");
  ++prompts;
  return answer;
}
int confirmCalendarEvent(const String&,const CalendarProposalTime& option,int,bool (*service)()) {
  ++confirmations;
  confirmedStart=option.start;
  if (elapseDuringPrompt) clockNow="2032-04-04 15:00";
  return service && !service() ? -1 : answer;
}
bool selectRecorderCalendarDate(int,const RecorderDateChoice&,const RecorderDateChoice&,String&,
                                bool (*service)() = nullptr);
#include "recorder_date_choice_actual.inc"

int main() {
  RecorderDateChoice first,second,invalid;
  assert(decodeRecorderDateChoice("V2.QzEgMjAzMjA0MDMxNTAwIDE1IC0xIFRlc3QgYWdlbmR5IEt1Ym8 2032-04-03T15:00 2032-04-03T15:15",first));
  assert(decodeRecorderDateChoice("V2.QzEgMjAzMjA0MDQxNTAwIDE1IC0xIFRlc3QgYWdlbmR5IEt1Ym8 2032-04-04T15:00 2032-04-04T15:15",second));
  assert(first.title=="Test agendy Kubo");
  assert(!decodeRecorderDateChoice("V2.QzEgMjAzMjA0MDMxNTAwIDE1IC0xIFRlc3QgYWdlbmR5IEt1Ym8 2032-04-04T15:00 2032-04-04T15:15",invalid));
  assert(!decodeRecorderDateChoice("V2.@@@ 2032-04-03T15:00 2032-04-03T15:15",invalid));
  assert(!decodeRecorderDateChoice("V2.QzEgMjAzMjA0MDMxNTAwIDE1IC0xIFRlc3QgYWdlbmR5IEt1Ym8 2032-04-03T15:00 2032-04-03T14:00",invalid));
  String selected;
  assert(!selectRecorderCalendarDate(42,first,second,selected) && stored.isEmpty());
  for (int choice : {0,1}) {
    stored=""; answer=choice;
    assert(selectRecorderCalendarDate(42,first,second,selected));
    assert(selected==(choice==0 ? first.plan : second.plan));
    const int before=prompts;
    answer=-1;
    assert(selectRecorderCalendarDate(42,first,second,selected));
    assert(prompts==before); // A lost reply reuses the durable choice.
  }
  // A delayed response can lose one or both candidates before the screen opens.
  const int previousPrompts=prompts;
  stored=""; clockNow="2032-04-04 15:00"; answer=1;
  assert(!selectRecorderCalendarDate(42,first,second,selected) && stored.isEmpty());
  assert(prompts==previousPrompts && confirmations==0);
  clockNow="2032-04-03 15:00"; answer=0;
  assert(!selectRecorderCalendarDate(42,first,second,selected) && stored.isEmpty());
  assert(prompts==previousPrompts && confirmations==1 && confirmedStart==second.start);
  answer=1; elapseDuringPrompt=true;
  assert(!selectRecorderCalendarDate(42,first,second,selected) && stored.isEmpty());
  elapseDuringPrompt=false; clockNow="2032-04-03 16:00";
  assert(selectRecorderCalendarDate(42,first,second,selected));
  assert(stored==second.plan && prompts==previousPrompts && confirmations==3);
  stored=""; clockNow="2032-04-03 01:00"; answer=1;
  assert(!selectRecorderCalendarDate(42,first,second,selected, [] { return false; }));
  assert(stored.isEmpty());
  answer=0;
  assert(!selectRecorderCalendarDate(42,second,second,selected));
  assert(stored.isEmpty());
  answer=1;
  assert(selectRecorderCalendarDate(42,second,second,selected));
  assert(stored==second.plan);
  stored=""; writable=false; answer=1;
  assert(!selectRecorderCalendarDate(42,first,second,selected) && stored.isEmpty());
}
