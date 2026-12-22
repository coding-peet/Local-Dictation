#pragma once
#include <cstdint>

namespace ask_transfer {
constexpr uint32_t uploadLimitMs = 30000;

// The Windows Bridge allows 100 s for a cold ASR call. It sends a small
// JSON response in one shot, so partial replies need only a short idle limit.
constexpr bool waiting(uint32_t started, uint32_t lastByte, uint32_t now, bool received) {
  return uint32_t(now - started) < 110000U && (!received || uint32_t(now - lastByte) < 8000U);
}
}
