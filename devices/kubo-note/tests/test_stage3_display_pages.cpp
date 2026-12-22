#define PALA_STAGE3 1
#define PALA_WORKSPACE_CALENDAR 1
#define PALA_RECORDER_FIRST 1
#define PALA_STAGE3_DIAGNOSTICS 0

#include "button_gesture.h"
#include "companion_controls.h"
#include <algorithm>
#include <optional>
#include "display_pages.h"
#include <cassert>
#include <string>

// Only display gestures run here. The monitor policy has separate host tests.
namespace app_recovery { struct SafeWindow {}; }
constexpr int kWorkspaceCalendarPage = -2;
constexpr int kWorkspaceSavedItemsPage = -3;
enum AppState { STATE_IDLE, STATE_AGENDA };
AppState state = STATE_IDLE;
std::string storedPages, activeDisplayPages;
int displayPageIndex = -1;
int agendaPage = 0;
char visiblePage = '?';
bool wrap = true;
int captures = 0;

struct Button {
  bool pressLatched = false, rawDown = false;
  unsigned lastDownAt = 0;
};
struct Gesture { bool upper; ButtonAction action; };
Button upperButton, lowerButton;
Gesture gesture{};
constexpr int BTN_REC = 1, BTN_PWR = 2;
constexpr unsigned COMPANION_HOLD_MS = 3000;
unsigned agendaShownAt = 0;
std::optional<uint32_t> companionGestureStartedAt;

std::string palaDisplayPages() { return storedPages; }
bool palaDisplayPagesWrap() { return wrap; }
void resetTodayAgenda() {}
void returnFromAgenda() { state = STATE_IDLE; }
void returnToReady() { state = STATE_IDLE; }
unsigned nowMs = 0, companionEntries = 0;
void enterCompanion() { ++companionEntries; }
void noInterrupts() {}
void interrupts() {}
void clearButtonHistory() {}
unsigned millis() { return nowMs; }
Gesture pollBufferedButtons(int, int) { return gesture; }
bool buttonInputPending(const Button&) { return false; }
bool liveButtonHold(const Button&, int) { return true; }
void resetActivity() {}
void captureMemory() { ++captures; }
int workspaceCalendarPages() { return 2; }
int workspaceSavedItemsPages() { return 2; }
int todayAgendaPageCount(bool) { assert(false); return 0; }

void showAgendaPage() {
  if (displayPageIndex == kWorkspaceCalendarPage) visiblePage = 'W';
  else if (displayPageIndex == kWorkspaceSavedItemsPage) visiblePage = 'S';
  else visiblePage = activeDisplayPages.at(displayPageIndex);
}

// Exercise the real Home and Agenda routing with simulated switch levels.
// Service calls below count requests without starting a radio or claiming work.
enum class SyncTiming { Manual };
enum class BacklogLink { Deferred };
struct { BacklogLink link = BacklogLink::Deferred; } backlogScreen;
bool idleInputArmed = true, replayPageTaps = false, backlogSyncActive = false;
unsigned bluetoothEntries = 0, manualSyncs = 0;
bool bothButtonsUp() { return !upperButton.rawDown && !lowerButton.rawDown; }
void soundSelect() {}
bool bluetoothEnrollmentAvailable() { return true; }
void stopBluetoothSync() {}
bool startBluetoothEnrollment() { ++bluetoothEntries; return true; }
void showError(const char*) { assert(false); }
void renderReadyHome() { assert(false); }
void takeLatchedPress(bool) {}
void playDailyBriefing() { assert(false); }
void playWeeklyBriefing() { assert(false); }
void enterAquarium() { assert(false); }
void askBrain() { assert(false); }
void beginRecordingSync(SyncTiming value) {
  assert(value == SyncTiming::Manual);
  ++manualSyncs;
}

#include "stage3_display_pages.inc"

void press(bool upper, ButtonAction action = ButtonAction::Single) {
  gesture = {upper, action};
  handleAgenda();
}

void checkDisplaySequence(const char* pages, const char* expected) {
  storedPages = pages;
  state = STATE_IDLE;
  agendaPage = 4;
  advanceDisplayPage(true);
  for (; *expected; ++expected) {
    assert(state == STATE_AGENDA && agendaPage == 0);
    assert(visiblePage == *expected && "Stage 3 must show enabled months before the Workspace agenda");
    if (expected[1]) press(true);
  }
}

