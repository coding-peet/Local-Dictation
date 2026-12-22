#include "../pala_note/src/app/delivery_journal_store.h"

#include <cassert>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <string>

namespace fs = std::filesystem;
using namespace delivery_journal;

constexpr bool requiresSignIn() {
  AccountFailures failures;
  failures.observe(1, "provider_unavailable");
  if (failures.any()) return false;
  failures.observe(1, "account_unavailable");
  failures.observe(2, "account_unavailable");
  failures.observe(2, "delivered");
  if (!failures.any()) return false;
  failures.observe(1, "claimed");
  return !failures.any();
}
static_assert(requiresSignIn());

int main() {
  assert(code(reasons, "destination_unavailable") == 1);
  assert(code(reasons, "saved") == 8);
  assert(code(reasons, "date_choice_required") == 17);
  const auto path = (fs::temp_directory_path() / ("pala-journal-" +
      std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()))).string();
  Entry row;
  assert(readBefore(path.c_str(), 0, row) == Read::Empty);
  assert(!append(path.c_str(), 42, "usb", "transcript", "private user text", 0));
  assert(!append(path.c_str(), 42, "private host", "sync", "retry", 0));
  assert(!append(path.c_str(), 42, "wifi", "private stage", "retry", 0));
  assert(!fs::exists(path));

  assert(append(path.c_str(), 42, "wifi", "delivery", "destination_unavailable", 100));
  assert(append(path.c_str(), 77, "ble", "transcript", "saved", 101));
  assert(append(path.c_str(), 42, "wifi", "delivery", "destination_unavailable", 102));
  assert(readBefore(path.c_str(), 0, row) == Read::Found && row.sequence == 2 && row.note == 77);
  assert(readBefore(path.c_str(), row.sequence, row) == Read::Found && row.sequence == 1 && row.utc == 100);
  assert(append(path.c_str(), 42, "usb", "delivery", "delivered", 103));
  // An incomplete slot after restart must leave older receipts visible.
  std::ofstream(path, std::ios::binary | std::ios::app).write("partial", 7);
  assert(readBefore(path.c_str(), 0, row) == Read::Found && row.sequence == 3);
  for (uint32_t i = 4; i <= capacity + 5; ++i)
    assert(append(path.c_str(), int(i), "usb", "intake", "accepted", i));
  assert(fs::file_size(path) == capacity * sizeof(Entry));
  uint32_t before = 0;
  for (uint32_t seq = capacity + 5; seq > 5; --seq) {
    assert(readBefore(path.c_str(), before, row) == Read::Found && row.sequence == seq);
    before = seq;
  }
  assert(readBefore(path.c_str(), before, row) == Read::Empty);

  // Corrupt the newest checksum. The next read and append recover from the other slots.
  const auto byte = ((capacity + 5 - 1) % capacity) * sizeof(Entry) + sizeof(Entry) - 1;
  std::fstream broken(path, std::ios::binary | std::ios::in | std::ios::out);
  broken.seekg(byte);
  int value = broken.get();
  assert(value != EOF);
  broken.seekp(byte);
  broken.put(static_cast<char>(value ^ 1));
  broken.close();
  assert(readBefore(path.c_str(), 0, row) == Read::Found && row.sequence == capacity + 4);
  assert(append(path.c_str(), 0, "wifi", "home", "saved", 104));
  assert(readBefore(path.c_str(), 0, row) == Read::Found && row.sequence == capacity + 5 && !row.note);

  std::ofstream(path, std::ios::binary | std::ios::app).put('!');
  assert(readBefore(path.c_str(), 0, row) == Read::Unavailable);
  assert(!append(path.c_str(), 1, "ble", "intake", "accepted", 105));
  assert(fs::file_size(path) == capacity * sizeof(Entry) + 1);
  assert(fs::remove(path));
}
