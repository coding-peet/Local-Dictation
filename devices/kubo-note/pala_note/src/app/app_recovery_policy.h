#pragma once

#include <cstdint>

namespace app_recovery {
enum class Reason : uint8_t { None, Buttons, Stalled };

namespace detail {
enum class Mode : uint8_t { Closed, Safe, Protected, Claimed };

// The firmware serializes these short transitions. The monitor owns the
// switches, and only the foreground may open, nest or leave windows.
class Policy {
 public:
  explicit Policy(bool automatic) : automatic_(automatic) {}

  bool enter(uint32_t now, bool protect, Mode& previous) {
    if (mode_ == Mode::Claimed) return false;
    previous = mode_;
    if (protect) {
      mode_ = Mode::Protected;
      requested_ = false;
    } else if (mode_ != Mode::Protected) {
      mode_ = Mode::Safe;
      progress_ = now;
    }
    return true;
  }

  bool leave(uint32_t now, Mode previous) {
    if (mode_ == Mode::Claimed) return false;
    mode_ = previous;
    progress_ = now;
    return true;
  }

  Reason checkpoint(uint32_t now) {
    if (mode_ == Mode::Claimed || mode_ == Mode::Protected) return Reason::None;
    progress_ = now;
    return takeRequest(now);
  }

  Reason sample(uint32_t now, bool upper, bool lower) {
    if (mode_ == Mode::Claimed) return Reason::None;
    // A brief protected poll is allowed while both are down. Releasing
    // either switch during a mutation must not queue a later restart.
    if (now - sample_ > 250 || (mode_ == Mode::Protected && (!upper || !lower)) ||
        (phase_ == Phase::Armed && now - togetherAt_ > 2000)) {
      phase_ = Phase::WaitForRelease;
      requested_ = false;
    }
    sample_ = now;
    if (upper || lower) {
      released_ = false;
      requested_ = false;
      if (phase_ == Phase::Idle && upper && lower) {
        downAt_ = now;
        phase_ = Phase::Holding;
      }
      if (phase_ == Phase::Holding) {
        if (!upper || !lower) phase_ = Phase::Idle;
        else if (now - downAt_ >= 15000) phase_ = Phase::Armed;
      }
      if (phase_ == Phase::Armed && upper && lower) togetherAt_ = now;
      return Reason::None;
    }

    if (!released_) {
      upAt_ = now;
      released_ = true;
      if (phase_ == Phase::Holding) phase_ = Phase::Idle;
    }
    if (phase_ == Phase::WaitForRelease) phase_ = Phase::Idle;
    if (now - upAt_ < 150 || mode_ == Mode::Protected) return Reason::None;
    if (phase_ == Phase::Armed) {
      // Releasing the switches a few samples apart is normal. Do not
      // reboot after a separate long press on just one of the keys.
      requested_ = true;
      requestedAt_ = now;
      phase_ = Phase::Idle;
    }
    if (mode_ != Mode::Safe) return Reason::None;
    if (const auto reason = takeRequest(now); reason != Reason::None) return reason;
    if (automatic_ && now - progress_ >= 90000) return claim(Reason::Stalled);
    return Reason::None;
  }

  // The recorder won a race with the monitor, or BOOT was pressed again.
  // Do not silently retry the old gesture at the end of a recording.
  void cancel(uint32_t now) {
    mode_ = prior_;
    progress_ = now;
    released_ = false;
    phase_ = Phase::WaitForRelease;
  }

 private:
  Reason claim(Reason reason) {
    prior_ = mode_;
    mode_ = Mode::Claimed;
    return reason;
  }

  Reason takeRequest(uint32_t now) {
    if (!requested_) return Reason::None;
    requested_ = false;
    return now - requestedAt_ <= 2000 ? claim(Reason::Buttons) : Reason::None;
  }

  enum class Phase : uint8_t { WaitForRelease, Idle, Holding, Armed };
  Mode mode_ = Mode::Closed, prior_ = Mode::Closed;
  Phase phase_ = Phase::WaitForRelease;
  bool automatic_, released_ = false, requested_ = false;
  uint32_t progress_ = 0, sample_ = 0, downAt_ = 0, togetherAt_ = 0;
  uint32_t upAt_ = 0, requestedAt_ = 0;
};
}  // namespace detail
}  // namespace app_recovery
