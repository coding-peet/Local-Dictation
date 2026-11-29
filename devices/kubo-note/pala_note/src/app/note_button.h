#pragma once

#include <Arduino.h>

#if PALA_STAGE3_DIAGNOSTICS
bool noteButtonDown(int pin);
void noteDiagnosticSpeechStarted();
#else
inline bool noteButtonDown(int pin) { return digitalRead(pin) == LOW; }
#endif
