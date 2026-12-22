#ifndef CONFIG_H
#define CONFIG_H

#define EPD_SPI_NUM        SPI2_HOST
#define ESP32_I2C_DEV_NUM  I2C_NUM_0

#define EPD_WIDTH  200
#define EPD_HEIGHT 200
#define LVGL_SPIRAM_BUFF_LEN (EPD_WIDTH * EPD_HEIGHT * 2)

/* EPD SPI pins */
#define EPD_DC_PIN    GPIO_NUM_10
#define EPD_CS_PIN    GPIO_NUM_11
#define EPD_SCK_PIN   GPIO_NUM_12
#define EPD_MOSI_PIN  GPIO_NUM_13
#define EPD_RST_PIN   GPIO_NUM_9
#define EPD_BUSY_PIN  GPIO_NUM_8


/* Power control pins */
#define EPD_PWR_PIN     GPIO_NUM_6
#define Audio_PWR_PIN   GPIO_NUM_42
#define VBAT_PWR_PIN    GPIO_NUM_17
#define BAT_ADC_PIN     4   // ADC1_CHANNEL_3 on ESP32-S3

#define BOOT_BUTTON_PIN GPIO_NUM_0
#define PWR_BUTTON_PIN  GPIO_NUM_18

/* Deep-sleep wake-up pin: the board's dedicated lower PWR button */
#define ext_wakeup_pin_1 GPIO_NUM_18

/* I2C bus */
#define ESP32_I2C_SDA_PIN GPIO_NUM_47
#define ESP32_I2C_SCL_PIN GPIO_NUM_48

/* LVGL tick timing */
#define EXAMPLE_LVGL_TICK_PERIOD_MS    5
#define EXAMPLE_LVGL_TASK_MAX_DELAY_MS 500
#define EXAMPLE_LVGL_TASK_MIN_DELAY_MS 100

/* I2C peripheral addresses */
#define I2C_RTC_DEV_Address        0x51
#define I2C_SHTC3_DEV_Address      0x70

/* Button GPIO aliases */
#define BTN_REC      0
#define BTN_PWR      18
#define PWR_HOLD_PIN 17

/* SD-MMC pins */
#define SD_CLK  39
#define SD_CMD  41
#define SD_D0   40

/* Audio */
#define SAMPLE_RATE  16000
#define REC_BUF      (8 * 1024)

/* Storage paths */
#ifndef PALA_STAGE3
#define PALA_STAGE3 0
#endif

#ifndef PALA_RECORDER_FIRST
#define PALA_RECORDER_FIRST 0
#endif

#define NOTES_DIR  "/notes"
#define INDEX_FILE "/notes/index.csv"

/* UI timing */
#define REC_HOLD_MS         320
#define COMPANION_HOLD_MS   3000UL
#define BTN_LONG_MS         600
#define BACKGROUND_IDLE_MS  8000UL
#define BACKGROUND_RETRY_MS 60000UL
#define TICKER_INTERVAL_MS  950

/* Battery warning */
#define BAT_CHECK_INTERVAL_MS  30000
#define BAT_LOW_THRESHOLD      15
#define BAT_RECOVER_THRESHOLD  20

/* Time & firmware */
#ifndef PALA_PRIVATE_DIAGNOSTICS
#define PALA_PRIVATE_DIAGNOSTICS 0
#endif
#ifndef PALA_STAGE3_DIAGNOSTICS
#define PALA_STAGE3_DIAGNOSTICS 0
#endif
#define LOCAL_TZ_RULE          "CET-1CEST,M3.5.0,M10.5.0/3"
#if PALA_RECORDER_FIRST
#undef PALA_NOTE_VERSION
#if PALA_STAGE3_DIAGNOSTICS
#define PALA_NOTE_VERSION "2.0.0-stage3-trial2-diag11"
#elif PALA_STAGE3_TRIAL
#define PALA_NOTE_VERSION "2.0.0-stage3-trial2"
#elif PALA_STAGE3
#define PALA_NOTE_VERSION "2.0.0-stage3-rc19"
#elif PALA_USB_CARD_SERVICE && PALA_STAGE2_BENCH && PALA_WIFI_TRIAL
#define PALA_NOTE_VERSION "2.0.0-recorder-msc6-wifi-ip"
#elif PALA_USB_CARD_SERVICE && PALA_STAGE2_BENCH && defined(PALA_TEST_BLE_FRAGMENT_GAP_MS)
#define PALA_NOTE_VERSION "2.0.0-recorder-msc4-ble-paced"
#elif PALA_USB_CARD_SERVICE
#define PALA_NOTE_VERSION "2.0.0-recorder-msc3"
#elif PALA_VFS_OWNER_TRACE && PALA_STORAGE_PROBE && PALA_STAGE2_BENCH && PALA_TEST_FIRST_WRITE_DELAY_MS == 6500
#define PALA_NOTE_VERSION "2.0.0-recorder-overlap1-stall6500"
#elif PALA_STORAGE_PROBE && PALA_STAGE2_BENCH && PALA_TEST_FIRST_WRITE_DELAY_MS == 6500
#define PALA_NOTE_VERSION "2.0.0-recorder-sdtrace1-stall6500"
#elif PALA_STAGE2_BENCH && PALA_TEST_FIRST_WRITE_DELAY_MS == 6500
#define PALA_NOTE_VERSION "2.0.0-recorder-periph1-stall6500"
#elif PALA_TEST_FIRST_WRITE_DELAY_MS
#define PALA_NOTE_VERSION "2.0.0-recorder-test4-stall6500"
#elif PALA_STAGE2_BENCH
#define PALA_NOTE_VERSION "2.0.0-recorder-stage2-qual2"
#elif PALA_WAV_TIMING
#define PALA_NOTE_VERSION "2.0.0-recorder-test4-timing4"
#else
#define PALA_NOTE_VERSION "2.0.0-recorder-periph1"
#endif
#endif
#ifndef PALA_NOTE_VERSION
#define PALA_NOTE_VERSION "2.0.0-rc43"
#endif
#define FIRMWARE_VERSION       "v" PALA_NOTE_VERSION
#define FW_VERSION             "v" PALA_NOTE_VERSION

#endif // CONFIG_H
