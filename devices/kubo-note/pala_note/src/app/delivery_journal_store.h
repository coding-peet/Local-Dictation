#pragma once

#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <string_view>

namespace delivery_journal {

// Entries are numeric on disk. Append to the vocabularies to preserve existing cards.
inline constexpr const char* transports[] = {"usb", "ble", "wifi"};
inline constexpr const char* stages[] = {"intake", "transcript", "delivery", "home", "sync"};
inline constexpr const char* reasons[] = {"destination_unavailable", "account_unavailable", "processing_disabled",
    "plan_conflict", "receipt_pending", "provider_unavailable", "accepted", "saved", "delivered", "retry",
    "interrupted", "storage_unavailable", "bridge_unavailable", "no_speech", "claimed", "reconcile", "date_choice_required"};

template<size_t N>
inline uint8_t code(const char* const (&names)[N], std::string_view value) {
  static_assert(N <= UINT8_MAX);
  for (size_t i = 0; i < N; ++i) if (names[i] == value) return static_cast<uint8_t>(i + 1);
  return 0;
}

// Bounded RAM-only feedback. No extra reads from the card during Home redraws.
// Keep independent delivery failures visible when another note succeeds.
class AccountFailures {
 public:
  constexpr void observe(int note, std::string_view reason) {
    if (note <= 0) return;
    for (auto& pending : notes_) {
      if (pending != note) continue;
      if (reason == "delivered" || reason == "claimed" || reason == "reconcile") pending = 0;
      return;
    }
    if (reason != "account_unavailable") return;
    for (auto& pending : notes_) {
      if (!pending) { pending = note; return; }
    }
    notes_[next_] = note;
    next_ = (next_ + 1) % notes_.size();
  }
  constexpr bool any() const {
    for (int note : notes_) if (note) return true;
    return false;
  }
 private:
  std::array<int, 16> notes_{};
  size_t next_ = 0;
};

struct Entry {
  uint32_t sequence = 0;
  uint32_t utc = 0;
  uint32_t note = 0;
  uint8_t transport = 0;
  uint8_t stage = 0;
  uint8_t reason = 0;
  uint8_t version = 1;
  uint32_t checksum = 0;

  uint32_t hash() const {
    // Include every semantic field. A torn slot cannot become a source of raw strings.
    uint32_t value = 2166136261u;
    for (uint32_t field : {sequence, utc, note, uint32_t(transport), uint32_t(stage), uint32_t(reason), uint32_t(version)})
      value = (value ^ field) * 16777619u;
    return value;
  }
  bool valid() const {
    return sequence && version == 1 && note <= INT32_MAX && transport && transport <= std::size(transports) &&
           stage && stage <= std::size(stages) && reason && reason <= std::size(reasons) && checksum == hash();
  }
};

static_assert(sizeof(Entry) == 20);
inline constexpr size_t capacity = 32;
using Slots = std::array<Entry, capacity>;

inline bool readSlots(FILE* file, Slots& slots) {
  // fread can partially fill the last element. Ignore it until it has a complete checksum.
  const size_t count = std::fread(slots.data(), sizeof(Entry), slots.size(), file);
  if (count < slots.size()) slots[count] = {};
  return !std::ferror(file) && (count < slots.size() || std::fgetc(file) == EOF) && !std::ferror(file);
}

inline Entry newest(const Slots& slots, uint32_t before = 0) {
  Entry result;
  for (const auto& slot : slots)
    if (slot.valid() && (!before || slot.sequence < before) && slot.sequence > result.sequence)
      result = slot;
  return result;
}

enum class Read { Found, Empty, Unavailable };

inline Read readBefore(const char* path, uint32_t before, Entry& result) {
  auto* file = std::fopen(path, "rb");
  if (!file) return errno == ENOENT ? Read::Empty : Read::Unavailable;
  Slots slots{};
  const bool read = readSlots(file, slots);
  if (std::fclose(file) != 0 || !read) return Read::Unavailable;
  result = newest(slots, before);
  return result.sequence ? Read::Found : Read::Empty;
}

inline bool append(const char* path, int note, std::string_view transport, std::string_view stage,
                   std::string_view reason, uint32_t utc) {
  Entry next;
  next.transport = code(transports, transport);
  next.stage = code(stages, stage);
  next.reason = code(reasons, reason);
  if (note < 0 || !next.transport || !next.stage || !next.reason) return false;
  next.note = note;
  next.utc = utc;
  auto* file = std::fopen(path, "r+b");
  if (!file && errno == ENOENT) file = std::fopen(path, "w+b");
  if (!file) return false;
  Slots slots{};
  bool ok = readSlots(file, slots);
  const Entry last = newest(slots);
  Entry previous;
  for (const auto& slot : slots)
    if (slot.valid() && slot.note == next.note && slot.transport == next.transport &&
        slot.stage == next.stage && slot.sequence > previous.sequence) previous = slot;
  // Rechecking an unchanged condition must not evict unrelated diagnostic evidence.
  const bool refresh = utc >= previous.utc && utc - previous.utc >= 900;
  if (ok && (previous.reason != next.reason || refresh)) {
    next.sequence = last.sequence + 1;
    next.checksum = next.hash();
    const long offset = static_cast<long>(((next.sequence - 1) % capacity) * sizeof(Entry));
    ok = next.sequence && std::fseek(file, offset, SEEK_SET) == 0 &&
         std::fwrite(&next, sizeof(next), 1, file) == 1 && std::fflush(file) == 0;
  }
  return std::fclose(file) == 0 && ok;
}

}  // namespace delivery_journal
