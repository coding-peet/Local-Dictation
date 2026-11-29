#pragma once

#include <Arduino.h>

#if PALA_STAGE3_DIAGNOSTICS
bool noteButtonDown(int pin);
void noteDiagnosticSpeechStarted();
void noteDiagnosticArchiveUnlink(unsigned count);
void noteDiagnosticArchiveCompleted(unsigned count);
void noteDiagnosticArchiveCutReady(bool restart);
#else
inline bool noteButtonDown(int pin) { return digitalRead(pin) == LOW; }
#endif
