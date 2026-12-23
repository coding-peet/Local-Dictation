#include "speech_stream.h"
#include "pcm_resampler.h"
#ifndef PALA_SPEECH_STREAM_HOST_TEST
#include "record.h"
#include "settings.h"
#include "../../config.h"
#include "note_button.h"
#include "../../sounds.h"
#include "esp_heap_caps.h"
#endif
#include <algorithm>
#include <cstring>
#ifndef PALA_SPEECH_STREAM_HOST_TEST
extern "C" {
#include "../audio/audio_bsp.h"
}
#endif

bool PalaSpeechStream::begin() {
  // Keep the network's internal heap available for TLS.
  buffer = static_cast<uint8_t*>(heap_caps_malloc(kPcmStreamCapacity, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  if (!buffer) {
    capacity = kPcmStreamSmallCapacity;
    buffer = static_cast<uint8_t*>(heap_caps_malloc(capacity, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
  }
  if (!buffer) return false;
  cancelArmed = !noteButtonDown(BTN_REC);
  if (xTaskCreatePinnedToCore(worker, "speech-audio", 6144, this, 1, nullptr, 1) != pdPASS) {
    heap_caps_free(buffer); buffer = nullptr; return false;
  }
  return true;
}

bool PalaSpeechStream::ready() const {
  return pcmStreamAvailable(written.load(std::memory_order_acquire), read.load(std::memory_order_acquire)) >= kPcmStreamPrebuffer;
}
void PalaSpeechStream::start() { started.store(true, std::memory_order_release); }

bool PalaSpeechStream::pollButton(bool& armed, uint32_t& downSince) {
  if (failed || cancelled) return false;
  if (!noteButtonDown(BTN_REC)) {
    armed = true;
    downSince = 0;
  } else if (armed) {
    const uint32_t now = millis();
    if (!downSince) downSince = now;
    else if (now - downSince >= 20) {
      uint32_t edge;
      if (recordOnInterrupt && started && physicalRecordingPress(edge)) {
        uint32_t empty = 0;
        interruptedRecEdge.compare_exchange_strong(empty, edge);
      }
      cancelled = true;
      aborting = true;
      return false;
    }
  }
  return true;
}

bool PalaSpeechStream::poll() { return pollButton(cancelArmed, lowSince); }

bool PalaSpeechStream::put(char byte) {
  if (!poll()) return false;
  const uint32_t waitStarted = millis();
  uint32_t position = written.load(std::memory_order_relaxed);
  while (pcmStreamAvailable(position, read.load(std::memory_order_acquire)) >= capacity) {
    if (!poll() || millis() - waitStarted >= 5000UL) return false;
    delay(1);
  }
  if (failed || cancelled) return false;
  buffer[position % capacity] = static_cast<uint8_t>(byte);
  written.store(position + 1, std::memory_order_release);
  return true;
}

bool PalaSpeechStream::finish(bool complete) {
  if (!buffer) return false;
  if (!complete && !cancelled) { failed = true; aborting = true; }
  if (complete && !pcmStreamValid(written.load())) { failed = true; aborting = true; }
  ended.store(true, std::memory_order_release);
  // A valid short response must not wait forever for the prebuffer threshold.
  if (complete) start();
  // Worker exit is bounded by finite I2S writes; never free its storage early.
  while (!done.load(std::memory_order_acquire)) delay(1);
  heap_caps_free(buffer); buffer = nullptr;
  return cancelled || !failed;
}

void PalaSpeechStream::worker(void* context) {
  auto& stream = *static_cast<PalaSpeechStream*>(context);
  alignas(4) int16_t mono[512];
  int16_t stereo[1024];
  PalaPcmResampler resampler;
  uint32_t outputBytes = 0, underruns = 0;
  bool cancelArmed = !noteButtonDown(BTN_REC);
  uint32_t lowSince = 0;
  while (!stream.started && !stream.ended && !stream.aborting) vTaskDelay(pdMS_TO_TICKS(5));
  if (!stream.aborting) {
    audio_playback_set_vol(palaPlaybackVolume());
    vTaskDelay(pdMS_TO_TICKS(25));
    while (!stream.aborting && stream.pollButton(cancelArmed, lowSince)) {
      const uint32_t position = stream.read.load(std::memory_order_relaxed);
      const uint32_t available = pcmStreamAvailable(stream.written.load(std::memory_order_acquire), position);
      if (available < sizeof(mono) && !stream.ended) {
        // Rebuffer before sending another block; no truncated/duplicated PCM.
        ++underruns;
        memset(stereo, 0, sizeof(stereo));
        if (audio_playback_write(stereo, sizeof(stereo)) != 0) { stream.failed = true; stream.aborting = true; break; }
        continue;
      }
      const uint32_t bytes = std::min<uint32_t>(available & ~1U, sizeof(mono));
      if (!bytes) break;
      auto* destination = reinterpret_cast<uint8_t*>(mono);
      for (uint32_t i = 0; i < bytes; ++i) destination[i] = stream.buffer[(position + i) % stream.capacity];
      stream.read.store(position + bytes, std::memory_order_release);
      const int frames = resampler.convert(mono, bytes / 2, 1, true, stereo);
      const uint32_t output = frames * 4;
      if (output && audio_playback_write(stereo, output) != 0) { stream.failed = true; stream.aborting = true; break; }
#if PALA_STAGE3_TRIAL
      if (output && !outputBytes) Serial.printf("[S3] speech-start at=%lu\n", (unsigned long)millis());
#endif
#if PALA_STAGE3_DIAGNOSTICS
      if (output && !outputBytes && stream.recordOnInterrupt) noteDiagnosticSpeechStarted();
#endif
      outputBytes += output;
    }
    if (!stream.aborting && outputBytes) {
      memset(stereo, 0, sizeof(stereo));
      for (int i = 0; i < 3 && stream.pollButton(cancelArmed, lowSince); ++i)
        if (audio_playback_write(stereo, sizeof(stereo)) != 0) stream.failed = true;
      // A press can start inside the last blocking DMA write. The foreground
      // may already be joining this task and cannot debounce it for us.
      // Only a pending press waits, using the normal 20 ms debounce.
      while (stream.recordOnInterrupt && stream.pollButton(cancelArmed, lowSince) && lowSince)
        delay(1);
    }
    audio_playback_set_vol(0);
    audio_idle_suspend();
  }
#if PALA_STAGE3_TRIAL
  const uint32_t endedAt = millis();
#endif
  // Once playback releases the codec, the recorder can acquire PCM even if
  // the foreground is still closing the HTTP connection or the Wi-Fi radio.
  if (const uint32_t edge = stream.recPressEdge()) queuePriorityRecording(edge);
#if PALA_STAGE3_TRIAL
  if (outputBytes) Serial.printf("[S3] speech-end at=%lu cancelled=%u failed=%u\n",
                                (unsigned long)endedAt, unsigned(stream.cancelled.load()), unsigned(stream.failed.load()));
#endif
  Serial.printf("[Audio] stream output=%lu bytes rebuffer=%lu cancelled=%d failed=%d\n",
    (unsigned long)outputBytes, (unsigned long)underruns, stream.cancelled.load(), stream.failed.load());
  stream.done.store(true, std::memory_order_release);
  vTaskDelete(nullptr);
}
