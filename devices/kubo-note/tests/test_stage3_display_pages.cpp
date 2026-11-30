#define PALA_STAGE3 1
#define PALA_WORKSPACE_CALENDAR 1
#define PALA_RECORDER_FIRST 1
#define PALA_STAGE3_DIAGNOSTICS 0

#include "button_gesture.h"
#include "display_pages.h"
#include <cassert>
#include <string>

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

struct Button { bool pressLatched = false; };
struct Gesture { bool upper; ButtonAction action; };
Button upperButton, lowerButton;
Gesture gesture{};
constexpr int BTN_REC = 1, BTN_PWR = 2;
constexpr unsigned COMPANION_HOLD_MS = 1000;
unsigned agendaShownAt = 0, companionGestureStartedAt = 0;

std::string palaDisplayPages() { return storedPages; }
bool palaDisplayPagesWrap() { return wrap; }
void resetTodayAgenda() {}
void returnFromAgenda() { state = STATE_IDLE; }
void returnToReady() { state = STATE_IDLE; }
void enterCompanion() { assert(false); }
void clearLatchedPresses() {}
bool bothButtonsDown() { return false; }
bool bothButtonsUp() { return true; }
unsigned millis() { return 0; }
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

int main() {
  checkDisplaySequence("MENTc", "MNW");
  checkDisplaySequence("TEncm", "W");
  checkWorkspaceNavigation();
  checkMonthExitAndRecording();
}
