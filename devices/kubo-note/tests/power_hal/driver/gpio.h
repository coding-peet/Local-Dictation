#pragma once
#include <cstdint>

using gpio_num_t = int;
constexpr int GPIO_INTR_DISABLE = 0;
constexpr int GPIO_MODE_OUTPUT = 2;
constexpr int GPIO_PULLDOWN_DISABLE = 0;
constexpr int GPIO_PULLUP_ENABLE = 1;

struct gpio_config_t {
  int intr_type;
  int mode;
  uint64_t pin_bit_mask;
  int pull_down_en;
  int pull_up_en;
};

int gpio_set_level(gpio_num_t pin, int level);
int gpio_config(const gpio_config_t* config);
#define ESP_ERROR_CHECK_WITHOUT_ABORT(call) (void)(call)
