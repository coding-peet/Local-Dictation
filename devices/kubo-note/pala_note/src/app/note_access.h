#pragma once
#include "settings_errors.h"

#include "note_config.h"

extern const char kNoteWebIcon[];

bool noteAccessConfigured();
bool noteAccessPasswordRequired();
const note_error::Message* noteAccessSetPasswordRequired(bool required);
bool noteAccessSessionValid(NoteConfigTransport transport, const String& token, bool renew = true);
const note_error::Message* noteAccessLogin(NoteConfigTransport transport, const String& password, String& token);
void noteAccessLogout(NoteConfigTransport transport);
const note_error::Message* noteAccessSave(bool localUsb, const String& oldPassword, const String& password, const String& repeat);
bool noteAccessGuardHttp(WebServer& server);
void noteAccessHttp(WebServer& server);
