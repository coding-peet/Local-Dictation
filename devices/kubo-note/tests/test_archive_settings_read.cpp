#include "../pala_note/src/app/archive_read.h"
#include "../pala_note/src/app/bluetooth_archive_window.h"
#include "../pala_note/src/app/usb_data_frame.h"

#include <cassert>
#include <filesystem>
#include <fstream>

using archive_read::FileState;

static void saveWav(const std::string& path, uint32_t pcm, uint8_t sample) {
  uint8_t header[44] = {'R','I','F','F',0,0,0,0,'W','A','V','E','f','m','t',' ',
      16,0,0,0,1,0,1,0,0x80,0x3e,0,0,0,0x7d,0,0,2,0,16,0,'d','a','t','a',0,0,0,0};
  capture_wav::putSize(header + 4, pcm + 36);
  capture_wav::putSize(header + 40, pcm);
  std::ofstream out(path, std::ios::binary);
  out.write(reinterpret_cast<const char*>(header), sizeof(header));
  std::array<char, 4096> block;
  block.fill(static_cast<char>(sample));
  while (pcm) {
    const auto n = std::min<size_t>(block.size(), pcm);
    out.write(block.data(), n);
    pcm -= static_cast<uint32_t>(n);
  }
  out.close();
  assert(out);
}

static void testWav(const std::string& wav) {
  auto idle = [] { return false; };
  archive_read::Wav audio;
  assert(!audio.select(wav, idle));
  saveWav(wav, 60, 0x31);
  assert(audio.select(wav, idle) && audio.size() == 104);
  uint8_t chunk[2304]{};
  assert(audio.read(43, chunk, 4, idle) && chunk[0] == 0 && chunk[1] == 0x31);
  assert(!audio.read(102, chunk, 3, idle));
  assert(!audio.read(44, chunk, 1, [] { return true; }));

  const uint32_t first = recording_parts::partBytes;
  saveWav(wav, first, 0x34);
  assert(recording_parts::startJournal(wav));
  assert(!audio.select(wav, idle));  // unfinished first part
  assert(recording_parts::append(wav, 0, {first, 17}));
  const auto next = recording_parts::path(wav, 1);
  saveWav(next, 2600, 0x56);
  assert(recording_parts::append(wav, 1, {2600, 39}));
  for (bool interrupted : {false, true}) {
    assert(recording_parts::seal(wav, 2, interrupted));
    assert(audio.select(wav, idle, true) && audio.size() == 44 + first + 2600);
    assert(audio.read(0, chunk, 300, idle));
    assert(!std::memcmp(chunk, "RIFF", 4));
    assert(note_maintenance::readLe32(chunk + 4) == audio.size() - 8);
    assert(note_maintenance::readLe32(chunk + 40) == audio.size() - 44);
    for (unsigned length : {300u, 2304u}) {
      assert(audio.read(44 + first - 2, chunk, length, idle));
      assert(chunk[0] == 0x34 && chunk[1] == 0x34);
      assert(std::all_of(chunk + 2, chunk + length, [](auto b) { return b == 0x56; }));
    }
    assert(audio.read(audio.size(), chunk, 0, idle));
  }
  std::filesystem::remove(next);
  assert(!audio.read(44 + first, chunk, 16, idle));
  assert(!audio.select(wav, idle, true));
  saveWav(next, 2600, 0x56);
  assert(audio.select(wav, idle));
  std::ofstream(wav + ".parts", std::ios::binary | std::ios::app).put('x');
  assert(!audio.select(wav, idle));
}

static void testText(const std::string& wav) {
  const auto txt = wav.substr(0, wav.size() - 3) + "txt";
  std::string selected;
  archive_read::Stamp file;
  std::ofstream(wav + ".transcript.pending") << "pending";
  assert(archive_read::transcript(wav, selected, file) == FileState::Missing);
  std::ofstream(txt + ".bak", std::ios::binary) << "preview";
  assert(archive_read::transcript(wav, selected, file) == FileState::Present && selected == txt + ".bak");
  std::ofstream(txt, std::ios::binary) << "current";
  assert(archive_read::transcript(wav, selected, file) == FileState::Present && selected == txt);
  const std::string full = std::string(299, 'a') + "\xc5\xa1" + std::string(2304, 'b');
  std::ofstream(wav + ".transcript", std::ios::binary) << full;
  assert(archive_read::transcript(wav, selected, file) == FileState::Present && file.size == full.size());
  uint8_t bytes[2304];
  assert(archive_read::readAt(selected, 299, bytes, sizeof(bytes)));
  assert(!std::memcmp(bytes, full.data() + 299, sizeof(bytes)));
  std::filesystem::resize_file(selected, 0);
  assert(archive_read::transcript(wav, selected, file) == FileState::Error);
}

