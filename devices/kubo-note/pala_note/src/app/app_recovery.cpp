#include "app_recovery.h"

#if PALA_STAGE3
#include <Arduino.h>
#include <esp_attr.h>
#include <esp_system.h>
#include "note_button.h"
#include "record.h"

namespace app_recovery {
namespace {
constexpr uint32_t buttonsCookie = 0x52434231;
constexpr uint32_t stalledCookie = 0x52435331;
RTC_NOINIT_ATTR uint32_t cookie;
Reason previousReason = Reason::None;

detail::Policy policy(false);
portMUX_TYPE mutex = portMUX_INITIALIZER_UNLOCKED;

// Never call the recorder, drivers, logger or restart code with this lock
// held. The foreground and the monitor run on different cores.
struct Lock {
  Lock() { portENTER_CRITICAL(&mutex); }
  ~Lock() { portEXIT_CRITICAL(&mutex); }
};

void recover(Reason reason) {
  if (reason == Reason::None) return;
  // Recheck the live switches before the final, nonblocking ownership claim.
  // There is no serial flush here: an unavailable USB host must not block it.
  if (noteButtonDown(BTN_REC) || noteButtonDown(BTN_PWR) || !claimRecorderForRecovery()) {
    Lock guard;
    policy.cancel(millis());
    return;
  }
  cookie = reason == Reason::Buttons ? buttonsCookie : stalledCookie;
  esp_restart();
}

void monitor(void*) {
  for (;;) {
    const bool upper = noteButtonDown(BTN_REC);
    const bool lower = noteButtonDown(BTN_PWR);
    Reason reason;
    {
      Lock guard;
      reason = policy.sample(millis(), upper, lower);
    }
    recover(reason);
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}
}  // namespace

bool begin() {
  if (esp_reset_reason() == ESP_RST_SW) {
    if (cookie == buttonsCookie) previousReason = Reason::Buttons;
    if (cookie == stalledCookie) previousReason = Reason::Stalled;
  }
  cookie = 0;
  // Allow one automatic retry. A repeated stall on the next boot must
  // wait for manual recovery or a subsequent normal boot.
  policy = detail::Policy(previousReason != Reason::Stalled);
  return xTaskCreatePinnedToCore(monitor, "app-recovery", 3072, nullptr, 2, nullptr, 0) == pdPASS;
}

Reason lastReason() { return previousReason; }

void checkpoint() {
  Reason reason;
  {
    Lock guard;
    reason = policy.checkpoint(millis());
  }
  recover(reason);
}

namespace detail {
Window::Window(bool protect) {
  for (;;) {
    {
      Lock guard;
      if (policy.enter(millis(), protect, previous_)) return;
    }
    // In a restart race, wait for the nonblocking recorder check to resolve
    // before allowing a transition from read-only work into a write.
    vTaskDelay(1);
  }
}

Window::~Window() {
  for (;;) {
    {
      Lock guard;
      if (policy.leave(millis(), previous_)) return;
    }
    vTaskDelay(1);
  }
}
}  // namespace detail
}  // namespace app_recovery
#endif
