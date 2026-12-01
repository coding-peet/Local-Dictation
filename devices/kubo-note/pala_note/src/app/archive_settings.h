#pragma once

#if PALA_STAGE3
#include "note_config.h"
#include "settings_errors.h"
#include <ArduinoJson.h>

const note_error::Message* readArchiveSettings(const String& op, JsonVariantConst request,
                                               NoteConfigTransport link, JsonDocument& result);
void expireArchiveSettings();
void closeArchiveSettings();
#endif
