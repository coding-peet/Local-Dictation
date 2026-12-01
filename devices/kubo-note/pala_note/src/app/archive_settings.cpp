#if PALA_STAGE3
#include "archive_settings.h"
#include "archive_month.h"
#include "archive_read.h"
#include "note_trash_policy.h"
#include "notes.h"
#include "record.h"
#include "recorder_store.h"
#include <dirent.h>
#include <mbedtls/base64.h>
#include <memory>

namespace {
using archive_read::FileState;
using namespace note_error;
struct Listing {
  DIR* dir = nullptr;
  std::string path;
  uint32_t cursor = 0, touched = 0;
  void close() {
    if (dir) closedir(dir);
    dir = nullptr;
    path.clear();
  }
};
Listing usbList, bleList;
archive_read::Wav audio;
uint32_t cursorSequence = 0;

std::string noteWavPath(int id) {
  char path[80];
  monthly_recordings::path(path, sizeof(path), "/sdcard/notes", id, "wav");
  return path;
}

bool validNote(int id) {
  return monthly_recordings::sequence(id) && (uint32_t(id) & monthly_recordings::monthMask) <= 972;
}

bool isDirectoryEntry(const dirent& entry, const std::string& path, bool directory, bool& matches) {
  if (entry.d_type != DT_UNKNOWN) {
    matches = entry.d_type == (directory ? DT_DIR : DT_REG);
    return true;
  }
  struct stat st{};
  if (::stat((path + "/" + entry.d_name).c_str(), &st) != 0) return false;
  matches = directory ? S_ISDIR(st.st_mode) : S_ISREG(st.st_mode);
  return true;
}

bool captureTime(const std::string& wav, std::string& utc) {
  const auto meta = wav + ".meta";
  const auto state = note_transcript::inspect(meta.c_str());
  if (state == note_transcript::Stored::Missing) return true;
  archive_read::Stamp file;
  const auto source = state == note_transcript::Stored::Backup ? meta + ".bak" : meta;
  if (!note_transcript::committed(state) || archive_read::stamp(source, file) != FileState::Present ||
      file.size > 4096 || !note_transcript::readField(meta.c_str(), "created_utc=", utc)) return false;
  if (!validUtcTimestamp(utc.c_str())) utc.clear();
  return true;
}

const Message* list(JsonVariantConst request, bool ble, JsonDocument& result) {
  const JsonString key = request["month"].as<JsonString>();
  if (key.isNull() || !request["legacy"].is<bool>() || !request["cursor"].is<uint32_t>())
    return &ErrInvalidDeviceRequest;
  const bool legacy = request["legacy"].as<bool>();
  const bool months = !key.size();
  const auto month = archive_month::parseMonth({key.c_str(), key.size()}, legacy);
  if (!months && !month) return &ErrInvalidDeviceRequest;
  const auto cursor = request["cursor"].as<uint32_t>();
  std::string path = legacy ? "/sdcard/notes" : "/sdcard/recordings";
  if (!months) path += std::string("/") + key.c_str();
  Listing& page = ble ? bleList : usbList;
  auto items = result["items"].to<JsonArray>();
  result["next"] = nullptr;
  if (!cursor) {
    page.close();
    page.dir = opendir(path.c_str());
    if (!page.dir) return months && errno == ENOENT ? nullptr : &ErrSettingsListReadFailed;
    page.path = path;
  } else if (!page.dir || cursor != page.cursor || path != page.path) {
    return &ErrInvalidPage;
  }

  // At most 64 FAT entries and one wire page per call, even when every
  // entry is a sidecar. Retain the iterator so later pages never rescan.
  const unsigned limit = months ? (ble ? 48 : 64) : (ble ? 6 : 36);
  for (unsigned scanned = 0; scanned < 64 && items.size() < limit; ++scanned) {
    if (pendingPriorityRecording()) { page.close(); return &ErrDeviceBusy; }
    errno = 0;
    const auto* entry = readdir(page.dir);
    if (!entry) {
      const bool complete = errno == 0;
      page.close();
      return complete ? nullptr : &ErrSettingsListReadFailed;
    }
    const std::string_view name(entry->d_name);
    int id = 0;
    if (months) {
      if (!archive_month::parseMonth(name, legacy)) continue;
    } else {
      if (name.size() < 5 || !note_trash::equalsAscii(name.substr(name.size()-4), ".wav")) continue;
      id = note_trash::fileNumber(name);
      if (!validNote(id) || !archive_month::belongsToMonth(*month, id) || noteIsTrashed(id)) continue;
    }
    bool matches = false;
    if (!isDirectoryEntry(*entry, path, months, matches)) { page.close(); return &ErrSettingsListReadFailed; }
    if (!matches) continue;
    if (months) {
      items.add(std::string(name));
    } else {
      const auto wav = noteWavPath(id);
      std::string utc, selected;
      archive_read::Stamp file;
      const auto txt = archive_read::transcript(wav, selected, file);
      if (txt == FileState::Error || !captureTime(wav, utc)) { page.close(); return &ErrSettingsListReadFailed; }
      auto row = items.add<JsonObject>();
      row["id"] = id;
      row["utc"] = utc;
      row["text"] = txt == FileState::Present;
    }
  }
  if (++cursorSequence == 0) ++cursorSequence;
  result["next"] = page.cursor = cursorSequence;
  page.touched = millis();
  return nullptr;
}

const Message* fileRequest(bool statOnly, JsonVariantConst request, bool ble, JsonDocument& result) {
  if (!request["id"].is<int>() || !validNote(request["id"].as<int>()) ||
      (request["kind"] != "wav" && request["kind"] != "txt")) return &ErrInvalidDeviceRequest;
  const int id = request["id"].as<int>();
  const bool wav = request["kind"] == "wav";
  uint32_t offset = 0, length = 0;
  if (!statOnly) {
    if (!request["offset"].is<uint32_t>() || !request["length"].is<uint32_t>()) return &ErrInvalidDeviceRequest;
    offset = request["offset"].as<uint32_t>();
    length = request["length"].as<uint32_t>();
    if (!length || length > (ble ? 300u : 2304u)) return &ErrInvalidDeviceRequest;
  }
  if (noteIsTrashed(id)) return &ErrSettingsUnavailable;
  const auto path = noteWavPath(id);
  archive_read::Stamp file;
  std::string selected;
  if (wav) {
    if (!audio.select(path, pendingPriorityRecording, statOnly)) return &ErrSettingsUnavailable;
    file.size = audio.size();
  } else {
    if (archive_read::stamp(path, file) != FileState::Present ||
        archive_read::transcript(path, selected, file) != FileState::Present) return &ErrSettingsUnavailable;
  }
  if (statOnly) {
    result["size"] = file.size;
    return nullptr;
  }
  if (offset > file.size) return &ErrInvalidDeviceRequest;
  const size_t count = std::min(length, file.size - offset);
  if (!count) { result["data"] = ""; return nullptr; }
  const size_t encoded = 4 * ((count + 2) / 3);
  std::unique_ptr<uint8_t[]> buffer(new (std::nothrow) uint8_t[count + encoded + 1]);
  if (!buffer) return &ErrSettingsUnavailable;
  auto* bytes = buffer.get();
  auto* output = bytes + count;
  size_t produced = 0;
  const bool read = wav ? audio.read(offset, bytes, count, pendingPriorityRecording)
                        : archive_read::readAt(selected, offset, bytes, count);
  if (!read || mbedtls_base64_encode(output, encoded + 1, &produced, bytes, count) || produced != encoded)
    return &ErrSettingsUnavailable;
  result["data"] = JsonString(reinterpret_cast<const char*>(output), produced);
  return nullptr;
}
}  // namespace

