#include "note_access.h"
#include "viewer_i18n.h"

#include <Preferences.h>
#include <WebServer.h>
#include <mbedtls/pkcs5.h>
#include <mbedtls/platform_util.h>

const char kNoteWebIcon[] =
    "<link rel='icon' type='image/png' href='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAJcEhZcwAADsMAAA7DAcdvqGQAAAHoSURBVFhHzZe/S8NAFMc7uunSxC1NCg6CCr3USsVf+AMtiBRxKAgWh9KpThYHFR2KiKAgSidR/wLHTuLYRejgHyFOHXU7uWhS+17O1/YS8cFnePfevffN5XLkIpH/ZrqRiukmO9JNVtMt9qpbNlekqVn2k6ipGYkJ2K/NdCuZFxN8igSGZtonhjHTB3tHNIsVYXJomHa1rblYds1i7ygxRKLx5HJLgMkuYELomKzmCXA2CUzwYT69xLNzq2i8R5qtFehw471dn/OPmys03itRIznoCkBBP/h91QGOu2SmMzy3uIbGpRipWKACul6hoAVQcQQl4K60wx8P9z0fNhgZneJ2YlYaJ6EEwILQfzmtOMsui5OoCqD8h/Iuf64co7oeUEB5Y5OfbRekBVV9WB8JEDv4twKqPqyPBMAJYftIAHxncIKqD+sjARBYoFufPJhUBcB3CuPijJgcX0B1PSgB1HeeX1nnpWxOGiehBAwNp53TzvWpBlQcQQmAUA3gKyEJWsBBbotfFopoXIoroNP/wa6fkKK1AqyBgj6go1QB8dBOc0eAaVdhwh9Q9wSIX2SfhJBhe54AYZpp3+Kk0Kij21G/MTbwdR9EyUFT9zafn33fD+s+ExVhDem9UGbiNqvH2awqsO5P+wTbO8uoEIZ+FgAAAABJRU5ErkJggg=='>";

namespace {
constexpr size_t kSaltBytes = 16;
constexpr size_t kHashBytes = 32;
constexpr size_t kTokenBytes = 24;
constexpr unsigned kPasswordRounds = 60000;
constexpr uint32_t kSessionMs = 15 * 60 * 1000;
constexpr char kRecordKey[] = "web_auth_v1";
constexpr char kOpenAccessKey[] = "allow_no_pw";
constexpr char kCookieName[] = "pala_note_session=";
// Keep the inline login script limited to this hash in the response policy.
constexpr char kLoginScript[] =
    "const password = document.getElementById('login-password');\n"
    "const eye = document.getElementById('login-eye');\n"
    "const show = eye.title;\n"
    "eye.hidden = false;\n"
    "eye.onclick = () => {\n"
    "  const visible = password.type === 'password';\n"
    "  password.type = visible ? 'text' : 'password';\n"
    "  const label = visible ? eye.dataset.hide : show;\n"
    "  eye.setAttribute('aria-pressed', String(visible));\n"
    "  eye.setAttribute('aria-label', label);\n"
    "  eye.title = label;\n"
    "};\n"
    "const content = document.getElementById('login-content');\n"
    "const progress = document.getElementById('login-progress');\n"
    "const pendingMessage = document.getElementById('login-status');\n"
    "document.getElementById('login-form').addEventListener('submit', event => {\n"
    "  if (content.hidden) {\n"
    "    event.preventDefault();\n"
    "    return;\n"
    "  }\n"
    "  if (password.type === 'text') eye.onclick();\n"
    "  content.hidden = true;\n"
    "  progress.hidden = false;\n"
    "  pendingMessage.textContent = pendingMessage.dataset.pending;\n"
    "});\n"
    "window.addEventListener('pageshow', event => {\n"
    "  if (!event.persisted || !content.hidden) return;\n"
    "  password.value = '';\n"
    "  progress.hidden = true;\n"
    "  content.hidden = false;\n"
    "  pendingMessage.textContent = '';\n"
    "});\n";

struct Credential {
  uint8_t salt[kSaltBytes];
  uint8_t hash[kHashBytes];
};
struct Session {
  String token;
  uint32_t lastSeen = 0;
};
Preferences prefs;
Credential credential{};
bool storageOpen = false;
bool configured = false;
bool passwordRequired = true;
Session webSession;
Session bluetoothSession;
uint8_t failedAttempts = 0;
uint32_t lastFailure = 0;

Session& sessionFor(NoteConfigTransport transport) {
  return transport == NoteConfigTransport::Web ? webSession : bluetoothSession;
}

bool openStorage() {
  if (!storageOpen) {
    storageOpen = prefs.begin("pala_access", false);
    if (storageOpen) passwordRequired = prefs.getUChar(kOpenAccessKey, 0) != 1;
    if (storageOpen && prefs.isKey(kRecordKey)) {
      configured = prefs.getBytesLength(kRecordKey) == sizeof(credential) &&
                   prefs.getBytes(kRecordKey, &credential, sizeof(credential)) == sizeof(credential);
    }
  }
  return storageOpen;
}

bool validPassword(const String& password) {
  if (password.length() < 8 || password.length() > 48) return false;
  for (size_t index = 0; index < password.length(); ++index) {
    const unsigned char ch = password[index];
    if (ch < 0x20 || ch > 0x7e) return false;
  }
  return true;
}

bool constantEqual(const void* first, const void* second, size_t size) {
  auto a = static_cast<const uint8_t*>(first);
  auto b = static_cast<const uint8_t*>(second);
  uint8_t difference = 0;
  for (size_t index = 0; index < size; ++index) difference |= a[index] ^ b[index];
  return difference == 0;
}

bool derive(const String& password, const uint8_t* salt, uint8_t* hash) {
  return mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256,
      reinterpret_cast<const uint8_t*>(password.c_str()), password.length(),
      salt, kSaltBytes, kPasswordRounds, kHashBytes, hash) == 0;
}

