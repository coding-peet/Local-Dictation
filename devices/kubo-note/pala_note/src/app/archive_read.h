#pragma once

#include "recording_parts.h"
#include <climits>
#include <ctime>

namespace archive_read {

struct Stamp {
  uint32_t size = 0;
  time_t modified = 0;
  bool operator==(const Stamp& rhs) const { return size == rhs.size && modified == rhs.modified; }
};

enum class FileState { Present, Missing, Error };
inline FileState stamp(const std::string& path, Stamp& value) {
  struct stat st{};
  if (::stat(path.c_str(), &st) != 0) return errno == ENOENT ? FileState::Missing : FileState::Error;
  if ((st.st_mode & S_IFMT) != S_IFREG || st.st_size < 0 || uint64_t(st.st_size) > UINT32_MAX)
    return FileState::Error;
  value = {static_cast<uint32_t>(st.st_size), st.st_mtime};
  return FileState::Present;
}

inline bool readAt(const std::string& path, uint32_t offset, uint8_t* out, size_t count) {
  auto* file = std::fopen(path.c_str(), "rb");
  if (!file) return false;
  // A legacy single-file WAV may extend beyond one signed 32-bit seek.
  bool ok = true;
  while (uint64_t(offset) > uint64_t(LONG_MAX) && ok) {
    ok = std::fseek(file, LONG_MAX, SEEK_CUR) == 0;
    offset -= static_cast<uint32_t>(LONG_MAX);
  }
  ok = ok && std::fseek(file, static_cast<long>(offset), SEEK_CUR) == 0 &&
       std::fread(out, 1, count, file) == count;
  return std::fclose(file) == 0 && ok;
}

// Use a published full transcript when present. Its compact receipt may be
// in the primary or backup generation. A scratch or pending file is private.
inline FileState transcript(const std::string& wav, std::string& selected, Stamp& file) {
  selected = wav.substr(0, wav.size() - 3) + "txt";
  const auto receipt = note_transcript::inspect(selected.c_str());
  if (receipt == note_transcript::Stored::Missing) return FileState::Missing;
  if (!note_transcript::committed(receipt)) return FileState::Error;
  const auto full = wav + ".transcript";
  const auto state = stamp(full, file);
  if (state == FileState::Present) {
    selected = full;
    return file.size ? state : FileState::Error;
  }
  if (state == FileState::Error) return state;
  if (receipt == note_transcript::Stored::Backup) selected += ".bak";
  return stamp(selected, file) == FileState::Present && file.size ? FileState::Present : FileState::Error;
}

class Wav {
 public:
  uint32_t size() const { return size_; }

  // The recorder publishes sealed parts once per unique note ID. Keep only the
  // validated layout in memory. Look up both source generations before reuse.
  template<class Stop>
  bool select(const std::string& path, Stop stop, bool refresh = false) {
    Stamp first{}, journal{};
    const auto manifest = stamp(path + ".parts", journal);
    if (stop() || manifest == FileState::Error || stamp(path, first) != FileState::Present) return false;
    const bool segmented = manifest == FileState::Present;
    if (!refresh && path == path_ && first == first_ && journal == journal_ && segmented == segmented_) return true;
    path_.clear();
    capture_wav::Info info;
    if (capture_wav::inspect(path, info, std::fopen) != capture_wav::State::Ready || stop()) return false;
    uint64_t total = first.size;
    if (segmented) {
      std::vector<recording_parts::Entry> rows;
      const auto state = recording_parts::read(path, rows);
      if (state != recording_parts::State::Complete && state != recording_parts::State::Interrupted) return false;
      total = info.header.size();
      for (unsigned i = 0; i < rows.size(); ++i) {
        if (stop()) return false;
        Stamp part = first;
        if (i && stamp(recording_parts::path(path, i), part) != FileState::Present) return false;
        if (part.size != rows[i].bytes + info.header.size()) return false;
        total += rows[i].bytes;
      }
      if (total > UINT32_MAX) return false;
      capture_wav::putSize(info.header.data() + 4, total - 8);
      capture_wav::putSize(info.header.data() + 40, total - info.header.size());
    }
    path_ = path;
    first_ = first;
    journal_ = journal;
    segmented_ = segmented;
    header_ = info.header;
    size_ = static_cast<uint32_t>(total);
    return true;
  }

  template<class Stop>
  bool read(uint32_t offset, uint8_t* out, size_t count, Stop stop) const {
    if (path_.empty() || offset > size_ || count > size_ - offset || stop()) return false;
    if (!segmented_) return readAt(path_, offset, out, count) && !stop();
    if (offset < header_.size()) {
      const auto n = std::min<size_t>(count, header_.size() - offset);
      std::memcpy(out, header_.data() + offset, n);
      offset += n;
      out += n;
      count -= n;
    }
    while (count && !stop()) {
      const uint32_t pcmOffset = offset - header_.size();
      const uint32_t part = pcmOffset / recording_parts::partBytes;
      const uint32_t within = pcmOffset % recording_parts::partBytes;
      const uint32_t partSize = std::min<uint32_t>(recording_parts::partBytes, size_ - offset + within);
      const auto n = std::min<size_t>(count, partSize - within);
      const auto source = recording_parts::path(path_, part);
      Stamp current;
      if (stamp(source, current) != FileState::Present || current.size != partSize + header_.size() ||
          !readAt(source, within + header_.size(), out, n)) return false;
      offset += n;
      out += n;
      count -= n;
    }
    return !count && !stop();
  }

 private:
  std::string path_;
  Stamp first_{}, journal_{};
  bool segmented_ = false;
  std::array<uint8_t, 44> header_{};
  uint32_t size_ = 0;
};
}  // namespace archive_read
