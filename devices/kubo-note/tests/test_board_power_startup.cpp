// Link with pala_note/src/power/board_power_bsp.cpp and include tests/power_hal.
#include "driver/gpio.h"
#include "../pala_note/src/power/board_power_bsp.h"
#include <cstdio>

namespace {
constexpr int display = 6, audio = 42, battery = 17;
constexpr uint64_t bit(int pin) { return uint64_t{1} << pin; }
constexpr uint64_t rails = bit(display) | bit(audio) | bit(battery);

struct GpioState {
  uint64_t enabled = 0;
  uint64_t high = 0;
  bool held = false;
  bool batteryDropped = false;
  bool peripheralPoweredEarly = false;
} gpio;

void observeOutputs() {
  if (gpio.held) return;  // Sleep retains battery on and both peripherals off.
  const uint64_t drivenLow = gpio.enabled & ~gpio.high;
  if (drivenLow & bit(battery)) gpio.batteryDropped = true;
  if (drivenLow & (bit(display) | bit(audio))) gpio.peripheralPoweredEarly = true;
}

bool checkStartup(bool waking) {
  gpio = {};
  gpio.held = waking;
  board_power_bsp_t board(display, audio, battery);
  gpio.held = false;
  observeOutputs();

  const bool passed = (gpio.enabled & rails) == rails &&
                      !gpio.batteryDropped && !gpio.peripheralPoweredEarly;
  std::printf("%s: %s\n", waking ? "EXT1 wake" : "Cold boot", passed ? "PASS" : "FAIL");
  return passed;
}
}  // namespace

int gpio_set_level(gpio_num_t pin, int level) {
  if (level) gpio.high |= bit(pin);
  else gpio.high &= ~bit(pin);
  observeOutputs();
  return 0;
}

int gpio_config(const gpio_config_t* config) {
  if (config->mode == GPIO_MODE_OUTPUT) gpio.enabled |= config->pin_bit_mask;
  else gpio.enabled &= ~config->pin_bit_mask;
  observeOutputs();
  return 0;
}

int main() {
  const bool cold = checkStartup(false);
  const bool wake = checkStartup(true);
  return cold && wake ? 0 : 1;
}