const note_error::Message* verifyPassword(const String& password) {
  if (!noteAccessConfigured()) return &note_error::ErrSetupPasswordPairedUsb;
  const uint32_t backoffMs = failedAttempts >= 5 ? 30000 : 1500;
  if (failedAttempts && millis() - lastFailure < backoffMs) return &note_error::ErrLoginBackoff;
  uint8_t hash[kHashBytes]{};
  const bool match = validPassword(password) && derive(password, credential.salt, hash) &&
                     constantEqual(hash, credential.hash, sizeof(hash));
  mbedtls_platform_zeroize(hash, sizeof(hash));
  if (match) {
    failedAttempts = 0;
    return nullptr;
  }
  if (failedAttempts < 5) ++failedAttempts;
  lastFailure = millis();
  return &note_error::ErrIncorrectPassword;
}

String newToken() {
  uint8_t bytes[kTokenBytes]{};
  String token;
  if (noteConfigRandom(bytes, sizeof(bytes)) && token.reserve(sizeof(bytes) * 2)) {
    for (uint8_t byte : bytes) {
      token += "0123456789abcdef"[byte >> 4];
      token += "0123456789abcdef"[byte & 15];
    }
  }
  mbedtls_platform_zeroize(bytes, sizeof(bytes));
  return token;
}

String cookieToken(const String& cookies) {
  int start = 0;
  while (start < static_cast<int>(cookies.length())) {
    const int end = cookies.indexOf(';', start);
    String cookie = end < 0 ? cookies.substring(start) : cookies.substring(start, end);
    cookie.trim();
    if (cookie.startsWith(kCookieName)) return cookie.substring(sizeof(kCookieName) - 1);
    if (end < 0) break;
    start = end + 1;
  }
  return {};
}

