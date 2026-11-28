#pragma once

#include "settings.h"
#include "viewer_catalog.h"

inline const char* viewerText(ViewerId id) {
  return note_viewer::labels[note_viewer::languageIndex(palaUiLanguage().c_str())][static_cast<std::size_t>(id)];
}

inline const char* viewerLocale() {
  return note_viewer::locales[note_viewer::languageIndex(palaUiLanguage().c_str())];
}
