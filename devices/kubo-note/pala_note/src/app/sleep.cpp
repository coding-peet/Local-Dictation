#include "Arduino.h"
#include "../../config.h"
#include "../../globals.h"
#include "../../types.h"
#include "sleep.h"
#include "archive_settings.h"
#include "record.h"
#include "ui.h"
#include "network.h"
#include "memory_telemetry.h"
#include "../../sounds.h"
#include "SD_MMC.h"
#include "driver/gpio.h"

extern "C" {
#include "../../src/audio/audio_bsp.h"
}

void resetActivity() {
  lastActivityMs = millis();
}

void releasePeripheralPowerHolds() {
  // The board constructor has already configured VBAT on, display and audio
  // off. Releasing a hold immediately exposes those output register values.
  gpio_deep_sleep_hold_dis();
  gpio_hold_dis(EPD_PWR_PIN);
  gpio_hold_dis(Audio_PWR_PIN);
  gpio_hold_dis(VBAT_PWR_PIN);
}

void enterUltraSleep() {
  {
    // Keep capture available throughout the final frame and radio teardown.
    RecordingWindow microphone;
    if (sleepInputPending()) { resetActivity(); return; }
    delay(50);
    if (sleepInputPending()) { resetActivity(); return; }
    const esp_err_t wakeResult = esp_sleep_enable_ext1_wakeup(
        (1ULL << BTN_PWR), ESP_EXT1_WAKEUP_ANY_LOW);
    if (wakeResult != ESP_OK) {
      Serial.printf("[Sleep] Wake configuration failed: %s\n", esp_err_to_name(wakeResult));
      resetActivity();
      return;
    }
    // The lock is a synchronous frame, completed or timed out before power off.
    showSleepLocked();
    if (sleepInputPending()) {
      cancelSleepFrame();
      return;
    }
    stopTransferMode();
  }
  // The window's destructor disarms an unclaimed capture. A worker that
  // already won the race remains pending and must keep the codec and SD.
  if (sleepInputPending()) {
    cancelSleepFrame();
    return;
  }
  audio_playback_set_vol(0);
  palaSoundSetEnabled(false);
  audio_prepare_sleep();

  // Flush/unmount storage before power domains are reduced. A wake is a full
  // boot, so the card and audio codec will be initialized again in setup().
#if PALA_STAGE3
  closeArchiveSettings();
#endif
  SD_MMC.end();

  board.POWEER_Audio_OFF();
  board.POWEER_EPD_OFF();

  // Keep the battery latch on for ESP32 EXT1 wake. Hardware power-off is a
  // different mode and requires the board's power-on gesture instead.
  board.VBAT_POWER_ON();

  gpio_hold_en(EPD_PWR_PIN);
  gpio_hold_en(Audio_PWR_PIN);
  gpio_hold_en(VBAT_PWR_PIN);
  gpio_deep_sleep_hold_en();

  // PWR is the board's dedicated hardware wake button. Keeping BOOT out of
  // the wake mask gives the device one unambiguous wake gesture and avoids
  // involving the ESP32-S3 strapping/download pin while the device sleeps.
  Serial.printf("[Sleep] Entering deep sleep; wake=PWR GPIO%d; idle=%lu ms\n",
                BTN_PWR, static_cast<unsigned long>(millis() - lastActivityMs));
  retainMemoryPeaksForSleep();
  esp_deep_sleep_start();
}