void closeArchiveSettings() {
  usbList.close();
  bleList.close();
  audio = {};
}

void expireArchiveSettings() {
  if (!usbList.dir && !bleList.dir) return;
  const auto now = millis();
  const bool recording = pendingPriorityRecording();
  for (auto* page : {&usbList, &bleList})
    if (page->dir && (recording || now - page->touched >= 120000)) page->close();
}

const note_error::Message* readArchiveSettings(const String& op, JsonVariantConst request,
                                               NoteConfigTransport link, JsonDocument& result) {
  if (link != NoteConfigTransport::Bluetooth && link != NoteConfigTransport::Usb) return &note_error::ErrUnsupportedDeviceOp;
  RecordingWindow microphone;
  if (pendingPriorityRecording() || !recorderWorkReady() || archiveMonthDeletionActive() ||
      archiveMonthDeletionFailed()) return &note_error::ErrDeviceBusy;
  expireArchiveSettings();
  const bool ble = link == NoteConfigTransport::Bluetooth;
  const auto* error = op == "archive.list" ? list(request, ble, result)
      : op == "archive.stat" || op == "archive.read" ? fileRequest(op == "archive.stat", request, ble, result)
      : &note_error::ErrUnsupportedDeviceOp;
  if (pendingPriorityRecording()) return &note_error::ErrDeviceBusy;
  if (error) return error;
  // Include both framing newlines and the prefix used by the shared sender.
  if (result.overflowed() || measureJson(result) + sizeof(kNoteConfigPrefix) + 1 > (ble ? 496u : 4096u))
    return &note_error::ErrReplyTooLarge;
  return nullptr;
}
#endif
