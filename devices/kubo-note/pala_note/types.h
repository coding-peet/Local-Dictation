#pragma once
#include <vector>

typedef enum {
  STATE_IDLE,
  STATE_RECORDING,
  STATE_TRANSFER,
  STATE_ASKING,
  STATE_AGENDA,
  STATE_AQUARIUM
} AppState;

struct NoteEntry {
  int num;
  char tag[16];
  bool hasText;
#if PALA_STAGE3
  bool processing = false;
#endif
  uint16_t momentCount;
};
