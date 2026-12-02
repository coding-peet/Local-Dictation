#pragma once

#include <algorithm>
#include <cstdint>

// Only the durable recorder rows authorize follow-up after a wake. Deadlines
// are relative to this boot and cannot hold a sleeping Note awake.
class WifiResultPoll {
 public:
  bool due(uint32_t now, uint32_t idleAge, uint32_t homeMs) const {
    return idleAge < homeMs && (deliveryNext_ || now - attemptedAt_ >= delay_);
  }

  template <class Rows, class RetryDue>
  int nextNote(const Rows& rows, RetryDue retryDue) const {
    const auto eligible = [&](const auto& row) {
      return (row.processing || (row.num == deliveryNext_ && row.hasText)) && retryDue(row.num);
    };
    if (deliveryNext_) {
      const auto delivery = std::lower_bound(rows.begin(), rows.end(), deliveryNext_,
          [](const auto& row, int note) { return row.num < note; });
      if (delivery != rows.end() && delivery->num == deliveryNext_ && eligible(*delivery))
        return delivery->num;
    }
    const auto start = std::upper_bound(rows.begin(), rows.end(), lastNote_,
        [](int note, const auto& row) { return note < row.num; });
    const auto next = std::find_if(start, rows.end(), eligible);
    if (next != rows.end()) return next->num;
    const auto wrapped = std::find_if(rows.begin(), start, eligible);
    return wrapped != start ? wrapped->num : 0;
  }

  void scheduled(uint32_t now, int note) {
    deliveryNext_ = 0;
    attemptedAt_ = now;
    if (note) lastNote_ = note;
    delay_ = note ? std::min<uint32_t>(60000, 2 * delay_) : firstDelay;
  }

  void waitForBridge(uint32_t now) {
    attemptedAt_ = now;
    delay_ = firstDelay;
    deliveryNext_ = 0;
  }

  void deliverNext(int note) { deliveryNext_ = note; }

 private:
  static constexpr uint32_t firstDelay = 8000;
  uint32_t attemptedAt_ = 0;
  uint32_t delay_ = firstDelay;
  int lastNote_ = 0;
  int deliveryNext_ = 0;
};
