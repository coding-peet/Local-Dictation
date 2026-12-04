#pragma once
#include <Arduino.h>

struct RecorderDateChoice {
  String plan, title, start, end;
  int minutes = -1;
};

bool decodeRecorderDateChoice(const String& wire, RecorderDateChoice& result);
bool selectRecorderCalendarDate(int note, const RecorderDateChoice& first,
                                const RecorderDateChoice& second, String& selected,
                                bool (*serviceConnection)() = nullptr);