void sendLogin(WebServer& server, const note_error::Message* error = nullptr) {
  // Form navigation needs its same-origin Origin header for the write guard.
  String content = String("<!doctype html><html lang='") + viewerLocale() + "'><meta charset='utf-8'>"
      "<meta name='viewport' content='width=device-width,initial-scale=1'>"
      "<meta name='referrer' content='same-origin'><title>" + String(viewerText(ViewerId::NoteSignIn)) + "</title>"
      + kNoteWebIcon +
      "<style>"
      ":root{color-scheme:light dark;font:1em system-ui;--page:#fef7ff;--container:#f3edf7;--text:#1d1b20;--accent:#6750a4;--secondary-container:#e8def8}\n"
      "@media(prefers-color-scheme:dark){:root{--page:#141218;--container:#211f26;--text:#e6e0e9;--accent:#d0bcff;--secondary-container:#4a4458}}\n"
      "body{background:var(--page);color:var(--text)}\n"
      "[hidden]{display:none!important}\n"
      ".sign-in-progress{border-radius:1.5rem;padding:1rem}\n"
      ".sign-in-progress {\n"
      "  display: grid;\n"
      "  place-content: center;\n"
      "  justify-items: center;\n"
      "  gap: 1.15rem;\n"
      "  min-height: 10rem;\n"
      "  background: var(--container);\n"
      "  color: var(--text);\n"
      "  text-align: center;\n"
      "}\n"
      ".sign-in-track {\n"
      "  display: block;\n"
      "  width: min(15rem, 62vw);\n"
      "  height: 4px;\n"
      "  overflow: hidden;\n"
      "  border-radius: 999px;\n"
      "  background: var(--secondary-container);\n"
      "}\n"
      ".sign-in-track span {\n"
      "  display: block;\n"
      "  width: 38%;\n"
      "  height: 100%;\n"
      "  border-radius: inherit;\n"
      "  background: var(--accent);\n"
      "  animation: sign-in-travel 1.3s cubic-bezier(.4, 0, .2, 1) infinite;\n"
      "}\n"
      "@keyframes sign-in-travel {\n"
      "  from { transform: translateX(-105%); }\n"
      "  to { transform: translateX(275%); }\n"
      "}\n"
      "@media (prefers-reduced-motion: reduce) {\n"
      "  .sign-in-track span { animation: none; transform: translateX(80%); }\n"
      "}\n"
      "main{max-width:24rem;"
      "margin:8vh auto;padding:1.25rem}form,label{display:grid;gap:.75rem}input,button"
      "{font:inherit;padding:.65rem;border-radius:.55rem;border:1px solid GrayText}"
      "button{justify-self:start}.password{position:relative}.password input{box-sizing:border-box;"
      "width:100%;padding-right:3rem}.password button{position:absolute;right:.25rem;top:.15rem;"
      "bottom:.15rem;padding:0 .6rem;border:0;background:transparent;color:inherit;cursor:pointer}"
      ".password input::-ms-reveal{display:none}</style><main><div id='login-content'><h1>" + String(viewerText(ViewerId::SignInToNote)) + "</h1>";
  if (error) content += String("<p role='alert'>") + (palaUiLanguage() == "sk" ? error->slovak : error->english) + "</p>";
  if (noteAccessConfigured()) {
    content += String("<form id='login-form' method='post' action='/login'><label for='login-password'>") + viewerText(ViewerId::NotePassword) + "</label>"
                 "<div class='password'><input id='login-password' type='password' name='password' "
                 "minlength='8' maxlength='48' autocomplete='current-password' required autofocus>"
                 "<button id='login-eye' type='button' aria-controls='login-password' aria-label='" + String(viewerText(ViewerId::ShowPassword)) + "' "
                 "title='" + String(viewerText(ViewerId::ShowPassword)) + "' data-hide='" + viewerText(ViewerId::HidePassword) + "' aria-pressed='false' hidden>&#128065;&#65038;</button></div>"
                 "<button type='submit'>" + String(viewerText(ViewerId::SignIn)) + "</button></form></div>"
                 "<section id='login-progress' class='sign-in-progress' role='status' hidden>"
                 "<span class='sign-in-track' aria-hidden='true'><span></span></span>"
                 "<strong id='login-status' data-pending='" + viewerText(ViewerId::SigningIn) + "'></strong></section><script>";
    content += kLoginScript;
    content += "</script>";
  } else {
    content += String("<p>") + viewerText(ViewerId::SetTheNotePasswordInNoteSettings) + "</p></div>";
  }
  content += "</main>";
  server.sendHeader("Content-Security-Policy",
      "default-src 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; "
      "script-src 'sha256-Ilh/n4YQEq28W1I5RpAU4i4bvve/JKapXYArOpIglXA='");
  server.sendHeader("X-Frame-Options", "DENY");
  server.send(error ? 401 : 200, "text/html; charset=utf-8", content);
}

void redirectTo(WebServer& server, const char* path) {
  server.sendHeader("Location", path);
  server.send(303);
}
}  // namespace

bool noteAccessConfigured() {
  return openStorage() && configured;
}

bool noteAccessPasswordRequired() {
  return !openStorage() || passwordRequired;
}

const note_error::Message* noteAccessSetPasswordRequired(bool required) {
  if (!openStorage()) return &note_error::ErrPasswordStorageUnavailable;
  if (passwordRequired == required) return nullptr;
  const uint8_t open = required ? 0 : 1;
  if (prefs.putUChar(kOpenAccessKey, open) != sizeof(open) || prefs.getUChar(kOpenAccessKey, 0xff) != open)
    return &note_error::ErrPolicySaveFailed;
  passwordRequired = required;
  webSession = {};
  bluetoothSession = {};
  failedAttempts = 0;
  return nullptr;
}