void checkWorkspaceNavigation() {
  checkDisplaySequence(kDefaultDisplayPages, "CNW");
  press(true);
  assert(visiblePage == 'W' && agendaPage == 1);
  press(true);
  assert(visiblePage == 'S' && agendaPage == 0);
  press(true);
  assert(visiblePage == 'S' && agendaPage == 1);
  press(true);
  assert(state == STATE_IDLE);

  wrap = false;
  checkDisplaySequence(kDefaultDisplayPages, "CNW");
  press(true);
  press(true);
  press(true);
  press(true);
  assert(state == STATE_AGENDA && visiblePage == 'S' && agendaPage == 1);
  press(false);
  assert(state == STATE_IDLE);
}

void checkMonthExitAndRecording() {
  checkDisplaySequence(kDefaultDisplayPages, "C");
  press(true, ButtonAction::Hold);
  assert(captures == 1 && visiblePage == 'C');
  press(false);
  assert(state == STATE_IDLE);
}

void buttonsAt(unsigned at, bool upper, bool lower, bool poll = true) {
  nowMs = at;
  if (upper && !upperButton.rawDown) upperButton.lastDownAt = at;
  if (lower && !lowerButton.rawDown) lowerButton.lastDownAt = at;
  upperButton.rawDown = upper;
  lowerButton.rawDown = lower;
  if (!poll) return;
  if (state == STATE_IDLE) handleIdle();
  else handleAgenda();
}

bool checkCompanionHold() {
  checkDisplaySequence(kDefaultDisplayPages, "C");
  gesture = {};
  buttonsAt(100, true, true);
  buttonsAt(200, true, false);
  buttonsAt(3300, true, true);
  if (companionEntries) return false;
  buttonsAt(3400, false, false);

  // The ISR saw a complete release while the UI was busy.
  buttonsAt(4000, true, true);
  buttonsAt(4100, false, false, false);
  buttonsAt(7100, true, true);
  buttonsAt(10099, true, true);
  if (companionEntries) return false;
  buttonsAt(10100, true, true);
  if (companionEntries != 1) return false;
  buttonsAt(10200, false, false, false);

  // The other switch can also lift first. Exercise unsigned clock wrap.
  const unsigned start = UINT32_MAX - 100;
  buttonsAt(start, true, true);
  buttonsAt(start + 50, false, true);
  buttonsAt(start + 3200, true, true);
  buttonsAt(start + 6199, true, true);
  if (companionEntries != 1) return false;
  buttonsAt(start + 6200, true, true);
  buttonsAt(start + 6300, false, false, false);
  return companionEntries == 2;
}

void checkHomeRouting() {
  state = STATE_IDLE;
  gesture = {};
  companionEntries = 0;
  buttonsAt(0, true, true);
  buttonsAt(150, false, false);
  assert(bluetoothEntries == 1 && companionEntries == 0);

  buttonsAt(200, true, true);
  buttonsAt(300, false, true);
  buttonsAt(3400, true, true);
  buttonsAt(3500, true, false);
  buttonsAt(3550, false, false);
  assert(bluetoothEntries == 2 && companionEntries == 0);

  buttonsAt(4000, true, true);
  buttonsAt(6999, true, true);
  assert(companionEntries == 0);
  buttonsAt(7000, true, true);
  buttonsAt(7100, false, false, false);
  assert(bluetoothEntries == 2 && companionEntries == 1);

  for (const bool upper : {false, true}) {
    gesture = {upper, ButtonAction::Double};
    handleIdle();
  }
  assert(bluetoothEntries == 2 && companionEntries == 1 && manualSyncs == 0);

  ButtonGesture rec;
  for (unsigned at : {7200U, 7355U, 7510U}) {
    assert(rec.edge(true, at, 3) == ButtonAction::None);
    assert(rec.edge(false, at + 70, 3) == ButtonAction::None);
  }
  gesture = {true, rec.poll(7594, 3)};
  handleIdle();
  assert(manualSyncs == 1 && bluetoothEntries == 2 && companionEntries == 1);
  gesture = {};
}

int main() {
  assert(checkCompanionHold());
  checkHomeRouting();
  checkDisplaySequence("MENTc", "MNW");
  checkDisplaySequence("TEncm", "W");
  checkWorkspaceNavigation();
  checkMonthExitAndRecording();
}
