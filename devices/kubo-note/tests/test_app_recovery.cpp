#include "app_recovery_policy.h"
#include "record_priority.h"
#include <cassert>
#include <cstdint>
#include <initializer_list>

using app_recovery::Reason;
using app_recovery::detail::Mode;
using app_recovery::detail::Policy;

namespace {
struct Fixture {
  Policy policy;
  uint32_t now;
  explicit Fixture(bool automatic = true, uint32_t start = 1000) : policy(automatic), now(start) {
    assert(tick(0) == Reason::None);
  }
  Reason tick(int buttons, uint32_t delay = 50) {
    now += delay;
    return policy.sample(now, buttons & 1, buttons & 2);
  }
  void quiet(int buttons, unsigned samples) {
    for (unsigned i = 0; i < samples; ++i) assert(tick(buttons) == Reason::None);
  }
  Mode open(bool protect = false) {
    Mode previous;
    assert(policy.enter(now, protect, previous));
    return previous;
  }
  void close(Mode previous) { assert(policy.leave(now, previous)); }
};
}

int main() {
  // Neither a held boot key, a single REC hold nor the ordinary 3 s chord reboots.
  Policy boot(true);
  for (unsigned i = 0; i < 400; ++i) assert(boot.sample(i * 50, true, true) == Reason::None);
  assert(boot.sample(20000, false, false) == Reason::None);
  assert(boot.checkpoint(20200) == Reason::None);
  for (int key : {1, 2, 3}) {
    Fixture f;
    f.open();
    f.quiet(key, key == 3 ? 299 : 400);
    f.quiet(0, 7);
  }

  // Crossing millis() rollover, release one key first, and debounce both up.
  Fixture held(true, UINT32_MAX - 10000);
  held.open();
  held.quiet(3, 301);
  held.quiet(1, 5);
  held.quiet(0, 3);
  assert(held.tick(0) == Reason::Buttons);
  Mode previous;
  assert(!held.policy.enter(held.now, true, previous));  // Restart owns the foreground.
  assert(!held.policy.leave(held.now, Mode::Closed));
  held.policy.cancel(held.now);  // A failed recorder reservation must undo the interlock.
  assert(held.policy.enter(held.now, true, previous));
  assert(previous == Mode::Safe);
  held.close(previous);
  held.quiet(0, 8);
  assert(held.policy.checkpoint(held.now) == Reason::None);

  // An unsampled interval is not evidence that both switches stayed down.
  Fixture lost;
  lost.open();
  lost.quiet(3, 260);
  assert(lost.tick(3, 4000) == Reason::None);
  lost.quiet(0, 5);

  // The 3 s Companion transition may change the scope while the chord stays held.
  Fixture idle;
  idle.quiet(3, 61);
  const auto prior = idle.open();
  idle.quiet(3, 50);
  idle.close(prior);
  idle.quiet(3, 200);
  idle.quiet(0, 4);
  assert(idle.policy.checkpoint(idle.now) == Reason::Buttons);
  Fixture stale;
  stale.quiet(3, 301);
  stale.quiet(0, 4);
  assert(stale.policy.checkpoint(stale.now + 2100) == Reason::None);

  // Sporadic settings polls must not lose a deliberate long press. Releasing
  // during an active write, however, must never schedule a delayed restart.
  Fixture polls;
  polls.open();
  for (int i = 0; i < 30; ++i) {
    polls.quiet(3, 9);
    const auto outer = polls.open(true);
    polls.quiet(3, 1);
    polls.close(outer);
  }
  polls.quiet(3, 3);
  polls.quiet(0, 3);
  assert(polls.tick(0) == Reason::Buttons);
  Fixture write;
  write.open();
  write.quiet(3, 310);
  const auto readonly = write.open(true);
  write.quiet(0, 1);
  write.close(readonly);
  write.quiet(0, 50);
  assert(write.policy.checkpoint(write.now) == Reason::None);

  // If another job obtains the recorder after button-up, drop the old request.
  Fixture queued;
  queued.quiet(3, 301);
  queued.quiet(0, 4);
  const auto closed = queued.open(true);
  queued.close(closed);
  assert(queued.policy.checkpoint(queued.now) == Reason::None);

  // Do not count a much later single-key release as a completed chord.
  Fixture separate;
  separate.open();
  separate.quiet(3, 301);
  separate.quiet(2, 60);
  separate.quiet(0, 5);

  // Protected windows override nested safe callbacks, including progress hooks.
  Fixture busy;
  busy.open();
  const auto outer = busy.open(true);
  const auto inner = busy.open();
  busy.quiet(3, 350);
  busy.quiet(0, 2100);
  assert(busy.policy.checkpoint(busy.now) == Reason::None);
  busy.close(inner);
  busy.close(outer);
  assert(busy.policy.checkpoint(busy.now) == Reason::None);
  busy.quiet(0, 1799);
  assert(busy.tick(0) == Reason::Stalled);
  rec_priority::Gate recorder;
  recorder.arm();
  assert(recorder.claimWorker());
  assert(!recorder.claimForeground());
  busy.policy.cancel(busy.now);
  busy.quiet(0, 3);

  // Active transfer progress renews the deadline. A protected operation receives
  // a fresh budget on exit, even if it took longer than the watchdog period.
  Fixture work(true, UINT32_MAX - 50000);
  work.open();
  work.quiet(0, 1799);
  assert(work.policy.checkpoint(work.now) == Reason::None);
  work.quiet(0, 1799);
  const auto resume = work.open(true);
  work.quiet(0, 1900);
  work.close(resume);
  work.quiet(0, 1799);
  assert(work.tick(0) == Reason::Stalled);

  // No timeout outside explicitly safe regions. No reboot with BOOT still low.
  Fixture offline;
  offline.quiet(0, 2400);
  offline.open();
  offline.quiet(1, 2000);
  offline.quiet(0, 3);
  assert(offline.tick(0) == Reason::Stalled);

  // A watchdog-triggered boot still accepts a deliberate recovery gesture.
  Fixture retry(false);
  retry.open();
  retry.quiet(0, 3600);
  retry.quiet(3, 301);
  retry.quiet(0, 3);
  assert(retry.tick(0) == Reason::Buttons);
}
