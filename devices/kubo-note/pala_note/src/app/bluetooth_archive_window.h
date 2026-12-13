#pragma once

#include <array>
#include <cstdint>
#include <cstring>
#include <string_view>

namespace pala_ble {

// The selected peer can continue a long transfer while reads keep succeeding.
// Only a fresh, physical settings window enables native enrollment.
class ArchiveWindow {
 public:
  static constexpr uint32_t idleMs = 60000;

  bool touch(uint32_t now, std::string_view peer, bool settings, uint32_t timeoutMs = idleMs) {
    if (peer.empty() || peer.size() >= peer_.size() || !allows(peer)) return false;
    std::memcpy(peer_.data(), peer.data(), peer.size());
    peer_[peer.size()] = 0;
    touched_ = now;
    timeoutMs_ = timeoutMs;
    pairedOnly_ |= settings;
    return true;
  }
  bool recent(uint32_t now) const { return peer_[0] && now - touched_ < timeoutMs_; }
  bool pairedOnly() const { return pairedOnly_; }
  bool allows(std::string_view peer) const { return !pairedOnly_ || peer == peer_.data(); }
  bool reconnect(uint32_t now) {
    if (!recent(now)) return false;
    pairedOnly_ = true;
    return true;
  }
  void clear() { peer_[0] = 0; pairedOnly_ = false; }

 private:
  std::array<char, 33> peer_{};
  uint32_t touched_ = 0;
  uint32_t timeoutMs_ = idleMs;
  bool pairedOnly_ = false;
};
}  // namespace pala_ble