bool noteAccessSessionValid(NoteConfigTransport transport, const String& token, bool renew) {
  if (transport == NoteConfigTransport::Usb || token.length() != kTokenBytes * 2) return false;
  auto& session = sessionFor(transport);
  if (session.token.length() != kTokenBytes * 2) return false;
  const uint32_t now = millis();
  if (now - session.lastSeen >= kSessionMs) {
    session = {};
    return false;
  }
  if (!constantEqual(session.token.c_str(), token.c_str(), kTokenBytes * 2)) return false;
  if (renew) session.lastSeen = now;
  return true;
}

const note_error::Message* noteAccessLogin(NoteConfigTransport transport, const String& password, String& token) {
  if (transport == NoteConfigTransport::Usb) return &note_error::ErrWirelessLoginOnly;
  if (const auto* error = verifyPassword(password)) return error;
  token = newToken();
  if (token.length() != kTokenBytes * 2) return &note_error::ErrSessionCreateFailed;
  sessionFor(transport) = {token, millis()};
  return nullptr;
}

void noteAccessLogout(NoteConfigTransport transport) {
  if (transport != NoteConfigTransport::Usb) sessionFor(transport) = {};
}

const note_error::Message* noteAccessSave(bool localUsb, const String& oldPassword, const String& password, const String& repeat) {
  if (!validPassword(password)) return &note_error::ErrPasswordFormat;
  if (password != repeat) return &note_error::ErrPasswordRepeat;
  if (!localUsb) {
    if (const auto* error = verifyPassword(oldPassword)) return error;
  }
  if (!openStorage()) return &note_error::ErrPasswordStorageUnavailable;
  Credential replacement{};
  const bool saved = noteConfigRandom(replacement.salt, sizeof(replacement.salt)) &&
                     derive(password, replacement.salt, replacement.hash) &&
                     prefs.putBytes(kRecordKey, &replacement, sizeof(replacement)) == sizeof(replacement);
  if (saved) {
    credential = replacement;
    configured = true;
    failedAttempts = 0;
    webSession = {};
    bluetoothSession = {};
  }
  mbedtls_platform_zeroize(&replacement, sizeof(replacement));
  return saved ? nullptr : &note_error::ErrPasswordSaveFailed;
}

bool noteAccessGuardHttp(WebServer& server) {
  server.sendHeader("Cache-Control", "no-store");
  if (!noteAccessPasswordRequired()) return true;
  const String uri = server.uri();
  if (uri == "/login" && (server.method() == HTTP_GET || server.method() == HTTP_POST)) return true;
  const bool passiveStatus = server.method() == HTTP_GET && uri == "/api/note-settings/status";
  if (noteAccessSessionValid(NoteConfigTransport::Web, cookieToken(server.header("Cookie")), !passiveStatus)) return true;
  if (uri.startsWith("/api/")) {
    server.send(401, "application/json; charset=utf-8",
        noteAccessConfigured()
        ? F("{\"ok\":false,\"access\":\"locked\",\"transport\":\"Wi-Fi\",\"errorCode\":\"ErrPasswordRequired\",\"error\":\"Enter the Note password.\"}")
        : F("{\"ok\":false,\"access\":\"setup\",\"transport\":\"Wi-Fi\",\"errorCode\":\"ErrSetupPasswordUsb\",\"error\":\"Set the Note password over USB.\"}"));
  } else {
    redirectTo(server, "/login");
  }
  return false;
}

void noteAccessHttp(WebServer& server) {
  server.on("/login", HTTP_GET, [&server]() {
    if (noteAccessPasswordRequired()) sendLogin(server);
    else redirectTo(server, "/");
  });
  server.on("/login", HTTP_POST, [&server]() {
    if (!noteAccessPasswordRequired()) { redirectTo(server, "/"); return; }
    String token;
    if (const auto* error = noteAccessLogin(NoteConfigTransport::Web, server.arg("password"), token)) {
      sendLogin(server, error);
      return;
    }
    server.sendHeader("Set-Cookie", String(kCookieName) + token + "; Path=/; HttpOnly; SameSite=Strict");
    redirectTo(server, "/");
  });
}
