#pragma once
#include <string>
#include <string_view>

inline std::string escapeViewerHtml(std::string_view value) {
  std::string out;
  for (const char character : value) {
    switch (character) {
      case '&': out += "&amp;"; break;
      case '<': out += "&lt;"; break;
      case '>': out += "&gt;"; break;
      case '"': out += "&quot;"; break;
      case '\'': out += "&#39;"; break;
      default: out += character; break;
    }
  }
  return out;
}

inline std::string escapeViewerHtml(const char* value) {
  return value ? escapeViewerHtml(std::string_view(value)) : std::string{};
}