namespace {
using String = std::string;

struct UsbControlPort {
  std::string bytes;
  size_t firstLimit, retryLimit;
  unsigned attempts = 0;
  bool flushed = false;

  size_t write(const uint8_t* src, size_t count) {
    const auto n = std::min(count, attempts++ == 0 ? firstLimit : retryLimit);
    bytes.append(reinterpret_cast<const char*>(src), n);
    return n;
  }
  size_t write(uint8_t byte) { return write(&byte, 1); }
  void flush() { flushed = true; }
} Serial;

#include "archive_usb_reply_actual.inc"

void testUsbControlReply() {
  const String reply = "\nKUBO_USB_V1 OK\n";
  for (const size_t first : {size_t(0), size_t(7), reply.size()}) {
    Serial = {{}, first, reply.size()};
    sendSerial(reply);
    assert(Serial.bytes == reply && !Serial.flushed);
    assert(Serial.attempts == (first == reply.size() ? 1u : 2u));
  }

  // If the host is no longer reading, don't keep retrying and stall the loop.
  Serial = {{}, 7, 0};
  sendSerial(reply);
  assert(Serial.bytes == reply.substr(0, 7) && Serial.attempts == 2 && !Serial.flushed);
}
}

// The ESP32 USB implementation can accept only a prefix on its first write.
// A separate short packet releases a trailing 64-byte packet in the host driver.
static void testUsbReplyFrame() {
  struct Port {
    std::string bytes;
    size_t firstWrite;
    bool flushed = false, terminated = false;
    size_t write(const uint8_t* src, size_t count) {
      assert(!flushed);
      const auto n = bytes.empty() ? std::min(firstWrite, count) : count;
      bytes.append(reinterpret_cast<const char*>(src), n);
      return n;
    }
    void flush() { flushed = true; }
    size_t write(uint8_t byte) {
      assert(flushed && byte == '\n');
      terminated = true;
      return 1;
    }
  };
  for (size_t size : {64u, 128u, 3110u}) {
    std::string frame(size, 'x');
    frame.front() = frame.back() = '\n';
    for (size_t first : {size_t(32), size}) {
      Port port{{}, first};
      writeUsbDataFrame(port, reinterpret_cast<const uint8_t*>(frame.data()), frame.size());
      assert(port.bytes == frame && port.terminated);
    }
  }
}

// A 640 KiB archive needs over two thousand 300-byte reads. Check the
// complete sequence across timer wrap, GATT reconnect and the idle cutoff.
static void testBluetoothArchiveWindow() {
  using pala_ble::ArchiveWindow;
  ArchiveWindow settings;
  assert(settings.touch(100, "paired", true, 300000));
  assert(settings.reconnect(100 + ArchiveWindow::idleMs));
  assert(!settings.allows("foreign"));
  assert(!settings.reconnect(100 + 300000));

  ArchiveWindow window;
  uint32_t now = UINT32_MAX - 90000;
  assert(!window.recent(now) && !window.reconnect(now));
  assert(!window.touch(now, "", true));
  assert(!window.touch(now, std::string(33, 'p'), true));
  assert(window.touch(now, "paired-A", true) && window.pairedOnly());
  assert(window.allows("paired-A") && !window.allows("paired-B"));
  for (size_t offset = 0; offset < 640 * 1024; offset += 300) {
    now += 370;
    assert(window.recent(now));
    if (offset == 90000) {
      now += 19500;
      assert(window.reconnect(now));
      assert(!window.touch(now, "paired-B", false));
    }
    assert(window.touch(now, "paired-A", false));
  }
  assert(window.reconnect(now + ArchiveWindow::idleMs - 1));
  assert(!window.reconnect(now + ArchiveWindow::idleMs));
  window.clear();
  assert(!window.pairedOnly() && !window.recent(now));
  assert(window.touch(now, "recordings-peer", false) && !window.pairedOnly());
  assert(window.reconnect(now + 100) && window.pairedOnly());
  assert(window.allows("recordings-peer") && !window.allows("paired-A"));
}

int main(int argc, char** argv) {
  assert(argc == 2);
  const std::filesystem::path fixture(argv[1]);
  if (!std::filesystem::create_directory(fixture)) return 1;
  const auto wav = (fixture / "note.wav").string();
  testWav(wav);
  testText(wav);
  testUsbControlReply();
  testUsbReplyFrame();
  testBluetoothArchiveWindow();
  // Remove only the generated large WAV after all read checks succeed.
  return std::filesystem::remove(wav) ? 0 : 1;
}
