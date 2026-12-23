#include "../pala_note/src/app/stage3_diagnostic_events.h"

#include <cassert>
#include <string>
#include <vector>

void checkButtonPlayback() {
  using stage3_diagnostics::ButtonPlayback;
  ButtonPlayback sequence;
  assert(sequence.start("triple", 0xfffffff0u));
  assert(!sequence.start("triple", 0));
  assert(sequence.next(0xfffffff0u, false) == -1);
  assert(sequence.next(184u, false) == 1);
  assert(sequence.next(253u, false) == -1);
  assert(sequence.next(254u, false) == 0);
  assert(sequence.next(339u, false) == 1);
  assert(sequence.next(409u, false) == 0);
  assert(sequence.next(640u, false) == 1);
  assert(sequence.next(641u, false) == -1);
  assert(sequence.next(710u, false) == 0);
  assert(!sequence.active());

  assert(sequence.start("companion", 1000u));
  assert(sequence.next(1200u, false) == 3);
  assert(sequence.next(4800u, true) == 0);
  assert(sequence.next(44799u, true) == -1);
  assert(sequence.next(44800u, true) == 3);
  assert(sequence.next(48400u, false) == 0);
  assert(!sequence.active());

  assert(sequence.start("companion", 1000u));
  assert(sequence.next(1200u, false) == 3);
  assert(sequence.next(4800u, false) == 0);
  assert(sequence.next(44800u, false) == -1);
  assert(!sequence.active());

  // A test clip is a one-shot request. A foreground button sequence cannot
  // release REC while recording is blocking, so this is not a held level.
  assert(sequence.start("test-clip", 100));
  assert(sequence.next(299, false) == -1);
  assert(sequence.next(300, false) == 4);
  assert(!sequence.active());
  assert(sequence.next(301, false) == -1);
  assert(sequence.start("test-clip", 500));
  sequence.cancel();
  assert(sequence.next(700, false) == -1);
  assert(sequence.start("test-long", 100));
  assert(sequence.next(299, false) == -1);
  assert(sequence.next(300, false) == 5);
  assert(!sequence.active());
  assert(sequence.next(301, false) == -1);
  assert(sequence.start("test-long", 500));
  sequence.cancel();
  assert(sequence.next(700, false) == -1);
  assert(!sequence.start("unknown", 0));
  assert(sequence.start("recover", 2000));
  assert(sequence.next(2199, false) == -1);
  assert(sequence.next(2200, false) == 3);
  assert(sequence.next(18199, true) == -1);
  assert(sequence.next(18200, true) == 0);
  assert(!sequence.active());
}

void checkAskRecPlayback() {
  stage3_diagnostics::AskRecPlayback sequence(1000);
  assert(sequence.next(1199, false) == -1);
  assert(sequence.next(1200, false) == 2);
  assert(sequence.next(2199, false) == -1);
  assert(sequence.next(2200, false) == 0);
  assert(sequence.next(9000, false) == -1);
  assert(sequence.next(9001, true) == -1);
  assert(sequence.next(9500, true) == -1);
  assert(sequence.next(9501, true) == 1);
  assert(sequence.next(11500, true) == -1);
  assert(sequence.next(11501, true) == 0);
  assert(!sequence.active());

  stage3_diagnostics::AskRecPlayback timedOut(1000);
  assert(timedOut.next(1200, false) == 2);
  assert(timedOut.next(2200, false) == 0);
  assert(timedOut.next(122200, false) == -1);
  assert(!timedOut.active());
}

int main() {
  checkButtonPlayback();
  checkAskRecPlayback();
  stage3_diagnostics::Trace<3> trace;
  trace.push(0xfffffff0u, "upper-down", 0);
  trace.push(24, "upper-up", 0);
  trace.push(55, "triple", 3);
  trace.push(80, "wifi", 1);

  std::vector<std::string> names;
  std::vector<uint32_t> times, details;
  trace.visit([&](const stage3_diagnostics::Event& event) {
    names.emplace_back(event.name);
    times.push_back(event.at);
    details.push_back(event.detail);
  });

  assert((names == std::vector<std::string>{"upper-up", "triple", "wifi"}));
  assert((times == std::vector<uint32_t>{24, 55, 80}));
  assert((details == std::vector<uint32_t>{0, 3, 1}));
}
