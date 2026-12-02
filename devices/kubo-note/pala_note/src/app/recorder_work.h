#pragma once

#include <cerrno>
#include <cstdio>
#include <string>
#include <string_view>
#include "transcript_storage.h"

namespace recorder_work {
// Filing contribution of a job held for SD recovery: -1 unknown, 0 terminal, 1 awaiting.
struct RetainedJob { int note; int awaiting; };

enum class Claim { Granted, Reconcile, Conflict, Error };

inline bool validDigest(std::string_view digest) {
  if (digest.size() != 64) return false;
  for (char c : digest)
    if (!(c >= '0' && c <= '9') && !(c >= 'a' && c <= 'f')) return false;
  return true;
}

inline std::string storedPath(const std::string& path, note_transcript::Stored state) {
  return state == note_transcript::Stored::Backup ? path + ".bak" : path;
}

constexpr std::string_view noSpeechLog = "No speech recognized. Original recording retained.\n";

enum class SilenceLog { Missing, Confirmed, Conflict, Error };

inline SilenceLog readNoSpeechLog(const std::string& path) {
  auto* file = std::fopen(path.c_str(), "rb");
  if (!file && errno == ENOENT) file = std::fopen((path + ".bak").c_str(), "rb");
  if (!file) return errno == ENOENT ? SilenceLog::Missing : SilenceLog::Error;
  char bytes[noSpeechLog.size() + 1];
  const auto size = std::fread(bytes, 1, sizeof(bytes), file);
  const bool error = std::ferror(file) != 0;
  if (std::fclose(file) != 0 || error) return SilenceLog::Error;
  return std::string_view(bytes, size) == noSpeechLog ? SilenceLog::Confirmed : SilenceLog::Conflict;
}

inline bool archivedNoSpeech(const std::string& path) {
  return readNoSpeechLog(path) == SilenceLog::Confirmed;
}

// The read-back archive marker survives deletion of every active job file.
// After a reset the same marker authorizes replay of the remaining cleanup.
template<class Retire>
bool finishNoSpeech(const std::string& path, Retire retire) {
  return note_transcript::storeOnce(path.c_str(), noSpeechLog) &&
         archivedNoSpeech(path) && retire();
}

inline bool validOwner(std::string_view owner) {
  if (owner.size() != 32) return false;
  for (char c : owner)
    if (!(c >= '0' && c <= '9') && !(c >= 'a' && c <= 'f')) return false;
  return true;
}

inline bool readClaim(const std::string& path, std::string& grant) {
  const auto state = note_transcript::inspect(path.c_str());
  if (!note_transcript::committed(state)) return false;
  auto* file = std::fopen(storedPath(path, state).c_str(), "rb");
  if (!file) return false;
  char bytes[98];
  const size_t size = std::fread(bytes, 1, sizeof(bytes), file);
  const bool ok = std::feof(file) && !std::ferror(file);
  if (std::fclose(file) != 0 || !ok) return false;
  const std::string_view value(bytes, size);
  if (!validDigest(value.substr(0, 64)) ||
      !(size == 64 || (size == 97 && value[64] == '.' && validOwner(value.substr(65))))) return false;
  grant.assign(bytes, size);
  return true;
}

inline bool matchesClaim(const std::string& path, std::string_view digest) {
  std::string grant;
  return validDigest(digest) && readClaim(path, grant) && std::string_view(grant).substr(0, 64) == digest;
}

// An owner may resume using its durable per-action journal. Legacy and peer
// grants permit reconciliation only, including after a lost grant response.
inline Claim claim(const std::string& path, std::string_view digest, std::string_view owner = {}) {
  if (!validDigest(digest) || (!owner.empty() && !validOwner(owner))) return Claim::Conflict;
  const auto state = note_transcript::inspect(path.c_str());
  if (note_transcript::committed(state)) {
    std::string previous;
    if (!readClaim(path, previous) || std::string_view(previous).substr(0, 64) != digest)
      return Claim::Conflict;
    return !owner.empty() && previous.size() == 97 && std::string_view(previous).substr(65) == owner
        ? Claim::Granted : Claim::Reconcile;
  }
  if (state != note_transcript::Stored::Missing) return Claim::Error;
  std::string grant(digest);
  if (!owner.empty()) { grant += '.'; grant.append(owner.data(), owner.size()); }
  return note_transcript::storeOnce(path.c_str(), grant) ? Claim::Granted : Claim::Error;
}

inline bool validPlan(std::string_view plan) {
  if (plan == "V2") return true;
  if (plan.size() < 4 || plan.size() > 123 || plan.substr(0, 3) != "V2.") return false;
  for (char c : plan.substr(3)) {
    if (!(c >= 'A' && c <= 'Z') && !(c >= 'a' && c <= 'z') &&
        !(c >= '0' && c <= '9') && c != '-' && c != '_') return false;
  }
  return true;
}

// The first complete plan wins. A pre-upgrade claim still uses its old route.
inline bool plan(const std::string& path, const std::string& claimPath,
                 std::string_view proposed, std::string& selected) {
  selected.clear();
  if (!proposed.empty() && !validPlan(proposed)) return false;
  const auto stored = note_transcript::inspect(path.c_str());
  if (note_transcript::committed(stored)) {
    auto* file = std::fopen(storedPath(path, stored).c_str(), "rb");
    if (!file) return false;
    char bytes[124];
    const size_t len = std::fread(bytes, 1, sizeof(bytes), file);
    const bool done = std::feof(file) && !std::ferror(file);
    if (std::fclose(file) != 0 || !done || !validPlan({bytes, len})) return false;
    selected.assign(bytes, len);
    return true;
  }
  if (stored != note_transcript::Stored::Missing) return false;
  const auto previous = note_transcript::inspect(claimPath.c_str());
  if (note_transcript::committed(previous)) {
    selected = "LEGACY";
    return true;
  }
  if (previous != note_transcript::Stored::Missing) return false;
  if (proposed.empty()) return true;
  if (!note_transcript::storeOnce(path.c_str(), proposed)) return false;
  selected.assign(proposed);
  return true;
}

inline bool complete(const std::string& claimPath, const std::string& receiptPath, std::string_view digest,
                     void (*beforeNewReceipt)() = nullptr, void (*afterNewReceipt)() = nullptr) {
  if (!validDigest(digest)) return false;
  const auto receipt = note_transcript::inspect(receiptPath.c_str());
  if (note_transcript::committed(receipt))
    return note_transcript::sameBytes(storedPath(receiptPath, receipt).c_str(), digest);
  if (receipt != note_transcript::Stored::Missing || !matchesClaim(claimPath, digest)) return false;
  // Mask the previous Home snapshot before publishing a new terminal receipt.
  // A reset between the two durable writes can then only leave an unknown display.
  if (beforeNewReceipt) beforeNewReceipt();
  if (!note_transcript::storeOnce(receiptPath.c_str(), digest)) return false;
  if (afterNewReceipt) afterNewReceipt();
  return true;
}
}
