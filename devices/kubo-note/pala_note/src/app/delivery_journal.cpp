#include "delivery_journal.h"

#include <ctime>
#include <mutex>

namespace delivery_journal {
namespace {
constexpr char path[] = "/sdcard/.pala-delivery-log-v1";
std::mutex access;
AccountFailures failures;
}

void record(int note, std::string_view transport, std::string_view stage, std::string_view reason) {
  std::unique_lock<std::mutex> lock(access, std::try_to_lock);
  if (!lock.owns_lock()) return;
  if (stage == "delivery") failures.observe(note, reason);
  const auto now = std::time(nullptr);
  const uint32_t utc = now >= 1704067200 && static_cast<uint64_t>(now) <= UINT32_MAX ? static_cast<uint32_t>(now) : 0;
  append(path, note, transport, stage, reason, utc);
}

bool needsAccount(int waiting) {
  std::unique_lock<std::mutex> lock(access, std::try_to_lock);
  if (!lock.owns_lock()) return false;
  if (waiting == 0) failures = {};
  return waiting > 0 && failures.any();
}

Read read(uint32_t before, Entry& entry) {
  std::unique_lock<std::mutex> lock(access, std::try_to_lock);
  return lock.owns_lock() ? readBefore(path, before, entry) : Read::Unavailable;
}

}  // namespace delivery_journal
