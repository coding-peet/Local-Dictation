#pragma once

#include <atomic>
#include <cstdint>

namespace pala_ble {

// Cold-start floor for controller buffers and a contiguous task stack.
// PSRAM does not count towards this budget.
constexpr bool canStartController(uint32_t available, uint32_t largest) {
  return available >= 100 * 1024 && largest >= 12 * 1024;
}

// The loop owns start/stop requests. Bluedroid completes them and reports
// physical peers on another task, including connections rejected by the app.
class RadioHandoff {
 public:
  bool quiet() const {
    return !stopping_.load() && !advertising_.load() && peers_.load() == 0;
  }

  bool start() {
    if (!quiet()) return false;
    advertising_.store(true);
    return true;
  }
  void startFailed() { advertising_.store(false); }
  bool requestStop() {
    return advertising_.load() && !stopping_.exchange(true);
  }
  void stopComplete(bool success) {
    if (success) advertising_.store(false);
    stopping_.store(false);
  }

  void connected() {
    peers_.fetch_add(1);
    advertising_.store(false);  // A connection ends connectable advertising.
  }
  void disconnected(uint32_t remaining) { peers_.store(remaining); }

  template <class Clock, class Yield>
  bool waitForIdle(Clock now, Yield pause) const {
    const uint32_t start = now();
    while (!quiet()) {
      if (uint32_t(now() - start) >= 500) return false;
      pause();
    }
    return true;
  }

 private:
  std::atomic<bool> advertising_{false};
  std::atomic<bool> stopping_{false};
  std::atomic<uint32_t> peers_{0};
};

}  // namespace pala_ble
