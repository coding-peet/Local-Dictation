R"PALAHTML(<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="referrer" content="no-referrer">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Note settings</title>
<style>
:root {
  color-scheme: light dark;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
  /* Local Dictation semantic colors from ThemeManager, in light and dark. */
  --page: #fef7ff;
  --card: #fffbfe;
  --container: #f3edf7;
  --text: #1d1b20;
  --muted: #49454f;
  --line: #cac4d0;
  --input-line: #79747e;
  --accent: #6750a4;
  --on-accent: #ffffff;
  --secondary-container: #e8def8;
  --on-secondary-container: #1d192b;
  --danger: #8c1d18;
  --success: #267340;
}
@media (prefers-color-scheme: dark) {
  :root {
    --page: #141218;
    --card: #1d1b20;
    --container: #211f26;
    --text: #e6e0e9;
    --muted: #cac4d0;
    --line: #49454f;
    --input-line: #938f99;
    --accent: #d0bcff;
    --on-accent: #381e72;
    --secondary-container: #4a4458;
    --on-secondary-container: #e8def8;
    --danger: #ffb4ab;
    --success: #75ca91;
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; background: var(--page); color: var(--text); line-height: 1.5; }
main { width: min(100% - 2rem, 48rem); margin: 2rem auto 3rem; }
header, .row { display: flex; align-items: center; justify-content: space-between; gap: .75rem; }
header { margin-bottom: 1rem; }
h1, h2 { line-height: 1.2; margin: 0; }
h1 { font-size: clamp(1.65rem, 4vw, 2.25rem); font-weight: 750; letter-spacing: -.025em; }
h2 { font-size: 1.35rem; margin-bottom: .85rem; }
section { background: var(--card); padding: clamp(.875rem, 3.2vw, 1.4rem); border: 1px solid var(--line); border-radius: 1.5rem; margin-bottom: .875rem; }
#trash-disclosure summary { cursor: pointer; }
#trash-disclosure summary h2 { display: inline-block; margin: 0; }
#trash-disclosure[open] summary { margin-bottom: .85rem; }
#viewer { color: var(--accent); font-weight: 650; }
p { margin: .25rem 0 .75rem; }
.muted { color: var(--muted); }
#status { margin: 0; }
#status:not(:empty) { margin: .25rem 0 .85rem; }
#status[data-error="true"], .danger { color: var(--danger); }
form, fieldset { display: grid; gap: .75rem; }
fieldset { border: 0; padding: 0; margin: 0; min-width: 0; }
#bridge-address-form, #bridge-order { margin-top: .85rem; }
#note-health { display: grid; gap: .45rem; margin: 0 0 .85rem; padding: 0 0 .85rem; border-bottom: 1px solid var(--line); }
#note-health dd { margin: 0; font-variant-numeric: tabular-nums; }
.weather-help { border-top: 1px solid var(--line); margin-top: .9rem; padding-top: .75rem; }
.weather-help summary { cursor: pointer; font-weight: 650; }
.weather-help[open] summary { margin-bottom: .5rem; }
.weather-icons { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 10.75rem), 1fr)); gap: .5rem; list-style: none; padding: 0; }
.weather-icons li { display: flex; align-items: center; gap: .4rem; margin: 0; padding: .25rem; min-width: 0; font-size: .9rem; }
.weather-icons img { flex: none; background: #fff; border-radius: 4px; image-rendering: pixelated; }
.setting-row {
  display: grid;
  grid-template-columns: min(15rem, 44%) minmax(0, 1fr);
  align-items: center;
  gap: .75rem;
}
#bridge-processing-form { margin-top: 1.15rem; padding-top: 1.15rem; border-top: 1px solid var(--line); }
#kubo-processing-fields, #legacy-processing-fields { display: grid; gap: .75rem; }
.setting-with-help, .bridge-codex-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: .75rem;
  align-items: center;
}
.bridge-codex-row p, #kubo-google-status { margin: 0; }
.bridge-codex-row button { white-space: nowrap; }
.bridge-switch-label { display: flex; justify-content: space-between; align-items: center; gap: .75rem; cursor: pointer; }
.bridge-switch { position: relative; flex: 0 0 3.25rem; height: 2rem; }
.bridge-switch input { position: absolute; inset: 0; margin: 0; min-height: 0; opacity: 0; cursor: pointer; }
.bridge-switch-track {
  display: block;
  height: 100%;
  border: 2px solid var(--input-line);
  border-radius: 999px;
  background: var(--container);
  pointer-events: none;
}
.bridge-switch-track::after {
  content: '';
  position: absolute;
  top: 50%;
  inset-inline-start: .45rem;
  transform: translateY(-50%);
  display: grid;
  place-items: center;
  width: 1rem;
  height: 1rem;
  border-radius: 50%;
  background: var(--input-line);
}
.bridge-switch input:checked + .bridge-switch-track { border-color: var(--accent); background: var(--accent); }
.bridge-switch input:checked + .bridge-switch-track::after {
  content: '\2713';
  inset-inline-start: auto;
  inset-inline-end: .2rem;
  width: 1.6rem;
  height: 1.6rem;
  background: var(--on-accent);
  color: var(--accent);
}
.bridge-switch input:focus-visible + .bridge-switch-track { outline: 2px solid var(--accent); outline-offset: 2px; }
.context-help { position: relative; }
.context-help[open] { z-index: 2; }
.context-help summary {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  color: var(--muted);
  cursor: pointer;
  list-style: none;
}
.context-help summary::-webkit-details-marker { display: none; }
.context-help summary:hover, .context-help[open] summary { background: var(--container); color: var(--text); }
.help-popup {
  position: absolute;
  z-index: 1;
  inset-inline-end: 0;
  margin: .25rem 0 0;
  width: min(22rem, calc(100vw - 4.5rem));
  padding: .7rem .85rem;
  border: 1px solid var(--input-line);
  border-radius: .7rem;
  background: var(--card);
  color: var(--text);
  font-size: .9rem;
  white-space: pre-line;
  box-shadow: 0 .35rem 1rem #0003;
}
label { display: grid; gap: .3rem; min-width: 0; font-weight: 550; }
input, select, button { font: inherit; min-height: 2.65rem; border-radius: .55rem; }
input, select { color: var(--text); background: var(--card); border: 1px solid var(--input-line); padding: .48rem .62rem; min-width: 0; width: 100%; }
button { cursor: pointer; border-radius: 999px; font-weight: 650; background: var(--card); border: 1px solid var(--line); color: var(--text); padding: .42rem .8rem; }
button:hover { border-color: var(--accent); }
:where(a, button, input, select, summary):focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
:where(button, input):disabled { opacity: .6; cursor: default; }
.primary { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
.actions { display: flex; flex-wrap: wrap; gap: .45rem; }
#recorder-archive { margin: .25rem 0 .75rem; justify-items: start; }
.archive-button {
  display: inline-flex;
  align-items: center;
  min-height: 3rem;
  max-width: 100%;
  padding: 0 .25rem;
  border: 0;
  background: transparent;
}
.archive-button > span {
  display: flex;
  align-items: center;
  min-height: 2.5rem;
  padding: .25rem 1rem;
  border-radius: 9999px;
  background: var(--secondary-container);
  color: var(--on-secondary-container);
  text-align: start;
}
.archive-button:hover > span {
  background: color-mix(in srgb, var(--secondary-container), var(--on-secondary-container) 8%);
}
.archive-button:active > span {
  background: color-mix(in srgb, var(--secondary-container), var(--on-secondary-container) 12%);
}
.form-footer { display: flex; align-items: center; flex-wrap: wrap; gap: .65rem 1rem; }
.password-feedback {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: .5rem;
  flex: 1 1 7rem;
  max-width: 24rem;
  min-width: 0;
  margin-inline-start: auto;
}
.password-feedback .help-popup { inset-block-end: calc(100% + .25rem); margin: 0; }
ul { margin: 0 0 .8rem; padding: 0; list-style: none; }
li { min-height: 3rem; border-bottom: 1px solid var(--line); padding: .35rem 0; }
li:last-child { border-bottom: 0; }
li span { overflow-wrap: anywhere; }
li .actions { flex-shrink: 0; }
#wifi-list { margin-bottom: 1.1rem; border-bottom: 1px solid var(--line); }
#wifi-list:empty { display: none; }
#display-pages-list .row { flex-wrap: wrap; }
#display-pages-list .actions { display: grid; grid-template-columns: repeat(2, 7.25rem); }
#display-pages-list button { width: 100%; padding-inline: .55rem; white-space: nowrap; }
.unsaved { margin: 0; font-size: .875rem; color: var(--danger); }
.password-entry { position: relative; min-width: 0; }
.password-entry input { padding-inline-end: 2.8rem; }
.password-entry input::-ms-reveal { display: none; }
#note-password-form[data-passwords-match="true"] :is(#note-password-new, #note-password-repeat) {
  border-color: var(--success);
}
.password-eye {
  position: absolute;
  inset: .2rem .3rem .2rem auto;
  width: 2.2rem;
  min-height: 0;
  padding: 0;
  border-color: transparent;
  color: var(--muted);
  background: transparent;
}
.password-eye[aria-pressed="true"] { color: var(--accent); background: var(--container); }
.password-strength { display: grid; gap: .25rem; font-size: .8rem; }
.strength-caption { color: var(--muted); }
.strength-caption strong:not(:empty)::before { content: " · "; }
.strength-track { height: .35rem; border-radius: 1rem; background: var(--line); overflow: hidden; }
.strength-track::before { content: ''; display: block; height: 100%; border-radius: inherit; }
.password-strength[data-strength="1"] .strength-track::before { width: 33%; background: #d34c4c; }
.password-strength[data-strength="2"] .strength-track::before { width: 66%; background: #c68e13; }
.password-strength[data-strength="3"] .strength-track::before { width: 100%; background: #3a9b62; }
.page-down { grid-column: 1; }
.page-up { grid-column: 2; }
.display-home { padding: .65rem .8rem; border-radius: .75rem; background: var(--container); }
.page-toggle { display: flex; align-items: center; gap: .5rem; }
.page-toggle input { width: 1.1rem; min-height: 1.1rem; margin: 0; accent-color: var(--accent); }
dialog { width: min(27rem, 100% - 2rem); color: var(--text); background: var(--card); border: 1px solid var(--line); border-radius: .9rem; padding: 1.15rem; }
dialog::backdrop { background: #0009; }
.pair-code { font: bold 2rem/1.25 ui-monospace, monospace; letter-spacing: .12em; }
dialog .actions { justify-content: end; }
@media (max-width: 32rem) {
  main { margin-top: 1.1rem; }
  .form-footer { gap: .55rem .65rem; }
  .bridge-codex-row button { max-width: 9rem; white-space: normal; }
  #display-pages-list .actions { grid-template-columns: repeat(2, 6.5rem); }
  #display-pages-list button { padding-inline: .35rem; }
}
@media (max-width: 25rem) {
  .setting-row { grid-template-columns: 1fr; gap: .3rem; }
}
</style>
</head>
<body>
<main>
<header>
  <div>
    <a id="viewer" href="/" hidden>Back to Note</a>
    <h1 id="settings-title"><span data-note-text="NoteSettings">Note settings</span></h1>
    <div id="connection" class="muted"></div>
  </div>
  <button id="refresh" type="button" hidden><span data-note-text="Refresh">Refresh</span></button>
</header>
<p id="status" role="status" aria-live="polite"></p>

<section id="access-login" hidden>
  <h2><span data-note-text="SignInToNote">Sign in to Note</span></h2>
  <p id="access-login-help" class="muted" hidden><span data-note-text="SetupPasswordUsb">Set the Note password over a paired USB connection.</span></p>
  <form id="access-login-form">
    <div class="setting-row">
      <label for="access-password"><span data-note-text="NotePassword">Note password</span></label>
      <div class="password-entry">
        <input id="access-password" type="password" minlength="8" maxlength="48" autocomplete="current-password" required>
        <button id="access-password-eye" type="button" class="password-eye" aria-controls="access-password" aria-label="Show password" title="Show password" aria-pressed="false"><span aria-hidden="true">&#128065;&#65038;</span></button>
      </div>
    </div>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SignIn">Sign in</span></button></div>
  </form>
</section>

<div id="settings-content" hidden>
<section id="note" hidden>
  <h2>Note</h2>
  <form id="recorder-archive" action="/archive" method="get" hidden>
    <button class="archive-button" type="submit"><span data-note-text="ArchiveRecordings">Archive recordings</span></button>
    <p id="archive-ble-hint" class="muted" hidden><span data-note-text="ArchiveBluetoothHint">Bluetooth transfers can be slow, especially for longer recordings.</span></p>
  </form>
  <dl id="note-health" hidden>
    <div id="note-battery-row" class="setting-row" hidden><dt><span data-note-text="Battery">Battery</span></dt><dd id="note-battery"></dd></div>
    <div id="note-sd-row" class="setting-row" hidden><dt><span data-note-text="SdCard">SD card</span></dt><dd id="note-sd"></dd></div>
    <div id="note-fw-row" class="setting-row" hidden><dt>Firmware</dt><dd id="note-fw"></dd></div>
    <div id="note-audio-row" class="setting-row" hidden><dt><span data-note-text="WaitingForTranscription">Waiting for transcription</span></dt><dd id="note-audio"></dd></div>
    <div id="note-delivery-row" class="setting-row" hidden><dt><span data-note-text="WaitingForDelivery">Waiting for delivery</span></dt><dd id="note-delivery"></dd></div>
    <div id="note-ram-row" class="setting-row" hidden><dt><span data-note-text="InternalRam">Internal RAM</span></dt><dd id="note-ram"></dd></div>
    <div id="note-psram-row" class="setting-row" hidden><dt>PSRAM</dt><dd id="note-psram"></dd></div>
  </dl>
  <form id="note-form">
    <label class="setting-row"><span data-note-text="DeviceName">Name</span> <input id="note-name" maxlength="12" required></label>
    <label class="setting-row"><span data-note-text="LanguageMenu">Interface language</span>
      <select id="note-language">
        <option value="en">English</option><option value="de">Deutsch</option>
        <option value="sk">Slovenčina</option><option value="cs">Čeština</option>
        <option value="fr">Français</option><option value="es">Español</option>
        <option value="it">Italiano</option><option value="pl">Polski</option>
        <option value="nl">Nederlands</option><option value="pt">Português</option>
        <option value="ru">Русский</option><option value="uk">Українська</option>
      </select>
    </label>
    <label class="setting-row" id="note-codex-limit-row" hidden><span data-note-text="CodexHomeLimit">Codex limit on Home</span>
      <select id="note-codex-limit">
        <option value="5h" data-note-text="FiveHourLimit">5 hours (weekly fallback)</option>
        <option value="weekly" data-note-text="Weekly">Weekly</option>
      </select>
    </label>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveNoteSettings">Save Note settings</span></button></div>
  </form>
  <details class="weather-help">
    <summary><span data-note-text="WeatherIcons">Weather icons</span></summary>
    <p class="muted"><span data-note-text="ForecastHelp">The forecast appears on the left of Home beside today's low and high.
      The Moon is on the right. A full Moon is an empty circle and a new Moon is solid black.
      White shows the illuminated part.</span></p>
    <!-- Icon pixels rendered from drawWeatherGlyph in the Note firmware. -->
    <ul class="weather-icons" aria-label="Weather icon legend" data-note-aria="WeatherLegend">
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAcElEQVR42pVSWw7AMAgSs/tfmX2sL6hNM3+aGhREwdCAJzJuMRH4HspPEETN5bQYXXo8u04ryn0QoTNEq1ZIVvIE0hGAOwdT6k7OxMoymss0orRBdFydlthNvHuaoasjqYtbd8tKtOy2OoKfF3Sy7gWh3iEnLxrYOwAAAABJRU5ErkJggg==" width="66" height="40" alt=""><span><span data-note-text="ClearSky">Clear</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAfUlEQVR42o2RQRLDMAgDV4z//2X1gJuCQ6bhYowFSLKMDIAgkyMCLADZmQwIDDlohEQee9MEiQoYIQs1gkZ0yqsL2IJqV+zOa4Y5ZkTbOfEJ/oX8cLksXqXSwl++q5ZuIPnHQ+OvWW+YvkfMP9+0jFbgylA3Nfl2mHRaAnwA0IMrISJFvrMAAAAASUVORK5CYII=" width="66" height="40" alt=""><span><span data-note-text="PartlyCloudy">Partly cloudy</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAZUlEQVR42p2RSxLAIAhDE8f7XzldOFY+rdKyUvKEIBQO0U4AergTgN4JDpWO8V0kpBqW4JTET06pp+N0ZJwyPNTy21cqQaNoSw0Mw5rTKiHW9+J2IOuRaZpbkd1q+JLNnH9m2cUFDAUbJDra6nEAAAAASUVORK5CYII=" width="66" height="40" alt=""><span><span data-note-text="Overcast">Overcast</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAKklEQVR42mP8z0AAMDFQroIFQjFikYLaz0gXd1DRL9i8M0T9gidaBo1fAOi/Bydb7eUaAAAAAElFTkSuQmCC" width="66" height="40" alt=""><span><span data-note-text="Fog">Fog</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAbElEQVR42pWRSw4AIQhDW+P9r9xZGEY+apQFMfCsBSmEIIBY6qktAAxMC7yEouEJWkvcaqyCWh3NkXPKdFHTb5+lAg3RVh5wDO+c3hLinuiHRQz75pFlmr8j/6tpJYc5N7Ow5ERQOb/t4yCBDyTMISUlr8Z+AAAAAElFTkSuQmCC" width="66" height="40" alt=""><span><span data-note-text="Rain">Rain</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAbUlEQVR42p1R0RKAIAyCzv//ZXpIG9pmXXviJhswKURxAG82eGlhAsDhK8aoWDDyojIIhmRLlPsrLw61jq8C7z6+MsSa0TYxMXkkVNwhUmSBNzl/ZOkiTHAwxOlvzZ/cqJ7YdkB307H5UFzWMU5ehSYfE/70XAAAAABJRU5ErkJggg==" width="66" height="40" alt=""><span><span data-note-text="Snow">Snow</span></span></li>
      <li><img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACEAAAAUCAAAAAAmOAutAAAAdUlEQVR42oWRSQ7AIAwDbcT/v+weSpS1lBMiQ+IBCmkRQD7apSwATMxKvITWIxK0kvjZY1rUtLVEISnLRXne7UcNepuuNgBkCtyT8mI7AofwB2hAfvXsdGDLyFcweFnFbenTGP2plvTPBbPLRbYSHSi27N+DB+67JSqqZ6hSAAAAAElFTkSuQmCC" width="66" height="40" alt=""><span><span data-note-text="Thunderstorm">Thunderstorm</span></span></li>
    </ul>
    <p class="muted"><span data-note-text="RainHelp">Drizzle, freezing rain and rain showers use Rain. Without a
      forecast for today, the weather icon and temperatures are blank.</span></p>
  </details>
</section>

<section id="wireless-radios" hidden>
  <h2><span data-note-text="Wireless">Wireless connections</span></h2>
  <form id="radios-form">
    <label class="bridge-switch-label setting-row">
      <span><span data-note-text="EnableWifi">Enable Wi-Fi</span></span>
      <span class="bridge-switch">
        <input id="wifi-enabled" type="checkbox" role="switch" aria-describedby="radios-hint">
        <span class="bridge-switch-track" aria-hidden="true"></span>
      </span>
    </label>
    <label class="bridge-switch-label setting-row">
      <span><span data-note-text="EnableBt">Enable Bluetooth</span></span>
      <span class="bridge-switch">
        <input id="bluetooth-enabled" type="checkbox" role="switch" aria-describedby="radios-hint">
        <span class="bridge-switch-track" aria-hidden="true"></span>
      </span>
    </label>
    <p id="radios-hint" class="muted"><span data-note-text="RadioHelp">Turning off the current connection closes it. USB can turn either radio back on.</span></p>
    <div class="actions"><button type="submit" class="primary"><span data-note-text="SaveWireless">Save wireless connections</span></button></div>
  </form>
</section>

<section id="wireless-priority" hidden>
  <h2><span data-note-text="SyncPriority">Sync connection priority</span></h2>
  <form id="wireless-form">
    <div class="setting-row">
      <label for="wireless-choice"><span data-note-text="PreferredWireless">Preferred wireless connection</span></label>
      <div class="setting-with-help">
        <select id="wireless-choice" aria-describedby="wireless-hint">
          <option value="wifi" data-note-text="WifiFirst">Wi-Fi first</option>
          <option value="bluetooth" data-note-text="BtFirst">Bluetooth first</option>
        </select>
        <details class="context-help">
          <summary aria-label="About sync priority" data-note-aria="AboutPriority">&#9432;</summary>
          <p id="wireless-hint" class="help-popup"><span data-note-text="PriorityHelp">USB has first priority. This setting controls wireless recording sync.</span></p>
        </details>
      </div>
    </div>
    <div class="actions"><button type="submit" class="primary"><span data-note-text="SavePriority">Save priority</span></button></div>
  </form>
</section>

<section id="wifi">
  <h2><span data-note-text="WifiNetworks">Wi-Fi networks</span></h2>
  <p id="wifi-unavailable" class="muted"><span data-note-text="ConnectForWifi">Connect the Note and select Refresh to manage its Wi-Fi networks.</span></p>
  <p id="wifi-empty" class="muted" hidden><span data-note-text="NoNetworks">No saved networks.</span></p>
  <ul id="wifi-list"></ul>
  <form id="wifi-form">
    <fieldset id="wifi-fields" disabled>
      <label class="setting-row"><span data-note-text="NetworkName">Network name (SSID)</span> <input id="wifi-name" maxlength="32" required autocomplete="off" spellcheck="false"></label>
      <div class="setting-row">
        <label for="wifi-secret"><span data-note-text="Password">Password</span></label>
        <div class="password-entry">
          <input id="wifi-secret" type="password" maxlength="63" autocomplete="new-password" aria-describedby="wifi-password-hint wifi-secret-strength-label">
          <button id="wifi-secret-eye" type="button" class="password-eye" aria-controls="wifi-secret" aria-label="Show password" title="Show password" aria-pressed="false"><span aria-hidden="true">&#128065;&#65038;</span></button>
        </div>
      </div>
      <p id="wifi-password-hint" class="muted" hidden><span data-note-text="KeepPassword">Leave the password blank when editing a network to keep its saved password.</span></p>
      <div class="form-footer">
        <button class="primary" type="submit"><span data-note-text="SaveNetwork">Save network</span></button>
        <div class="password-feedback">
          <div id="wifi-secret-strength" class="password-strength" data-strength="0">
            <span class="strength-track" aria-hidden="true"></span>
            <span class="strength-caption"><span data-note-text="Strength">Strength</span> <strong id="wifi-secret-strength-label" role="status"></strong></span>
          </div>
          <details class="context-help">
            <summary aria-label="How password strength is estimated" data-note-aria="AboutStrength">&#9432;</summary>
            <p id="wifi-secret-strength-help" class="help-popup"></p>
          </details>
        </div>
      </div>
    </fieldset>
  </form>
</section>

<section id="pairing" hidden>
  <h2><span data-note-text="PairedDevices">Paired devices</span></h2>
  <p id="peer-empty" class="muted" hidden><span data-note-text="NoPairedDevices">No paired devices.</span></p>
  <ul id="peer-list"></ul>
  <p id="pair-help" class="muted"><span data-note-text="FollowNotePrompt">Follow the confirmation shown on the Note.</span></p>
  <div id="pair-actions" class="actions">
    <button id="pair-usb" type="button"><span data-note-text="PairUsb">Pair over USB</span></button>
    <button id="pair-ble" type="button"><span data-note-text="PairBt">Pair over Bluetooth</span></button>
  </div>
  <button id="pair-enable" type="button" hidden><span data-note-text="EnablePairing">Enable Bluetooth pairing</span></button>
</section>

<section id="sync-timing" hidden>
  <h2><span data-note-text="RecordingSync">Recording sync</span></h2>
  <form id="sync-timing-form">
    <div class="setting-row">
      <label for="sync-mode"><span data-note-text="AutoSync">Automatic sync</span></label>
      <div class="setting-with-help">
        <select id="sync-mode" aria-describedby="sync-mode-hint">
          <option value="0" data-note-text="BeforeSleep">Before sleep (default)</option>
          <option value="1" data-note-text="OnWake">Immediately on wake</option>
          <option value="2" data-note-text="AfterRecording">After recording</option>
          <option value="3" data-note-text="ManualOnly">Manual only</option>
        </select>
        <details class="context-help">
          <summary aria-label="About recording sync" data-note-aria="AboutSync">&#9432;</summary>
          <p id="sync-mode-hint" class="help-popup"><span data-note-text="ManualSyncHelp">To sync manually, tap the upper button three times on Home.</span></p>
        </details>
      </div>
    </div>
    <div class="actions"><button type="submit" class="primary"><span data-note-text="SaveTiming">Save sync timing</span></button></div>
  </form>
</section>

<section id="developer-mode" hidden>
  <h2 data-note-text="DeveloperMode">Developer mode</h2>
  <form id="developer-mode-form">
    <label class="page-toggle">
      <input id="developer-mode-enabled" type="checkbox" aria-describedby="developer-mode-hint">
      <span data-note-text="EnableDeveloperMode">Enable developer mode</span>
    </label>
    <p id="developer-mode-hint" class="muted" data-note-text="DeveloperModeHelp">Allows USB diagnostics, test button presses and direct access to the SD card.</p>
    <div class="actions"><button type="submit" class="primary"><span data-note-text="SaveDeveloperMode">Save developer mode</span></button></div>
  </form>
</section>

<section id="restart-note" hidden>
  <h2><span data-note-text="RestartDevice">Restart Note</span></h2>
  <p id="restart-status" class="muted" aria-live="polite"></p>
  <p id="restart-estimate" class="muted"><span data-note-text="AuditHelp">The storage check may take a long time. Recording is unavailable until it finishes.</span></p>
  <div class="actions">
    <button type="button" id="restart-normal"><span data-note-text="Restart">Restart</span></button>
    <button type="button" id="restart-audit"><span data-note-text="RestartAudit">Restart and check storage</span></button>
  </div>
</section>

<section id="display-pages" hidden>
  <h2><span data-note-text="DisplayPages">Display pages</span></h2>
  <p class="muted"><span data-note-text="NavigationHelp">Tap the upper button to move up through enabled pages.
    Tap the lower button to return to Home from any display page.</span></p>
  <form id="display-pages-form">
    <fieldset id="display-pages-fields">
      <ul id="display-pages-list"></ul>
      <div class="row display-home"><strong data-note-text="Home">Home</strong><span class="muted" data-note-text="BottomPage">Always on bottom</span></div>
      <label class="page-toggle" id="page-wrap-field" hidden>
        <input id="page-wrap" type="checkbox"> <span data-note-text="WrapHome">Return to Home after the top page</span>
      </label>
      <div class="actions"><button type="submit" class="primary"><span data-note-text="SavePages">Save display pages</span></button></div>
    </fieldset>
  </form>
</section>

<section id="sleep-timeout" hidden>
  <h2><span data-note-text="SleepTimeout">Sleep timeout</span></h2>
  <form id="sleep-form">
    <fieldset id="sleep-fields">
      <label class="setting-row" for="sleep-minutes"><span data-note-text="IdleMinutes">Idle minutes</span>
        <input id="sleep-minutes" type="number" min="1" max="99" step="1" required aria-describedby="sleep-status">
      </label>
      <p id="sleep-status" class="muted"></p>
      <div class="actions">
        <button type="submit" class="primary"><span data-note-text="SaveTimeout">Save timeout</span></button>
        <button type="button" id="sleep-default"><span data-note-text="Default">Default</span></button>
      </div>
    </fieldset>
  </form>
</section>

<section id="bridge" hidden>
  <h2>Bridge</h2>
  <form id="bridge-form" hidden>
    <label class="setting-row"><span data-note-text="BridgeName">Bridge name</span> <input id="bridge-name" maxlength="24"></label>
    <label class="setting-row"><span data-note-text="WeatherLocation">Weather location</span> <input id="weather-location" maxlength="120" placeholder="City, country code"></label>
    <label class="setting-row"><span data-note-text="HolidayCountry">Holiday country</span> <select id="holiday-country">
      <option value="SK" data-note-text="Slovakia">Slovakia</option>
      <option value="CZ" data-note-text="Czechia">Czechia</option>
    </select></label>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveBridge">Save Bridge settings</span></button></div>
  </form>
  <form id="bridge-processing-form" hidden>
    <div class="setting-with-help">
      <label class="bridge-switch-label">
        <span id="processing-label"><span data-note-text="DeliverTranscripts">Deliver transcripts</span></span>
        <span class="bridge-switch">
          <input id="kubo-processing" type="checkbox" role="switch" aria-describedby="kubo-processing-hint">
          <span class="bridge-switch-track" aria-hidden="true"></span>
        </span>
      </label>
      <details class="context-help">
        <summary id="processing-help" aria-label="About transcript delivery" data-note-aria="TranscriptDeliveryInfo">&#9432;</summary>
        <p id="kubo-processing-hint" class="help-popup"><span data-note-text="RoutingHelp">Route saved transcripts to Google Tasks. Local transcription and the archive work independently.</span></p>
      </details>
    </div>
    <div id="kubo-processing-fields" hidden>
      <label class="setting-row"><span data-note-text="DefaultTasksList">Default Google Tasks list</span> <input id="kubo-task-list" maxlength="120" placeholder="Notes"></label>
      <div id="legacy-processing-fields">
        <label class="setting-row"><span data-note-text="CalendarId">Personal Google Calendar ID</span> <input id="kubo-calendar" maxlength="240" placeholder="primary" spellcheck="false"></label>
        <div class="bridge-codex-row">
          <p class="muted"><span data-note-text="RunCommand">Run</span> <code>codex login</code> <span data-note-text="CodexReason">for note recognition and sorting.</span></p>
          <button id="kubo-check-login" type="button"><span data-note-text="CheckCodex">Check Codex sign-in</span></button>
        </div>
      </div>
      <p id="kubo-google-status" class="muted"></p>
    </div>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveProcessing">Save processing parameters</span></button></div>
  </form>
  <form id="bridge-address-form" hidden>
    <div class="setting-row">
      <label for="bridge-address"><span data-note-text="FallbackIp">Fallback IPv4 address</span></label>
      <div class="setting-with-help">
        <input id="bridge-address" maxlength="21" autocomplete="off" spellcheck="false" aria-describedby="bridge-address-hint">
        <details class="context-help">
          <summary aria-label="About the fallback Bridge address" data-note-aria="AboutFallback">&#9432;</summary>
          <p id="bridge-address-hint" class="help-popup"><span data-note-text="IpHelp">Leave blank to use automatic discovery. Enter the private IPv4 address of the legacy or sole Wi-Fi Bridge. Include a port if needed, for example 192.168.1.31:8443.</span></p>
        </details>
      </div>
    </div>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveAddress">Save address</span></button></div>
  </form>
  <div id="bridge-order" hidden>
    <p class="muted"><span data-note-text="BridgeOrderHelp">The Note tries the last working Bridge first, then this order.</span></p>
    <ul id="bridge-list"></ul>
    <button id="save-order" class="primary" type="button"><span data-note-text="SaveOrder">Save order</span></button>
  </div>
</section>

<section id="note-password" hidden>
  <h2><span data-note-text="NotePassword">Note password</span></h2>
  <p id="note-password-open" class="muted" hidden><span data-note-text="ProtectionOff">Password protection is off.</span></p>
  <form id="note-protection-form" hidden>
    <label class="bridge-switch-label setting-row">
      <span><span data-note-text="RequirePassword">Require password</span></span>
      <span class="bridge-switch">
        <input id="note-protection" type="checkbox" role="switch" aria-describedby="note-protection-help">
        <span class="bridge-switch-track" aria-hidden="true"></span>
      </span>
    </label>
    <p id="note-protection-help" class="muted"><span data-note-text="ProtectionScope">Applies to Web Companion and Bluetooth settings.</span></p>
    <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveProtection">Save protection</span></button></div>
  </form>
  <form id="note-password-form">
    <div class="setting-row">
      <label for="note-password-old"><span data-note-text="CurrentPassword">Current password</span></label>
      <div class="password-entry">
        <input id="note-password-old" type="password" maxlength="48" autocomplete="current-password">
        <button id="note-password-old-eye" type="button" class="password-eye" aria-controls="note-password-old" aria-label="Show password" title="Show password" aria-pressed="false"><span aria-hidden="true">&#128065;&#65038;</span></button>
      </div>
    </div>
    <div class="setting-row">
      <label for="note-password-new"><span data-note-text="NewPassword">New password</span></label>
      <div class="password-entry">
        <input id="note-password-new" type="password" minlength="8" maxlength="48" autocomplete="new-password" aria-describedby="note-password-new-strength-label" required>
        <button id="note-password-new-eye" type="button" class="password-eye" aria-controls="note-password-new" aria-label="Show password" title="Show password" aria-pressed="false"><span aria-hidden="true">&#128065;&#65038;</span></button>
      </div>
    </div>
    <div class="setting-row">
      <label for="note-password-repeat"><span data-note-text="RepeatPassword">Repeat new password</span></label>
      <div class="password-entry">
        <input id="note-password-repeat" type="password" minlength="8" maxlength="48" autocomplete="new-password" required>
        <button id="note-password-repeat-eye" type="button" class="password-eye" aria-controls="note-password-repeat" aria-label="Show password" title="Show password" aria-pressed="false"><span aria-hidden="true">&#128065;&#65038;</span></button>
      </div>
    </div>
    <div class="form-footer">
      <div class="actions">
        <button class="primary" type="submit"><span data-note-text="SavePassword">Save password</span></button>
        <button id="note-password-logout" type="button"><span data-note-text="SignOut">Sign out</span></button>
      </div>
      <div class="password-feedback">
        <div id="note-password-new-strength" class="password-strength" data-strength="0">
          <span class="strength-track" aria-hidden="true"></span>
          <span class="strength-caption"><span data-note-text="Strength">Strength</span> <strong id="note-password-new-strength-label" role="status"></strong></span>
        </div>
        <details class="context-help">
          <summary aria-label="How password strength is estimated" data-note-aria="AboutStrength">&#9432;</summary>
          <p id="note-password-new-strength-help" class="help-popup"></p>
        </details>
      </div>
    </div>
  </form>
</section>

<section id="trash" hidden>
  <details id="trash-disclosure">
    <summary><h2><span data-note-text="Trash">Trash</span></h2></summary>
    <p id="trash-count" class="muted" role="status"><span data-note-text="ReadingTrash">Reading Trash…</span></p>
    <ul id="trash-list"></ul>
    <div class="actions">
      <button id="trash-more" type="button" hidden><span data-note-text="ShowMore">Show more</span></button>
      <button id="trash-empty" class="danger" type="button" hidden><span data-note-text="EmptyTrash">Empty Trash…</span></button>
    </div>
    <form id="trash-retention-form">
      <label class="setting-row"><span data-note-text="RetentionDays">Retention (days)</span>
        <input id="trash-days" type="number" min="1" max="3650" step="1" value="90" required>
      </label>
      <div class="actions"><button class="primary" type="submit"><span data-note-text="SaveRetention">Save retention</span></button></div>
    </form>
  </details>
</section>

<section id="memories" hidden>
  <h2><span data-note-text="MoveAllHeading">Move all recordings to Trash</span></h2>
  <p><span data-note-text="MoveAllHelp">Move all recordings, their transcripts and associated memories to Trash on the Note.</span></p>
  <form id="move-all-form" action="/memories/delete-all" method="post">
    <label class="setting-row"><span data-note-text="TypeMove">Type MOVE ALL to confirm</span>
      <input id="move-all-confirmation" name="confirmation" required pattern="MOVE ALL" autocomplete="off" spellcheck="false">
    </label>
    <div class="actions"><button class="danger" type="submit"><span data-note-text="MoveAll">Move all to Trash</span></button></div>
  </form>
</section>
</div>

<dialog id="trash-dialog" aria-labelledby="trash-dialog-title">
  <form id="trash-empty-form">
    <h2 id="trash-dialog-title"><span data-note-text="EmptyQuestion">Empty Trash?</span></h2>
    <p><span data-note-text="DeleteHelp">Trashed recordings, transcripts and associated memories will be permanently deleted from this Note.</span></p>
    <label><span data-note-text="TypeEmpty">Type EMPTY TRASH to confirm</span>
      <input id="trash-confirmation" required pattern="EMPTY TRASH" autocomplete="off" spellcheck="false">
    </label>
    <div class="actions">
      <button id="trash-cancel" type="button" autofocus><span data-note-text="Cancel">Cancel</span></button>
      <button class="danger" type="submit"><span data-note-text="PermanentDelete">Permanently delete</span></button>
    </div>
  </form>
</dialog>

<dialog id="pair-dialog" aria-labelledby="pair-title">
  <h2 id="pair-title"><span data-note-text="PairNote">Pair Note</span></h2>
  <p id="pair-prompt"></p>
  <p id="pair-code" class="pair-code" aria-live="polite" hidden></p>
  <div class="actions">
    <button id="pair-cancel" type="button" autofocus><span data-note-text="Cancel">Cancel</span></button>
    <button id="pair-match" class="primary" type="button" hidden><span data-note-text="CodesMatch">Codes match</span></button>
  </div>
</dialog>
<dialog id="confirm" aria-labelledby="confirm-title">
  <form method="dialog">
    <h2 id="confirm-title"><span data-note-text="RemoveQuestion">Remove?</span></h2>
    <p id="confirm-text"></p>
    <div class="actions">
      <button value="cancel" autofocus><span data-note-text="Cancel">Cancel</span></button>
      <button class="danger" value="remove"><span data-note-text="Remove">Remove</span></button>
    </div>
  </form>
</dialog>
</main>
<script>
'use strict';
// BEGIN generated Note settings translations
const webId = {"AboutFallback": 0, "AboutPriority": 1, "AboutStrength": 2, "AboutSync": 3, "AddressSaved": 4, "AfterRecording": 5, "ArchiveBluetoothHint": 6, "ArchiveRecordings": 7, "AuditEstimate": 8, "AuditHelp": 9, "AuditSummary": 10, "AuditUnavailable": 11, "AutoSync": 12, "BackToNote": 13, "Battery": 14, "BeforeSleep": 15, "BottomPage": 16, "BridgeName": 17, "BridgeOrderHelp": 18, "BridgeProcessingSaved": 19, "BridgeSaved": 20, "BtFirst": 21, "BtRefresh": 22, "CalendarId": 23, "CalendarSignin": 24, "Cancel": 25, "Catalog": 26, "CheckCodex": 27, "CheckIncomplete": 28, "CheckTrash": 29, "CheckUsb": 30, "CheckedNotes": 31, "CheckingCodex": 32, "ClearSky": 33, "CodesMatch": 34, "CodexHomeLimit": 35, "CodexReason": 36, "CodexSignedIn": 37, "Configured": 38, "ConfirmCode": 39, "ConfirmIfPrompted": 40, "ConnectCable": 41, "ConnectForWifi": 42, "ConnectOrPair": 43, "Connected": 44, "ConnectedVia": 45, "CurrentMonth": 46, "CurrentPassword": 47, "Czechia": 48, "Default": 49, "DefaultTasksList": 50, "DeleteHelp": 51, "DeliverTranscripts": 52, "DeveloperMode": 53, "DeveloperModeHelp": 54, "DeveloperModeSaved": 55, "DeviceName": 56, "Disconnected": 57, "DisplayPages": 58, "DownNamed": 59, "Edit": 60, "Emptied": 61, "EmptyBin": 62, "EmptyFailed": 63, "EmptyPartial": 64, "EmptyQuestion": 65, "EmptyTrash": 66, "Emptying": 67, "EnableBt": 68, "EnableDeveloperMode": 69, "EnablePairing": 70, "EnableWifi": 71, "ErrAuthenticateFirst": 72, "ErrAuthenticationOrConnectionFailed": 73, "ErrBluetoothEnrollmentFailed": 74, "ErrBluetoothPairNoReply": 75, "ErrBluetoothRequestTooLarge": 76, "ErrBluetoothRuntimeMissing": 77, "ErrBluetoothTransferFailed": 78, "ErrBluetoothUnavailable": 79, "ErrBridgeNameMissing": 80, "ErrBridgeNameTooLong": 81, "ErrBridgeOrderSaveFailed": 82, "ErrBridgePortRequired": 83, "ErrCalendarIdRequired": 84, "ErrCertificateNeedsPem": 85, "ErrCertificateOffset": 86, "ErrCertificateRejected": 87, "ErrCertificateUploadUnavailable": 88, "ErrCertificateWriteFailed": 89, "ErrChoosePairTransport": 90, "ErrChooseProcessingMode": 91, "ErrCodexLoginRequired": 92, "ErrConfirmEmptyTrash": 93, "ErrConfirmPairCode": 94, "ErrConnectTasksList": 95, "ErrCreateTicketFailed": 96, "ErrDeveloperSaveFailed": 97, "ErrDeveloperUsbRequired": 98, "ErrDeviceBusy": 99, "ErrDeviceSaveFailed": 100, "ErrDeviceTicketExpired": 101, "ErrEmptyTrashFailed": 102, "ErrEnrollmentNeedsApproval": 103, "ErrFirmwareNoReply": 104, "ErrIncorrectPassword": 105, "ErrInvalidAuditReport": 106, "ErrInvalidBridgeCertificate": 107, "ErrInvalidBridgeOrder": 108, "ErrInvalidCertificateChunk": 109, "ErrInvalidCertificateEnding": 110, "ErrInvalidCodexLimit": 111, "ErrInvalidDeviceRequest": 112, "ErrInvalidDisplayPages": 113, "ErrInvalidField": 114, "ErrInvalidHolidayCountry": 115, "ErrInvalidIdentityFile": 116, "ErrInvalidLocalSettings": 117, "ErrInvalidPage": 118, "ErrInvalidPageIndex": 119, "ErrInvalidPageList": 120, "ErrInvalidPairReceipt": 121, "ErrInvalidPairTicket": 122, "ErrInvalidPairingFile": 123, "ErrInvalidPasswordPolicy": 124, "ErrInvalidPeer": 125, "ErrInvalidPrivateAddress": 126, "ErrInvalidProcessingMode": 127, "ErrInvalidRequest": 128, "ErrInvalidRequestSignature": 129, "ErrInvalidRestartMode": 130, "ErrInvalidSession": 131, "ErrInvalidSettingsReply": 132, "ErrInvalidSleepTimeout": 133, "ErrInvalidSyncMode": 134, "ErrInvalidTrashIndex": 135, "ErrInvalidTrashReply": 136, "ErrLoginBackoff": 137, "ErrMissingRequestHeader": 138, "ErrMultipleUsbNotes": 139, "ErrOpenFromLocalDictation": 140, "ErrOpenNoteAddress": 141, "ErrPageSaveFailed": 142, "ErrPairAlreadyActive": 143, "ErrPairCancelledOrExpired": 144, "ErrPairCodeUnconfirmed": 145, "ErrPairIncomplete": 146, "ErrPairNotFinished": 147, "ErrPairPending": 148, "ErrPairRejected": 149, "ErrPairRequestExpired": 150, "ErrPairTransferBusy": 151, "ErrPairWindowExpired": 152, "ErrPairedDeviceRequired": 153, "ErrPasswordChangeUnconfirmed": 154, "ErrPasswordFormat": 155, "ErrPasswordRepeat": 156, "ErrPasswordRequired": 157, "ErrPasswordSaveFailed": 158, "ErrPasswordStorageUnavailable": 159, "ErrPeerSaveFailed": 160, "ErrPeerSlotsUnavailable": 161, "ErrPolicySaveFailed": 162, "ErrPrioritySaveFailed": 163, "ErrRadioSaveFailed": 164, "ErrReadTrashFailed": 165, "ErrRefreshDeviceIdentity": 166, "ErrRefreshPage": 167, "ErrRemoveBridgeFailed": 168, "ErrRemoveWifiFailed": 169, "ErrReplyTooLarge": 170, "ErrRequestSendFailed": 171, "ErrRequestTimeout": 172, "ErrRestartPromptMissing": 173, "ErrRestoreFailed": 174, "ErrRetentionSaveFailed": 175, "ErrSessionCreateFailed": 176, "ErrSettingsBusy": 177, "ErrSettingsListReadFailed": 178, "ErrSettingsListTooLarge": 179, "ErrSettingsRejected": 180, "ErrSettingsUnavailable": 181, "ErrSetupPasswordPairedUsb": 182, "ErrSetupPasswordUsb": 183, "ErrSleepSaveFailed": 184, "ErrSyncSaveFailed": 185, "ErrTaskListNameRequired": 186, "ErrTransferBusy": 187, "ErrTrashEntryChanged": 188, "ErrUnknownOperation": 189, "ErrUnknownPage": 190, "ErrUnsupportedDeviceOp": 191, "ErrUnsupportedSetting": 192, "ErrUnsupportedTrashOp": 193, "ErrUsbAttachmentChanged": 194, "ErrUsbPairMenuRequired": 195, "ErrUsbRequiredForPassword": 196, "ErrUsbRequiredForPolicy": 197, "ErrWaitForPairCode": 198, "ErrWakePairedNote": 199, "ErrWatcherStopping": 200, "ErrWifiSaveFailed": 201, "ErrWindowsDeviceUnavailable": 202, "ErrWindowsDeviceUnknown": 203, "ErrWindowsPairSaveFailed": 204, "ErrWindowsPairStartFailed": 205, "ErrWindowsPairingNeedsReset": 206, "ErrWirelessLoginOnly": 207, "EventList": 208, "Fair": 209, "FallbackIp": 210, "FirstAffected": 211, "FirstAudit": 212, "FiveHourLimit": 213, "Fog": 214, "FollowNotePrompt": 215, "FollowingMonth": 216, "ForecastHelp": 217, "GoogleSignin": 218, "HidePassword": 219, "HolidayCountry": 220, "Home": 221, "IdleMinutes": 222, "InboxTag": 223, "InternalRam": 224, "InvalidCode": 225, "IpHelp": 226, "KeepPassword": 227, "LanguageMenu": 228, "LastCheck": 229, "ManualOnly": 230, "ManualSyncHelp": 231, "Metadata": 232, "MoveAll": 233, "MoveAllHeading": 234, "MoveAllHelp": 235, "MoveDown": 236, "MoveUp": 237, "MovedAt": 238, "NamedSettings": 239, "NavigationHelp": 240, "NetworkName": 241, "NetworkRemoved": 242, "NetworkSaved": 243, "NewPassword": 244, "NextMonth": 245, "NoIssues": 246, "NoNetworks": 247, "NoPairedDevices": 248, "NoteLocked": 249, "NotePassword": 250, "NoteSettings": 251, "NoteUnreachable": 252, "OnWake": 253, "OneTrashed": 254, "OrderSaved": 255, "Overcast": 256, "PagesSaved": 257, "PairAdded": 258, "PairBt": 259, "PairButtons": 260, "PairCancelRequested": 261, "PairCancelled": 262, "PairFailed": 263, "PairNote": 264, "PairRemoved": 265, "PairStartFailed": 266, "PairTimeout": 267, "PairUsb": 268, "PairedDevices": 269, "PairingWindow": 270, "PartlyCloudy": 271, "Password": 272, "PasswordAgain": 273, "PasswordSaved": 274, "PermanentDelete": 275, "PreferredWireless": 276, "PreviousAuditIncomplete": 277, "PriorityHelp": 278, "PrioritySaved": 279, "ProcessHelp": 280, "ProcessTranscripts": 281, "PromptInactive": 282, "ProtectionOff": 283, "ProtectionSaved": 284, "ProtectionScope": 285, "RadioHelp": 286, "Rain": 287, "RainHelp": 288, "ReadingSettings": 289, "ReadingTrash": 290, "RebuiltIndexes": 291, "ReconnectStatus": 292, "RecordingSync": 293, "Refresh": 294, "RefreshHint": 295, "Remove": 296, "RemoveNetwork": 297, "RemovePeer": 298, "RemoveQuestion": 299, "RepeatPassword": 300, "ReportedIssues": 301, "RequirePassword": 302, "Required": 303, "Restart": 304, "RestartAudit": 305, "RestartCancelled": 306, "RestartConfirmed": 307, "RestartDevice": 308, "RestartExpired": 309, "RestartPromptHelp": 310, "RestartPromptMissing": 311, "Restore": 312, "Restored": 313, "RetentionDays": 314, "RetentionSaved": 315, "RoutingHelp": 316, "RunCommand": 317, "SaveAddress": 318, "SaveBridge": 319, "SaveDeveloperMode": 320, "SaveFailed": 321, "SaveNetwork": 322, "SaveNoteSettings": 323, "SaveOrder": 324, "SavePages": 325, "SavePassword": 326, "SavePriority": 327, "SaveProcessing": 328, "SaveProtection": 329, "SaveRetention": 330, "SaveTimeout": 331, "SaveTiming": 332, "SaveWireless": 333, "SavingSettings": 334, "SdCard": 335, "SettingsReadFailed": 336, "SettingsSaved": 337, "SetupPasswordUsb": 338, "ShowMore": 339, "ShowPassword": 340, "SignIn": 341, "SignInToNote": 342, "SignOut": 343, "SignedIn": 344, "SignedOut": 345, "SigningIn": 346, "SleepRestored": 347, "SleepSaved": 348, "SleepTimeout": 349, "Slovakia": 350, "Snow": 351, "Strength": 352, "StrengthExplanation": 353, "Strong": 354, "StrongHelp": 355, "SyncPriority": 356, "SyncQueue": 357, "TaskList": 358, "Thunderstorm": 359, "TimeoutCurrent": 360, "TimeoutDefault": 361, "TimingSaved": 362, "TranscriptDeliveryInfo": 363, "TranscriptProcessingInfo": 364, "Trash": 365, "TrashReadError": 366, "TrashRefresh": 367, "TrashRefreshHint": 368, "TrashedCount": 369, "TypeEmpty": 370, "TypeMove": 371, "UnexpectedResponse": 372, "Unsaved": 373, "UpNamed": 374, "UpdatePassword": 375, "Usage": 376, "WaitingForDelivery": 377, "WaitingForTranscription": 378, "Weak": 379, "WeakHelp": 380, "WeatherIcons": 381, "WeatherLegend": 382, "WeatherLocation": 383, "Weekly": 384, "WifiFirst": 385, "WifiNetworks": 386, "Wireless": 387, "WirelessSaved": 388, "WirelessSavedReconnect": 389, "WrapHome": 390};
const webText = [
  ["O záložnej adrese Bridge", "O poradí pripojení", "Ako sa odhaduje sila hesla", "O synchronizácii nahrávok", "Adresa Bridge je uložená.", "Po nahrávaní", "Prenos nahrávok cez Bluetooth môže byť pomalý, najmä pri dlhších nahrávkach.", "Archív nahrávok", "Odhad podľa poslednej kontroly: {minutes} min. Opravy môžu trvať dlhšie.", "Kontrola úložiska môže trvať dlhšie. Nahrávať sa dá až po jej skončení.", "Počet poznámok v katalógu: {count}. {timing} Počas kontroly sa nedá nahrávať.", "Stav kontroly úložiska je nedostupný.", "Automatická synchronizácia", "Späť na {name}", "Batéria", "Pred uspaním (predvolené)", "Vždy naspodku", "Názov Bridge", "Note najprv skúsi naposledy použité spojenie s Bridge, potom toto poradie.", "Parametre spracovania sú uložené.", "Nastavenia Bridge sú uložené.", "Najprv Bluetooth", "Krátko stlač obe tlačidlá na Note a vyber Obnoviť.", "ID osobného kalendára Google", " Prihlásenie do Kalendára: {state}.", "Zrušiť", "katalóg", "Overiť prihlásenie do Codexu", "Kontrola nedokončená. ", " Skontroluj zostávajúce nahrávky v koši.", "Prebuď Note a skontroluj USB pripojenie.", "Počet poznámok: {count}. ", "Overujem prihlásenie do Codexu…", "Jasno", "Kódy sa zhodujú", "Limit Codex na domovskej obrazovke", "na rozpoznávanie a triedenie poznámok.", "Codex CLI je prihlásený cez ChatGPT.", "nastavené", "Potvrď iba vtedy, ak sa kód zhoduje s kódom na Note.", "Ak sa zobrazí výzva, potvrď ju na Note.", "Pripoj Note dátovým káblom a postupuj podľa výzvy na displeji.", "Pripoj Note a vyber Obnoviť. Potom môžeš upraviť siete Wi-Fi.", "Ak chceš pokračovať, pripoj alebo spáruj Note.", "Pripojené", "Pripojené cez {transport}", "Tento mesiac", "Aktuálne heslo", "Česko", "Predvolené", "Predvolený zoznam Google Tasks", "Nahrávky v koši, ich prepisy a súvisiace spomienky sa z Note natrvalo odstránia.", "Doručovať prepisy", "Režim pre vývojárov", "Povolí USB diagnostiku, skúšobné stlačenia tlačidiel a priamy prístup ku karte SD.", "Režim pre vývojárov je uložený.", "Názov", "Note je odpojený", "Obrazovky", "Posunúť {name} nadol", "Upraviť", "Kôš je prázdny.", "V koši nie sú nahrávky.", "Kôš sa nepodarilo vyprázdniť.", "Kôš sa nepodarilo úplne vyprázdniť. Zvyšok zobrazíš cez Obnoviť.", "Vyprázdniť kôš?", "Vyprázdniť kôš…", "Vyprázdňujem kôš…", "Zapnúť Bluetooth", "Povoliť režim pre vývojárov", "Zapnúť párovanie cez Bluetooth", "Zapnúť Wi-Fi", "Najprv over pripojenie k Note.", "Spárovaný Note je nedostupný alebo sa nepodarilo overiť jeho identitu.", "Porovnanie kódov alebo párovanie cez Bluetooth sa nedokončilo. Skús to znova alebo použi USB.", "Note neodpovedal na žiadosť o párovanie cez Bluetooth.", "Žiadosť o párovanie cez Bluetooth je príliš veľká.", "Na párovanie cez Bluetooth potrebuje Bridge vo Windows podporu Bluetooth.", "Prenos nastavení cez Bluetooth zlyhal. Prebuď Note a skús to znova.", "Pripoj spárovaný Note cez USB. Pripojenie Bridge cez Bluetooth je nedostupné.", "Zadaj názov Bridge.", "Zadaj názov Bridge s dĺžkou najviac 24 bajtov.", "Poradie služieb Bridge je neplatné alebo sa neuložilo.", "Zadaj platný port Bridge.", "Zadaj ID kalendára alebo hodnotu primary pre svoj osobný kalendár.", "Certifikát musí byť v textovom formáte PEM.", "Časť certifikátu prišla v nesprávnom poradí.", "Note odmietol certifikát HTTPS služby Bridge.", "Nahratie certifikátu je nedostupné.", "Časť certifikátu sa nepodarilo uložiť.", "Vyber párovanie cez USB alebo Bluetooth.", "Vyber režim spracovania v Bridge.", "Codex CLI je nedostupný alebo odhlásený. Spusti príkaz codex login a zopakuj kontrolu.", "Na trvalé odstránenie nahrávok z koša napíš EMPTY TRASH.", "Potvrď zhodu kódu alebo zruš párovanie.", "Pripoj Google Tasks a zadaj názov jedného existujúceho zoznamu.", "Žiadosť o párovanie sa nepodarilo vytvoriť.", "Režim pre vývojárov sa nepodarilo bezpečne nastaviť.", "Na zmenu režimu pre vývojárov pripoj spárovaný Note cez USB.", "Najprv dokonči prebiehajúcu činnosť alebo odpovedz na výzvu.", "Nastavenia Note sa nepodarilo uložiť.", "Platnosť žiadosti o párovanie vypršala.", "Kôš sa nepodarilo vyprázdniť. Obnov stránku a skontroluj zostávajúce položky.", "Na párovanie treba aktuálne pripojenie USB alebo schválené pripojenie Bluetooth.", "Note neodpovedal. Over, či jeho firmvér podporuje nastavenia cez prehliadač.", "Nesprávne heslo.", "Správa o kontrole úložiska z Note je neplatná.", "Certifikát HTTPS spárovaného Bridge je neplatný.", "Neplatné poradie služieb Bridge.", "Neplatná časť certifikátu.", "Neplatný koniec certifikátu.", "Neplatná voľba limitu Codex.", "Neplatná požiadavka na nastavenia Note.", "Neplatné nastavenia obrazoviek.", "Niektoré pole nastavení Note má neplatnú hodnotu.", "Vyber podporovanú krajinu pre sviatky.", "Miestny súbor s identitou Bridge je neplatný.", "Miestne nastavenia majú nesprávny formát.", "Neplatná stránka nastavení.", "Neplatné číslo strany.", "Zoznam strán nastavení Note je neplatný.", "Note vrátil neplatné potvrdenie párovania.", "Note vrátil neplatný identifikátor párovania.", "Miestny súbor párovania Bridge je neplatný.", "Vyber, či sa má vyžadovať heslo.", "Neplatný identifikátor zariadenia, názov alebo adresa Bridge.", "Zadaj súkromnú adresu IPv4, prípadne aj port, alebo nechaj pole prázdne.", "Neplatný režim spracovania v Bridge.", "Neplatná požiadavka na nastavenia.", "Overenie požiadavky zlyhalo. Obnov stránku nastavení.", "Vyber podporovaný spôsob reštartu.", "Note vrátil neplatné údaje prihlásenia.", "Note vrátil neplatnú odpoveď na požiadavku o nastavenia.", "Zadaj čas od 1 do 99 minút alebo vyber Predvolené.", "Vyber podporovaný čas synchronizácie.", "Neplatné číslo položky v koši.", "Note vrátil neplatnú odpoveď pri načítaní koša.", "Pred ďalším pokusom chvíľu počkaj.", "Požiadavke chýbajú údaje stránky nastavení. Obnov stránku.", "Pri nastavovaní pripoj cez USB iba jeden Note.", "Otvor nastavenia Note z aplikácie Local Dictation.", "Otvor adresu zobrazenú na Note.", "Nastavenia obrazoviek sa nepodarilo uložiť.", "Najprv dokonči prebiehajúce párovanie Note.", "Párovanie bolo zrušené alebo vypršal čas.", "Zhodný kód treba potvrdiť na oboch zariadeniach.", "Párovanie sa nedokončilo. Znova otvor párovanie na Note a skús to ešte raz.", "Note nedokončil párovanie.", "Už čaká iná žiadosť o párovanie.", "Note odmietol párovanie. Otvor jeho ponuku párovania a skús to znova.", "Platnosť tejto žiadosti o párovanie vypršala.", "Prebieha prenos. O chvíľu zopakuj párovanie.", "Čas na párovanie vypršal. Znova otvor párovanie na Note.", "Najprv spáruj Note alebo pripoj spárovaný Note cez USB.", "Note nepotvrdil zmenu hesla. Nechaj ho prebudený a skús to znova.", "Pre heslo použi 8 až 48 tlačiteľných znakov ASCII.", "Zadaj nové heslo dvakrát.", "Zadaj heslo pre Note.", "Heslo pre Note sa nepodarilo uložiť.", "Úložisko hesla na Note sa nepodarilo otvoriť.", "Zariadenie alebo jeho certifikát Bridge sa nepodarilo uložiť.", "Identifikátor zariadenia už existuje alebo je obsadených všetkých päť miest.", "Ochranu heslom sa nepodarilo uložiť.", "Poradie bezdrôtových pripojení sa nepodarilo uložiť.", "Nastavenia bezdrôtových pripojení sa nepodarilo uložiť.", "Kôš na Note sa nepodarilo načítať.", "Pred zmenou nastavení tohto zariadenia obnov stránku Note.", "Obnov stránku nastavení Note.", "Bridge sa nepodarilo odstrániť.", "Profil siete Wi-Fi sa nepodarilo odstrániť.", "Odpoveď s nastaveniami Note prekročila maximálnu veľkosť.", "Požiadavku na nastavenia Note sa nepodarilo odoslať.", "Note neodpovedal včas. Pred ďalším pokusom obnov jeho nastavenia.", "Na Note sa nezobrazila výzva na potvrdenie reštartu.", "Nahrávku sa nepodarilo obnoviť.", "Dobu uchovania sa nepodarilo uložiť. Zadaj 1 až 3650 dní.", "Prihlásenie sa nepodarilo spustiť.", "Note práve spracúva inú požiadavku na nastavenia.", "Zoznam nastavení Note sa nepodarilo načítať.", "Zoznam nastavení Note je príliš veľký.", "Note zamietol požiadavku na zmenu alebo čítanie nastavení.", "Nastavenia Note sú dočasne nedostupné.", "Nastav heslo pre Note cez spárované pripojenie USB.", "Nastav heslo pre Note cez USB.", "Čas do uspania sa nepodarilo uložiť.", "Čas synchronizácie sa nepodarilo uložiť.", "Zadaj presný názov existujúceho zoznamu v Google Tasks.", "Prebieha prenos údajov z Note. Skús to o chvíľu.", "Položka v koši sa zmenila. Obnov obsah koša.", "Neznáma operácia v nastaveniach.", "Neznáma stránka nastavení.", "Nepodporovaná operácia v nastaveniach Note.", "Požadované nastavenie Note je neplatné alebo nepodporované.", "Nepodporovaná operácia s košom.", "Pripojenie USB sa zmenilo. Pripoj Note znova a obnov jeho nastavenia.", "Pripoj Note cez USB a otvor na ňom ponuku párovania.", "Ak chceš zmeniť heslo, pripoj Note cez USB.", "Na zmenu ochrany heslom pripoj spárovaný Note cez USB.", "Pred potvrdením zhody počkaj na zobrazenie kódu Bluetooth.", "Prebuď spárovaný Note a skús to znova, alebo ho pripoj cez USB.", "Miestna služba pripojenia Note sa vypína.", "Profil siete Wi-Fi sa nepodarilo uložiť.", "Windows sa nedokázal pripojiť k Note cez Bluetooth.", "Windows nerozpoznal Note cez Bluetooth.", "Windows neuložil párovanie. Odstráň tento Bridge na Note a skús to znova.", "Windows nedokázal spustiť párovanie s týmto Note.", "Odstráň tento Note v nastaveniach Bluetooth vo Windows a skús to znova, alebo ho spáruj cez USB.", "Prihlásenie je dostupné cez bezdrôtové pripojenie.", "Termíny", "Stredné", "Záložná adresa IPv4", " Prvá dotknutá poznámka: č. {id}.", "Trvanie sa zmeria pri prvej kontrole.", "5 hodín (inak týždenný limit)", "Hmla", "Postupuj podľa pokynov na displeji Note.", "O dva mesiace", "Vľavo na domovskej obrazovke je predpoveď s dnešnou najnižšou a najvyššou teplotou. Vpravo je Mesiac. Pri splne je kruh prázdny, pri nove čierny. Biela označuje osvetlenú časť.", "Prihlásenie do Google Tasks: {state}.", "Skryť heslo", "Krajina pre sviatky", "Domov", "Minúty nečinnosti", "Doručené", "Interná RAM", "Bridge nevrátil platný porovnávací kód.", "Prázdne pole zapne automatické vyhľadávanie. Pre starší alebo jediný Wi-Fi Bridge zadaj jeho súkromnú adresu IPv4. V prípade potreby pridaj port, napríklad 192.168.1.31:8443.", "Ak chceš zachovať uložené heslo siete, nechaj pole prázdne.", "Jazyk rozhrania", "Posledná kontrola: ", "Iba ručne", "Na ručnú synchronizáciu stlač na domovskej obrazovke trikrát horné tlačidlo.", "metadáta", "Presunúť všetko do koša", "Presunúť všetky nahrávky do koša", "Presunie všetky nahrávky, ich prepisy a súvisiace spomienky na Note do koša.", "Posunúť nadol", "Posunúť nahor", "Presunuté {date}", "Nastavenia · {name}", "Horným tlačidlom prechádzaš zapnuté obrazovky nahor. Dolné tlačidlo ťa z ktorejkoľvek obrazovky vráti domov.", "Názov siete (SSID)", "Sieť je odstránená.", "Sieť je uložená.", "Nové heslo", "Budúci mesiac", "Bez zistených problémov.", "Žiadne uložené siete.", "Žiadne spárované zariadenia.", "Note je zamknutý", "Heslo pre Note", "Nastavenia Note", "Note je nedostupný.", "Hneď po prebudení", "V koši je jedna nahrávka.", "Poradie Bridge je uložené.", "Zamračené", "Obrazovky sú uložené.", "Zariadenie je spárované.", "Spárovať cez Bluetooth", "Krátko stlač obe tlačidlá na Note. Potom porovnaj kódy.", "Žiadosť o zrušenie párovania je odoslaná.", "Párovanie je zrušené.", "Párovanie zlyhalo.", "Spárovať Note", "Párovanie je odstránené.", "Bridge nespustil párovanie.", "Čas na párovanie vypršal.", "Spárovať cez USB", "Spárované zariadenia", "Párovanie cez Bluetooth je zapnuté na 90 sekúnd.", "Polooblačno", "Heslo", "Zariadenie alebo pripojenie sa zmenilo. Zadaj heslo znova.", "Heslo pre Note je uložené.", "Natrvalo odstrániť", "Uprednostnené bezdrôtové pripojenie", "Posledná kontrola úložiska sa nedokončila. Novú kontrolu treba znova potvrdiť.", "USB má vždy prednosť. Toto nastavenie platí pre bezdrôtovú synchronizáciu nahrávok.", "Poradie synchronizácie je uložené.", "Spracuje prepisy pre nastavené ciele. Miestne prepisy sa ukladajú na Note.", "Spracovať prepisy", "Potvrdenie už nie je aktívne. Skontroluj Note.", "Ochrana heslom je vypnutá.", "Ochrana heslom je uložená.", "Platí pre Web Companion a nastavenia cez Bluetooth.", "Vypnutím používaného pripojenia sa spojenie ukončí. Cez USB ho môžeš znova zapnúť.", "Dážď", "Mrholenie, mrznúci dážď a prehánky majú rovnaký symbol ako dážď. Ak chýba dnešná predpoveď, symbol aj teploty ostanú prázdne.", "Načítavam nastavenia…", "Načítavam kôš…", " Počet obnovených indexov: {count}.", "Note je nedostupný. Znova ho pripoj a skontroluj stav.", "Synchronizácia nahrávok", "Obnoviť", " Aktuálne nastavenia načítaš cez Obnoviť.", "Odstrániť", "Odstrániť sieť Wi-Fi?", "Odstrániť spárované zariadenie?", "Odstrániť?", "Zopakuj nové heslo", "Zistené problémy: {issues}.", "Vyžadovať heslo", "potrebné", "Reštartovať", "Reštartovať a skontrolovať úložisko", "Reštart bol na Note zrušený.", "Reštart bol na Note potvrdený.", "Reštart Note", "Čas vypršal. Note sa nereštartoval.", "Do 30 sekúnd od zobrazenia výzvy potvrď alebo zruš reštart na displeji Note.", "Na Note sa nezobrazilo potvrdenie reštartu.", "Obnoviť", "Nahrávka je obnovená.", "Uchovanie (dni)", "Doba uchovania v koši je uložená.", "Odosiela uložené prepisy do Google Tasks. Miestny prepis a archív fungujú samostatne.", "Spusti", "Uložiť adresu", "Uložiť nastavenia Bridge", "Uložiť režim pre vývojárov", "Nastavenie sa nepodarilo uložiť.", "Uložiť sieť", "Uložiť nastavenia Note", "Uložiť poradie", "Uložiť obrazovky", "Uložiť heslo", "Uložiť poradie", "Uložiť parametre spracovania", "Uložiť ochranu", "Uložiť dobu uchovania", "Uložiť čas", "Uložiť čas synchronizácie", "Uložiť bezdrôtové pripojenia", "Ukladám…", "SD karta", "Nastavenia sa nepodarilo načítať. Obnov stránku.", "Nastavenia Note sú uložené.", "Heslo pre Note nastav cez spárované USB pripojenie.", "Zobraziť viac", "Zobraziť heslo", "Prihlásiť sa", "Prihlásiť sa do Note", "Odhlásiť sa", "Prihlásenie prebehlo úspešne.", "Odhlásenie prebehlo úspešne.", "Prihlasujem…", "Predvolený čas uspania je obnovený.", "Čas uspania je uložený.", "Čas do uspania", "Slovensko", "Sneženie", "Sila hesla", "Odhad ignoruje veľkosť písmen a okrajové medzery. Podporované heslo možno uložiť pri každom hodnotení.", "Silné", "Silné heslo má aspoň 16 znakov a aspoň 8 rôznych znakov a prešlo kontrolou slabého hesla. Ostatné heslá majú strednú silu.", "Poradie pripojení pri synchronizácii", "fronta synchronizácie", "Úlohy", "Búrka", "Čas do uspania na domovskej obrazovke aj vo Web Companion je {minutes} min.", "Predvolene 1 minúta na domovskej obrazovke, najviac 3 minúty pri čakajúcej práci a 5 minút vo Web Companion.", "Čas synchronizácie je uložený.", "O doručovaní prepisov", "O spracovaní prepisov", "Kôš", "Kôš sa nepodarilo načítať. Vyber Obnoviť a skús to znova.", "Kôš je prázdny. Aktuálny stav načítaš cez Obnoviť.", " Na načítanie koša vyber Obnoviť.", "Počet nahrávok v koši: {count}.", "Na potvrdenie napíš EMPTY TRASH", "Na potvrdenie napíš MOVE ALL", "Služba nastavení vrátila neočakávanú odpoveď.", "Zmeny pre {name} nie sú uložené. Vyber Uložiť.", "Posunúť {name} nahor", "Na zmenu tejto siete zadaj heslo.", "Teraz {now} % · maximum od reštartu {peak} %", "Čaká na doručenie", "Čaká na prepis", "Slabé", "Slabé heslo má menej než 10 znakov alebo menej než 4 rôzne znaky, opakuje blok do 5 znakov alebo obsahuje niektorý vzor: 123456, abcdef, qwerty, password, heslo.", "Symboly počasia", "Vysvetlivky k symbolom počasia", "Miesto pre predpoveď počasia", "Týždenný", "Najprv Wi-Fi", "Siete Wi-Fi", "Bezdrôtové pripojenia", "Bezdrôtové pripojenia sú uložené.", "Pripojenia sú uložené. Bezdrôtové pripojenie znova zapneš cez USB.", "Po poslednej obrazovke prejsť domov"],
  ["About the fallback Bridge address", "About sync priority", "How password strength is estimated", "About recording sync", "Bridge address saved.", "After recording", "Bluetooth transfers can be slow, especially for longer recordings.", "Archive recordings", "Estimated {minutes} min based on the previous check. Repairs can take longer.", "The storage check may take a long time. Recording is unavailable until it finishes.", "{count} cataloged notes. {timing} Recording is unavailable during the storage check.", "Storage check status unavailable.", "Automatic sync", "Back to {name}", "Battery", "Before sleep (default)", "Always on bottom", "Bridge name", "The Note tries the last working Bridge first, then this order.", "Bridge processing parameters saved.", "Bridge settings saved.", "Bluetooth first", "To connect over Bluetooth, briefly press both buttons on the Note, then select Refresh.", "Personal Google Calendar ID", " Calendar sign-in {state}.", "Cancel", "catalog", "Check Codex sign-in", "Check incomplete. ", " Check the remaining recordings in Trash.", "Wake the Note and check its USB connection.", "{count} notes. ", "Checking Codex sign-in…", "Clear", "Codes match", "Codex limit on Home", "for note recognition and sorting.", "Codex CLI is signed in with ChatGPT.", "configured", "Confirm only if this code matches the code on the Note.", "Confirm on the Note if prompted.", "Connect the Note with a data cable and follow the confirmation on its display.", "Connect the Note and select Refresh to manage its Wi-Fi networks.", "Connect or pair the Note to continue.", "Connected", "Connected via {transport}", "Current month", "Current password", "Czechia", "Default", "Default Google Tasks list", "Trashed recordings, transcripts and associated memories will be permanently deleted from this Note.", "Deliver transcripts", "Developer mode", "Allows USB diagnostics, test button presses and direct access to the SD card.", "Developer mode saved.", "Name", "Note disconnected", "Display pages", "Move {name} down", "Edit", "Trash emptied.", "No recordings in Trash.", "Trash could not be emptied.", "Trash did not finish emptying. Select Refresh to see what remains.", "Empty Trash?", "Empty Trash…", "Emptying Trash…", "Enable Bluetooth", "Enable developer mode", "Enable Bluetooth pairing", "Enable Wi-Fi", "Authenticate the Note connection first.", "The paired Note could not be reached or authenticated.", "Bluetooth Numeric Comparison or enrollment could not finish. Try again or use USB.", "The Note did not answer the Bluetooth pairing request.", "The Bluetooth pairing request is too large.", "Bluetooth pairing requires the Windows Bridge Bluetooth runtime.", "Bluetooth settings transfer failed. Wake the Note and try again.", "Connect the paired Note by USB. Bluetooth Bridge is unavailable.", "Enter a Bridge name.", "Enter a Bridge name of up to 24 bytes.", "Invalid or unsaved Bridge order.", "A valid Bridge port is required.", "Enter a calendar ID or use primary for your personal calendar.", "Certificate must use PEM text.", "Unexpected certificate offset.", "The Note rejected the Bridge HTTPS certificate.", "Certificate upload is unavailable.", "Could not store certificate chunk.", "Choose USB or Bluetooth for pairing.", "Select a Bridge processing mode.", "Codex CLI is unavailable or signed out. Run codex login, then check again.", "Type EMPTY TRASH to permanently delete trashed recordings.", "Confirm or cancel the code.", "Connect Google Tasks and enter one existing list name.", "Could not create a pairing ticket.", "Could not safely set developer mode.", "Connect the paired Note by USB to change developer mode.", "Finish the current activity or confirmation first.", "Could not save the Note settings.", "Pairing request expired.", "Could not empty Trash. Refresh to see what remains.", "Enrollment requires the current physical USB or approved Bluetooth connection.", "The Note did not answer. Check that its firmware supports browser settings.", "Incorrect password.", "The Note returned an invalid storage check report.", "The paired Bridge HTTPS certificate is invalid.", "Invalid Bridge order.", "Invalid certificate chunk.", "Invalid certificate ending.", "Invalid Codex limit selection.", "Invalid Note settings request.", "Invalid display page settings.", "A Note settings field has an invalid value.", "Select a supported holiday country.", "The local Bridge identity file is invalid.", "Expected a local settings object.", "Invalid settings page.", "Invalid page index.", "The Note settings page list is invalid.", "The Note returned an invalid pairing receipt.", "The Note returned an invalid pairing ticket.", "The local Bridge pairing file is invalid.", "Choose whether a password is required.", "Invalid peer id, name or Bridge address.", "Enter a private IPv4 address with an optional port, or leave the field empty.", "Invalid Bridge processing mode.", "Invalid settings request.", "Invalid settings request signature.", "Choose a supported restart.", "The Note returned an invalid sign-in session.", "The Note returned an invalid settings reply.", "Enter a timeout from 1 to 99 minutes or use Default.", "Choose a supported sync timing.", "Invalid Trash entry index.", "The Note returned an invalid Trash reply.", "Wait before trying again.", "Missing settings request header.", "Connect only one Note by USB for settings.", "Open Note settings from Local Dictation.", "Open the address shown on the Note.", "Could not save the display pages.", "Finish the current Note pairing before starting another.", "Pairing cancelled or expired.", "Bluetooth Numeric Comparison was not confirmed on both devices.", "Pairing could not finish. Reopen pairing on the Note and try again.", "The Note did not finish pairing.", "A pairing request is already pending.", "The Note rejected pairing. Open its pairing menu and try again.", "This pairing request has expired.", "The current Note transfer is busy. Try pairing again shortly.", "Pairing timed out. Open pairing on the Note again.", "Pair a Note first or connect the paired Note by USB.", "The Note did not confirm the password change. Keep the Note awake and try again.", "Use 8 to 48 printable ASCII characters for the password.", "Enter the new password twice.", "Enter the Note password.", "Could not save the Note password.", "Could not open Note password storage.", "Unable to save the peer or its Bridge certificate.", "Peer id already exists or all five slots are in use.", "Could not save password protection.", "Could not save wireless sync priority.", "Could not save the radio settings.", "Could not read the Note's Trash.", "Refresh Note settings before changing this device.", "Refresh the Note settings page.", "Bridge was not removed.", "Wi-Fi profile was not removed.", "The Note settings reply exceeded its size limit.", "The Note settings request could not be sent.", "The Note did not finish in time. Refresh its settings before retrying.", "The Note did not open a restart confirmation.", "The recording could not be restored.", "Could not save Trash retention. Choose 1 to 3650 days.", "Could not open a sign-in session.", "The current Note settings request is busy.", "The Note settings list could not be read.", "The Note settings list is too large.", "The Note rejected the settings request.", "Note settings are temporarily unavailable.", "Set the Note password from a paired USB connection.", "Set the Note password over USB.", "Could not save the sleep timeout.", "Could not save the sync timing.", "Enter the exact name of an existing Google Tasks list.", "The current Note transfer is busy. Try again shortly.", "This Trash entry has changed. Refresh Trash.", "Unknown settings operation.", "Unknown settings page.", "Unsupported Note settings operation.", "The requested Note setting is invalid or unsupported.", "Unsupported Trash operation.", "The USB connection changed. Reconnect the Note and refresh its settings.", "Connect the Note by USB and open its pairing menu.", "Connect the Note by USB to change its password.", "Connect the paired Note by USB to change password protection.", "Wait for the Bluetooth code before confirming its match.", "Wake the paired Note and retry, or connect it by USB.", "The local Note watcher is stopping.", "Could not save this Wi-Fi profile.", "Windows could not open the Bluetooth Note.", "Windows could not identify the Bluetooth Note.", "Windows could not save the pairing. Remove this Bridge on the Note and retry.", "Windows could not start pairing with this Note.", "Remove this exact Note in Windows Bluetooth settings and retry, or pair over USB.", "Sign-in is available on a wireless connection.", "Events", "Fair", "Fallback IPv4 address", " First affected note: #{id}.", "The first check will measure its duration.", "5 hours (weekly fallback)", "Fog", "Follow the confirmation shown on the Note.", "Month after next", "The forecast appears on the left of Home beside today's low and high. The Moon is on the right. A full Moon is an empty circle and a new Moon is solid black. White shows the illuminated part.", "Google Tasks sign-in {state}.", "Hide password", "Holiday country", "Home", "Idle minutes", "Inbox", "Internal RAM", "The Bridge did not return a valid comparison code.", "Leave blank to use automatic discovery. Enter the private IPv4 address of the legacy or sole Wi-Fi Bridge. Include a port if needed, for example 192.168.1.31:8443.", "Leave the password blank when editing a network to keep its saved password.", "Interface language", "Last check: ", "Manual only", "To sync manually, tap the upper button three times on Home.", "metadata", "Move all to Trash", "Move all recordings to Trash", "Move all recordings, their transcripts and associated memories to Trash on the Note.", "Move down", "Move up", "Moved {date}", "{name} settings", "Tap the upper button to move up through enabled pages. Tap the lower button to return to Home from any display page.", "Network name (SSID)", "Network removed.", "Network saved.", "New password", "Next month", "No issues found.", "No saved networks.", "No paired devices.", "Note locked", "Note password", "Note settings", "Could not reach Note.", "Immediately on wake", "1 recording in Trash.", "Bridge order saved.", "Overcast", "Display pages saved.", "Pairing added.", "Pair over Bluetooth", "Briefly press both buttons on the Note to enable Bluetooth, then compare the codes.", "Pairing cancellation requested.", "Pairing cancelled.", "Pairing failed.", "Pair Note", "Pairing removed.", "The Bridge did not start pairing.", "Pairing timed out.", "Pair over USB", "Paired devices", "Bluetooth pairing is enabled for 90 seconds.", "Partly cloudy", "Password", "The Note or its connection changed. Enter the password again.", "Note password saved.", "Permanently delete", "Preferred wireless connection", "The previous storage check did not finish. Confirm a new check to run it again.", "USB has first priority. This setting controls wireless recording sync.", "Sync priority saved.", "Process transcripts for configured destinations. Local transcripts are saved on the Note.", "Process transcripts", "Confirmation is no longer active. Check the Note.", "Password protection is off.", "Password protection saved.", "Applies to Web Companion and Bluetooth settings.", "Turning off the current connection closes it. USB can turn either radio back on.", "Rain", "Drizzle, freezing rain and rain showers use Rain. Without a forecast for today, the weather icon and temperatures are blank.", "Reading settings…", "Reading Trash…", " Rebuilt {count} derived indexes.", "Note unavailable. Reconnect to check its status.", "Recording sync", "Refresh", " Use Refresh to read the current settings.", "Remove", "Remove Wi-Fi network?", "Remove paired device?", "Remove?", "Repeat new password", "Reported {issues} issues.", "Require password", "required", "Restart", "Restart and check storage", "Restart cancelled on the Note.", "Restart confirmed on the Note.", "Restart Note", "Confirmation expired. The Note did not restart.", "Confirm or cancel on the Note display within 30 seconds of the prompt appearing.", "The Note did not open the restart confirmation.", "Restore", "Recording restored.", "Retention (days)", "Trash retention saved.", "Route saved transcripts to Google Tasks. Local transcription and the archive work independently.", "Run", "Save address", "Save Bridge settings", "Save developer mode", "The setting could not be saved.", "Save network", "Save Note settings", "Save order", "Save display pages", "Save password", "Save priority", "Save processing parameters", "Save protection", "Save retention", "Save timeout", "Save sync timing", "Save wireless connections", "Saving…", "SD card", "Could not read settings. Refresh the page.", "Note settings saved.", "Set the Note password over a paired USB connection.", "Show more", "Show password", "Sign in", "Sign in to Note", "Sign out", "Signed in.", "Signed out.", "Signing in…", "Default sleep timeout restored.", "Sleep timeout saved.", "Sleep timeout", "Slovakia", "Snow", "Strength", "The estimate ignores case and surrounding spaces. Save accepts supported passwords at every rating.", "Strong", "Strong: at least 16 characters and 8 different characters after the weak checks. Fair: the remaining passwords.", "Sync connection priority", "sync queue", "Tasks", "Thunderstorm", "Current timeout: {minutes} min on Home and in Web Companion.", "Default: 1 min on Home, up to 3 min with queued work, and 5 min in Web Companion.", "Sync timing saved.", "About transcript delivery", "About transcript processing", "Trash", "Could not read Trash. Select Refresh to retry.", "Trash emptied. Select Refresh to read its current state.", " Select Refresh to read Trash.", "{count} recordings in Trash.", "Type EMPTY TRASH to confirm", "Type MOVE ALL to confirm", "The settings service returned an unexpected response.", "Changes are not saved to {name}. Select Save.", "Move {name} up", "Enter the password to update this saved network.", "{now}% current · {peak}% peak since restart", "Waiting for delivery", "Waiting for transcription", "Weak", "Weak: fewer than 10 characters, fewer than 4 different characters, a repeated block up to 5 characters long, or one of these patterns: 123456, abcdef, qwerty, password, heslo.", "Weather icons", "Weather icon legend", "Weather location", "Weekly", "Wi-Fi first", "Wi-Fi networks", "Wireless connections", "Wireless connections saved.", "Wireless connections saved. Reconnect by USB to turn the radio back on.", "Return to Home after the top page"]
];
// END generated Note settings translations
let webLanguage = 1;
const tr = id => webText[webLanguage][id];
const webLocale = () => webLanguage === 0 ? 'sk-SK' : 'en-GB';
const formatWeb = (id, fields) => tr(id).replace(/\{(\w+)\}/g, (_, key) => fields[key]);
let renderedLanguage;

function applyWebLanguage(code) {
  const language = code === 'sk' ? 0 : 1;
  if (renderedLanguage === language) return;
  renderedLanguage = webLanguage = language;
  document.documentElement.lang = language === 0 ? 'sk' : 'en';
  for (const node of document.querySelectorAll('[data-note-text]')) {
    node.textContent = tr(webId[node.dataset.noteText]);
  }
  for (const node of document.querySelectorAll('[data-note-aria]')) {
    node.ariaLabel = tr(webId[node.dataset.noteAria]);
  }
  for (const id of ['access-password', 'wifi-secret', ...newPasswordFields]) {
    showPassword(id, el(id).type === 'text');
    showPasswordStrength(id);
  }
  for (const id of ['note-password-new', 'wifi-secret']) {
    el(id + '-strength-help').textContent = passwordStrengthHelp();
  }
  for (const node of document.querySelectorAll('[data-note-title]')) {
    node.title = tr(webId[node.dataset.noteTitle]);
  }
}

const el = id => document.getElementById(id);
const endpoint = '/api/note-settings';
let csrf = '';
let noteSession = '';
let passwordAccess = '';
let busy = false;
let bridgeOrder = [];
let displayPages = [];
const displayPageNames = {
  T: webId.TaskList, E: webId.EventList, C: webId.CurrentMonth, N: webId.NextMonth, M: webId.FollowingMonth,
};
let savedNetworks = [];
let keepsWifiPassword = false;
let trashCount = 0;
let trashIndex = 0;
let trashRead = false;
const trashPageSize = 5;

let savedNoteName = '';
let savedTarget = null;
let savedTransport = '';
const drafts = new Map();
const newPasswordFields = ['note-password-old', 'note-password-new', 'note-password-repeat'];

function trackDraft(op, id, values, onNote = true) {
  const form = el(id);
  const notice = document.createElement('p');
  notice.className = 'unsaved';
  notice.role = 'status';
  notice.hidden = true;
  form.append(notice);
  const draft = { values, onNote, notice, saved: JSON.stringify(values()), revision: 0 };
  drafts.set(op, draft);
  const edited = () => markDraft(op);
  form.addEventListener('input', edited);
  form.addEventListener('change', edited);
}

function isDirty(draft) {
  return JSON.stringify(draft.values()) !== draft.saved;
}

function showDraftNotice(draft) {
  const pending = isDirty(draft);
  const target = draft.onNote ? (savedNoteName || 'Note') : 'Bridge';
  const message = pending ? formatWeb(webId.Unsaved, {name: target}) : '';
  if (draft.notice.textContent !== message) draft.notice.textContent = message;
  draft.notice.hidden = !pending;
}

function markDraft(op) {
  const draft = drafts.get(op);
  draft.revision++;
  showDraftNotice(draft);
}

function acceptDraft(op) {
  const draft = drafts.get(op);
  draft.saved = JSON.stringify(draft.values());
  showDraftNotice(draft);
}

function showFormValues(op, render) {
  const draft = drafts.get(op);
  if (!isDirty(draft)) {
    render();
    acceptDraft(op);
  }
}

function passwordStrength(value) {
  const text = value.trim().toLowerCase();
  if (!value) return 0;
  const variety = new Set(text).size;
  if (text.length < 10 || variety < 4 || /(?:123456|abcdef|qwerty|password|heslo)/.test(text) ||
      /^(.{1,5})\1+$/.test(text)) return 1;
  return text.length >= 16 && variety >= 8 ? 3 : 2;
}

function showPasswordStrength(id) {
  const meter = el(id + '-strength');
  if (!meter) return;
  const level = passwordStrength(el(id).value);
  meter.dataset.strength = String(level);
  el(id + '-strength-label').textContent = ['', tr(webId.Weak), tr(webId.Fair), tr(webId.Strong)][level];
}

function showPasswordMatch() {
  const password = el('note-password-new').value;
  const repeat = el('note-password-repeat').value;
  el('note-password-form').dataset.passwordsMatch = String(password !== '' && password === repeat);
}

function showPassword(id, visible) {
  el(id).type = visible ? 'text' : 'password';
  const eye = el(id + '-eye');
  const caption = visible ? tr(webId.HidePassword) : tr(webId.ShowPassword);
  eye.ariaPressed = String(visible);
  eye.ariaLabel = eye.title = caption;
}

function clearPasswords(...ids) {
  for (const id of ids) {
    el(id).value = '';
    showPassword(id, false);
    showPasswordStrength(id);
  }
  showPasswordMatch();
}

function status(message, error = false) {
  el('status').textContent = message;
  el('status').dataset.error = String(error);
}

function initialPageLanguage() {
  try {
    const saved = window.localStorage.getItem('note.settings.language');
    if (saved === 'sk' || saved === 'en') return saved;
  } catch { /* Storage can be disabled in a private browser. */ }
  return typeof navigator !== 'undefined' && /^sk(?:-|$)/i.test(navigator.language) ? 'sk' : 'en';
}

function responseMessage(result, fallback) {
  const key = result.errorCode;
  if (typeof key === 'string' && key.startsWith('Err') && Object.hasOwn(webId, key)) return tr(webId[key]);
  if (webLanguage === 1 && typeof result.error === 'string' && result.error) return result.error;
  if (result.access === 'locked') return tr(webId.ErrPasswordRequired);
  if (result.access === 'setup') return tr(webId.ErrSetupPasswordUsb);
  if (fallback === webId.ConnectOrPair && result.error) return tr(webId.SettingsReadFailed);
  return tr(fallback);
}

async function request(op, fields) {
  const headers = { Accept: 'application/json', 'X-Pala-Settings': '1' };
  if (noteSession) headers['X-Pala-Note-Session'] = noteSession;
  const options = { cache: 'no-store', headers };
  if (op) {
    headers['Content-Type'] = 'application/json';
    if (csrf) headers['X-Pala-CSRF'] = csrf;
    options.method = 'POST';
    options.body = JSON.stringify({ op, ...fields });
  }
  let response;
  try { response = await fetch(endpoint, options); }
  catch { throw new Error(tr(webId.NoteUnreachable)); }
  if (!(response.headers.get('Content-Type') || '').includes('application/json')) {
    throw new Error(tr(webId.UnexpectedResponse));
  }
  let result;
  try { result = await response.json(); }
  catch { throw new Error(tr(webId.UnexpectedResponse)); }
  if (!result || typeof result !== 'object') throw new Error(tr(webId.UnexpectedResponse));
  const code = result.device?.language || result.language;
  if (typeof code === 'string') {
    applyWebLanguage(code);
    try { window.localStorage.setItem('note.settings.language', webLanguage === 0 ? 'sk' : 'en'); } catch {}
  }
  if (typeof result.csrf === 'string') csrf = result.csrf;
  if (op === 'auth.login' && result.ok) noteSession = result.session;
  if (result.ok && (op === 'auth.logout' || op === 'auth.save')) {
    noteSession = '';
    if (savedTransport === 'BLE') show({ access: 'locked', transport: 'BLE' });
  }
  if (result.access === 'locked' || result.access === 'setup') {
    noteSession = '';
    if (result.transport === 'Wi-Fi') window.location.assign('/login');
    if (op) show(result);
  }
  if (op && (!response.ok || !result.ok)) {
    throw new Error(responseMessage(result, webId.SaveFailed));
  }
  return result;
}

function button(label, action, danger = false) {
  const control = document.createElement('button');
  control.type = 'button';
  control.textContent = label;
  control.disabled = busy;
  if (danger) control.className = 'danger';
  control.addEventListener('click', action);
  return control;
}

function row(list, label, controls) {
  const item = document.createElement('li');
  item.className = 'row';
  const name = typeof label === 'string' ? document.createElement('span') : label;
  if (typeof label === 'string') name.textContent = label;
  const actions = document.createElement('div');
  actions.className = 'actions';
  actions.append(...controls);
  item.append(name, actions);
  list.append(item);
}

function confirmRemoval(title, name, remove) {
  const dialog = el('confirm');
  el('confirm-title').textContent = title;
  el('confirm-text').textContent = name;
  dialog.returnValue = 'cancel';
  dialog.addEventListener('close', () => {
    if (dialog.returnValue === 'remove') remove();
  }, { once: true });
  dialog.showModal();
}

function drawBridgeOrder() {
  const list = el('bridge-list');
  list.replaceChildren();
  bridgeOrder.forEach((peer, index) => {
    const move = delta => {
      const other = index + delta;
      [bridgeOrder[index], bridgeOrder[other]] = [bridgeOrder[other], bridgeOrder[index]];
      markDraft('bridge.order');
      drawBridgeOrder();
    };
    const controls = [];
    if (index > 0) controls.push(button(tr(webId.MoveUp), () => move(-1)));
    if (index + 1 < bridgeOrder.length) controls.push(button(tr(webId.MoveDown), () => move(1)));
    row(list, peer.name, controls);
  });
}

function drawDisplayPages() {
  const list = el('display-pages-list');
  list.replaceChildren();
  // The Note stores pages in the order visited from Home, starting at the bottom.
  for (let index = displayPages.length - 1; index >= 0; index--) {
    const page = displayPages[index];
    const id = page.toUpperCase();
    const name = tr(displayPageNames[id]);
    const label = document.createElement('label');
    label.className = 'page-toggle';
    const toggle = document.createElement('input');
    toggle.type = 'checkbox';
    toggle.checked = page === id;
    toggle.addEventListener('change', () => {
      displayPages[index] = toggle.checked ? id : id.toLowerCase();
      markDraft('pages.save');
    });
    label.append(toggle, name);

    const move = delta => {
      const other = index + delta;
      [displayPages[index], displayPages[other]] = [displayPages[other], displayPages[index]];
      markDraft('pages.save');
      drawDisplayPages();
    };
    const controls = [];
    if (index > 0) {
      const down = button(tr(webId.MoveDown), () => move(-1));
      down.className = 'page-down';
      down.ariaLabel = formatWeb(webId.DownNamed, {name});
      controls.push(down);
    }
    if (index + 1 < displayPages.length) {
      const up = button(tr(webId.MoveUp), () => move(1));
      up.className = 'page-up';
      up.ariaLabel = formatWeb(webId.UpNamed, {name});
      controls.push(up);
    }
    row(list, label, controls);
  }
}

function showNoteHealth(device) {
  const percent = value => Number.isInteger(value) && value >= 0 && value <= 100;
  const usageText = reading => Array.isArray(reading) && reading.length === 2 &&
    reading.every(percent) && reading[0] <= reading[1]
    ? formatWeb(webId.Usage, {now: reading[0], peak: reading[1]}) : '';
  const battery = device && percent(device.batteryPercent) ? device.batteryPercent + '%' : '';
  const ram = device ? usageText(device.ramUsage) : '';
  const psram = device ? usageText(device.psramUsage) : '';

  const firmware = device && typeof device.firmware === 'string' ? device.firmware : '';
  const sd = device && Number.isInteger(device.sdTotalMiB) && Number.isInteger(device.sdUsedMiB)
    ? (device.sdUsedMiB / 1024).toFixed(2) + ' / ' + (device.sdTotalMiB / 1024).toFixed(2) + ' GiB' : '';
  const audio = device && Number.isInteger(device.pendingAudio) ? String(device.pendingAudio) : '';
  const delivery = device && Number.isInteger(device.pendingDelivery) ? String(device.pendingDelivery) : '';
  for (const [id, content] of [['note-battery', battery], ['note-ram', ram], ['note-psram', psram],
                               ['note-sd', sd], ['note-fw', firmware], ['note-audio', audio], ['note-delivery', delivery]]) {
    el(id).textContent = content;
    el(id + '-row').hidden = !content;
  }
  el('note-health').hidden = !(battery || ram || psram || sd || firmware || audio || delivery);
}

function show(data) {
  const caps = data.capabilities || {};
  const attached = Boolean(data.ok && data.device);
  if (attached) applyWebLanguage(data.device.language);
  const recorder = attached && data.device.recorderFirst === true;
  el('recorder-archive').hidden = !recorder || !(caps.devicePortal === true || caps.archive === true);
  el('archive-ble-hint').hidden = el('recorder-archive').hidden || data.transport !== 'BLE';
  el('restart-audit').hidden = recorder;
  // A temporary BLE disconnect must not reveal settings from a locked page.
  if (data.access === 'locked' || data.access === 'setup') passwordAccess = data.access;
  else if (attached) passwordAccess = '';

  const locked = passwordAccess !== '';
  el('access-login').hidden = !locked;
  el('access-login-form').hidden = passwordAccess === 'setup';
  el('access-login-help').hidden = passwordAccess !== 'setup';
  el('settings-content').hidden = locked;
  el('refresh').hidden = locked;
  if (locked) {
    document.title = tr(webId.NoteSettings);
    el('settings-title').textContent = tr(webId.NoteSettings);
    el('connection').textContent = tr(webId.NoteLocked);
    el('viewer').hidden = true;
    clearPasswords('access-password', 'wifi-secret', ...newPasswordFields);
    el('wifi-name').value = '';
    for (const [op, draft] of drafts) if (draft.onNote) acceptDraft(op);
    for (const id of ['confirm', 'trash-dialog', 'pair-dialog']) {
      if (el(id).open) el(id).close();
    }
    el('trash-disclosure').open = false;
    trashRead = false;
    return;
  }

  const usb = data.transport === 'USB';
  const passwordSupported = attached && typeof data.device.webPasswordConfigured === 'boolean';
  const passwordRequired = !attached || data.device.webPasswordRequired !== false;
  const canSetProtection = usb && attached && typeof data.device.webPasswordRequired === 'boolean';
  el('note-password').hidden = !passwordSupported;
  el('note-password-open').hidden = passwordRequired;
  el('note-protection-form').hidden = !canSetProtection;
  el('note-password-form').hidden = !usb && !passwordRequired;
  el('note-password-old').required = !usb && passwordRequired;
  el('note-password-logout').hidden = usb || !passwordRequired;
  if (canSetProtection) showFormValues('auth.policy', () => {
    el('note-protection').checked = passwordRequired;
  });
  const wifiAvailable = attached && Array.isArray(data.wifi);
  const wifi = wifiAvailable ? data.wifi : [];
  const peers = Array.isArray(data.peers) ? data.peers : [];
  const canPair = caps.pair === true;
  const canManagePeers = attached && caps.peers !== false && Array.isArray(data.peers);
  const name = attached && typeof data.device.name === 'string' ? data.device.name.trim() : '';
  const target = attached ? (data.targetKey || (caps.devicePortal === true ? 'local' : null)) : null;
  if (attached && (!target || target !== savedTarget)) {
    clearPasswords('access-password', 'wifi-secret', ...newPasswordFields);
    el('wifi-name').value = '';
    for (const [op, draft] of drafts) if (draft.onNote) acceptDraft(op);
  }
  if (attached) {
    savedTarget = target;
    savedTransport = data.transport;
    savedNoteName = name;
  }
  const title = name ? formatWeb(webId.NamedSettings, {name}) : tr(webId.NoteSettings);
  document.title = title;
  el('settings-title').textContent = title;
  el('viewer').textContent = formatWeb(webId.BackToNote, {name: name || 'Note'});
  el('connection').textContent = tr(webId.Disconnected);
  if (attached) el('connection').textContent = data.transport ? formatWeb(webId.ConnectedVia, {transport: data.transport}) : tr(webId.Connected);
  el('note').hidden = !attached;
  showNoteHealth(attached ? data.device : null);
  el('restart-note').hidden = !attached || data.device.r !== 1;
  if (el('restart-note').hidden) displayedRestart = 0;
  el('restart-status').textContent = '';
  const pages = attached ? data.device.displayPages : null;
  const legacyPages = typeof pages === 'string' && pages.length === 4;
  const expectedPages = legacyPages ? 'TECN' : 'TECNM';
  const hasPages = typeof pages === 'string' && pages.length === expectedPages.length &&
    [...expectedPages].every(page => pages.toUpperCase().includes(page));
  el('display-pages').hidden = recorder || !hasPages;
  const pageWrap = attached ? data.device.pageWrap : null;
  el('page-wrap-field').hidden = !hasPages || typeof pageWrap !== 'boolean';
  if (hasPages) showFormValues('pages.save', () => {
    displayPages = Array.from(pages);
    el('page-wrap').checked = pageWrap === true;
  });
  const wifiEnabled = attached ? data.device.wifiEnabled : null;
  const bluetoothEnabled = attached ? data.device.bluetoothEnabled : null;
  const hasRadioSettings = typeof wifiEnabled === 'boolean' && typeof bluetoothEnabled === 'boolean';
  el('wireless-radios').hidden = !hasRadioSettings;
  if (hasRadioSettings) showFormValues('radios.save', () => {
    el('wifi-enabled').checked = wifiEnabled;
    el('bluetooth-enabled').checked = bluetoothEnabled;
  });
  const preferBluetooth = attached ? data.device.preferBluetooth : null;
  el('wireless-priority').hidden = typeof preferBluetooth !== 'boolean';
  if (typeof preferBluetooth === 'boolean') showFormValues('wireless.save', () => {
    el('wireless-choice').value = preferBluetooth ? 'bluetooth' : 'wifi';
  });
  drawDisplayPages();
  const syncTiming = attached ? data.device.syncTiming : null;
  const hasSyncTiming = Number.isInteger(syncTiming) && syncTiming >= 0 && syncTiming <= 3;
  el('sync-timing').hidden = !hasSyncTiming;
  if (hasSyncTiming) showFormValues('sync.save', () => { el('sync-mode').value = String(syncTiming); });
  const developerMode = attached && data.transport === 'USB' ? data.device.developerMode : null;
  el('developer-mode').hidden = typeof developerMode !== 'boolean';
  if (typeof developerMode === 'boolean') showFormValues('developer.save', () => {
    el('developer-mode-enabled').checked = developerMode;
  });
  const sleepMinutes = attached ? data.device.sleepMinutes : null;
  const hasSleepTimeout = Number.isInteger(sleepMinutes) && sleepMinutes >= 0 && sleepMinutes <= 99;
  el('sleep-timeout').hidden = !hasSleepTimeout;
  if (hasSleepTimeout) {
    showFormValues('sleep.save', () => { el('sleep-minutes').value = sleepMinutes ? String(sleepMinutes) : ''; });
    el('sleep-status').textContent = sleepMinutes
      ? formatWeb(webId.TimeoutCurrent, {minutes: sleepMinutes})
      : tr(webId.TimeoutDefault);
  }
  savedNetworks = wifi.map(network => network.ssid);
  keepsWifiPassword = wifiAvailable && data.device.keepsWifiPassword === true;
  el('wifi-password-hint').hidden = !keepsWifiPassword;
  el('wifi-fields').disabled = !wifiAvailable;
  el('wifi-unavailable').hidden = wifiAvailable;
  const devicePortal = attached && caps.devicePortal === true;
  const trashAvailable = attached && data.device.memoryTrash === true;
  el('viewer').hidden = !devicePortal;
  el('trash').hidden = !trashAvailable;
  el('memories').hidden = !devicePortal || !trashAvailable;
  if (!trashAvailable) {
    trashCount = trashIndex = 0;
    el('trash-list').replaceChildren();
    el('trash-more').hidden = true;
    el('trash-empty').hidden = true;
  }
  const canEnableBle = caps.enableBlePairing === true;
  el('pairing').hidden = !canPair && !canManagePeers && !canEnableBle;
  el('pair-enable').hidden = !canEnableBle;
  el('pair-actions').hidden = !canPair;
  el('pair-usb').hidden = caps.pairUsb === false;
  el('pair-ble').hidden = caps.pairBle === false || bluetoothEnabled === false;
  el('pair-help').hidden = !canPair;
  el('pair-help').textContent = attached ? tr(webId.FollowNotePrompt)
    : tr(webId.BtRefresh);
  el('peer-empty').hidden = !canManagePeers || peers.length > 0;
  el('wifi-empty').hidden = !wifiAvailable || wifi.length > 0;
  el('note-codex-limit-row').hidden = !attached || typeof data.device.weeklyCodexLimit !== 'boolean';
  if (attached) showFormValues('settings.save', () => {
    el('note-name').value = name;
    el('note-language').value = data.device.language || 'en';
    el('note-codex-limit').value = data.device.weeklyCodexLimit === true ? 'weekly' : '5h';
  });
  el('wifi-list').replaceChildren();
  wifi.forEach(({ ssid }) => row(el('wifi-list'), ssid, [
    button(tr(webId.Edit), () => {
      el('wifi-name').value = ssid;
      clearPasswords('wifi-secret');
      acceptDraft('wifi.save');
      el('wifi-secret').focus();
    }),
    button(tr(webId.Remove), () => confirmRemoval(tr(webId.RemoveNetwork), ssid,
      () => save('wifi.remove', { ssid }, tr(webId.NetworkRemoved))), true)
  ]));
  el('peer-list').replaceChildren();
  if (canManagePeers) peers.forEach(({ id, name }) => row(el('peer-list'), name, [
    button(tr(webId.Remove), () => confirmRemoval(tr(webId.RemovePeer), name,
      () => save('peers.remove', { id }, tr(webId.PairRemoved))), true)
  ]));
  const bridge = data.bridge;
  const processing = bridge?.processing;
  el('bridge-processing-form').hidden = !processing;
  if (processing) {
    el('processing-label').textContent = recorder ? tr(webId.DeliverTranscripts) : tr(webId.ProcessTranscripts);
    el('processing-help').ariaLabel = recorder ? tr(webId.TranscriptDeliveryInfo) : tr(webId.TranscriptProcessingInfo);
    el('kubo-processing-hint').textContent = recorder
      ? tr(webId.RoutingHelp)
      : tr(webId.ProcessHelp);
    el('legacy-processing-fields').hidden = recorder;
    showFormValues('bridge.processing.save', () => {
      el('kubo-processing').checked = processing.mode === 'kubo';
      el('kubo-processing-fields').hidden = !el('kubo-processing').checked;
      el('kubo-task-list').value = processing.taskList || '';
      el('kubo-calendar').value = processing.calendarId || '';
    });
    const loginState = active => tr(active ? webId.Configured : webId.Required);
    el('kubo-google-status').textContent = formatWeb(webId.GoogleSignin, {state: loginState(processing.tasksLoginConfigured)}) +
      (recorder ? '' : formatWeb(webId.CalendarSignin, {state: loginState(processing.calendarLoginConfigured)}));
  }
  el('bridge-form').hidden = !bridge;
  if (bridge) showFormValues('bridge.save', () => {
    el('bridge-name').value = bridge.name || '';
    el('weather-location').value = bridge.weatherLocation || '';
    el('holiday-country').value = bridge.holidayCountry || 'SK';
  });
  const ordered = Array.isArray(data.bridgeOrder) ? data.bridgeOrder.map(id => peers.find(peer => peer.id === id)).filter(Boolean) : [];
  showFormValues('bridge.order', () => { bridgeOrder = ordered; });
  const hasOrder = caps.bridgeOrder === true && ordered.length > 1;
  el('bridge-order').hidden = !hasOrder;
  const hasAddress = attached && typeof data.device.bridgeAddress === 'string';
  el('bridge-address-form').hidden = !hasAddress;
  if (hasAddress) showFormValues('bridge.address', () => { el('bridge-address').value = data.device.bridgeAddress; });
  el('bridge').hidden = !bridge && !hasOrder && !hasAddress;
  drawBridgeOrder();
  for (const draft of drafts.values()) showDraftNotice(draft);
}

function trashLabel(entry) {
  const parts = ['Note ' + entry.num];
  if (entry.tag) parts.push(entry.tag === 'Inbox' ? tr(webId.InboxTag) : entry.tag);
  const captured = entry.capturedUtc ? new Date(entry.capturedUtc) : null;
  if (captured && Number.isFinite(captured.getTime())) parts.push(captured.toLocaleString(webLocale()));
  const trashed = entry.trashedAt > 0 ? new Date(entry.trashedAt * 1000) : null;
  if (trashed && Number.isFinite(trashed.getTime())) parts.push(formatWeb(webId.MovedAt, {date: trashed.toLocaleString(webLocale())}));
  return parts.join(' · ');
}

function trashIsOpen() {
  return !el('settings-content').hidden && !el('trash').hidden && el('trash-disclosure').open;
}

function openLinkedTrash() {
  if (el('settings-content').hidden || el('trash').hidden || location.hash !== '#trash') return;
  el('trash-disclosure').open = true;
  el('trash').scrollIntoView();
}

function readOpenedTrash() {
  if (!busy && trashIsOpen() && !trashRead) return run(readTrash);
}

async function appendTrashPage() {
  const end = Math.min(trashIndex + trashPageSize, trashCount);
  while (trashIsOpen() && trashIndex < end) {
    const { entry } = await request('trash.entry', { index: trashIndex });
    row(el('trash-list'), trashLabel(entry), [
      button(tr(webId.Restore), () => changeTrash('trash.restore', { num: entry.num }, tr(webId.Restored)))
    ]);
    trashIndex += 1;
  }
  el('trash-more').hidden = trashIndex >= trashCount;
}

async function readTrash() {
  if (!trashIsOpen()) return;
  trashRead = true;
  trashCount = trashIndex = 0;
  el('trash-list').replaceChildren();
  el('trash-more').hidden = true;
  el('trash-empty').hidden = true;
  el('trash-count').textContent = tr(webId.ReadingTrash);
  try {
    const trash = await request('trash.status', {});
    trashCount = trash.count;
    showFormValues('trash.retention', () => { el('trash-days').value = String(trash.days); });
    el('trash-count').textContent = trashCount === 0 ? tr(webId.EmptyBin) :
      trashCount === 1 ? tr(webId.OneTrashed) : formatWeb(webId.TrashedCount, {count: trashCount});
    el('trash-empty').hidden = trashCount === 0;
    await appendTrashPage();
  } catch (error) {
    el('trash-count').textContent = tr(webId.TrashReadError);
    throw error;
  }
}

function changeTrash(op, fields, message) {
  return run(async () => {
    const revision = drafts.get(op)?.revision;
    await request(op, fields);
    if (revision !== undefined && drafts.get(op).revision === revision) acceptDraft(op);
    try {
      await readTrash();
      status(message);
    } catch {
      status(message + tr(webId.TrashRefreshHint));
    }
  });
}

function emptyTrash() {
  return run(async () => {
    const { count } = await request('trash.status', {});
    status(tr(webId.Emptying));
    try {
      for (let batch = 0; batch <= count; batch += 1) {
        const { more } = await request('trash.empty', { confirmation: 'EMPTY TRASH' });
        if (more === false) {
          try {
            await readTrash();
            status(tr(webId.Emptied));
          } catch {
            status(tr(webId.TrashRefresh));
          }
          return;
        }
        if (more !== true) break;
      }
      throw new Error(tr(webId.EmptyPartial));
    } catch (error) {
      await readTrash().catch(() => {});
      throw new Error((error.message || tr(webId.EmptyFailed)) + tr(webId.CheckTrash));
    }
  });
}

async function readStorageAudit() {
  if (el('restart-note').hidden) return;
  try {
    const { storageAudit } = await request('restart.status', {});
    if (!storageAudit) return;
    const { notes, estimateSeconds, state, checked, firstNote, repaired } = storageAudit;
    const count = new Intl.NumberFormat(webLocale());
    const timing = estimateSeconds
      ? formatWeb(webId.AuditEstimate, {minutes: count.format(Math.ceil(estimateSeconds / 60))})
      : tr(webId.FirstAudit);
    el('restart-estimate').textContent = formatWeb(webId.AuditSummary, {count: count.format(notes), timing});
    const incomplete = state === 'incomplete';
    if (incomplete && !Number.isInteger(checked)) {
      el('restart-status').textContent = tr(webId.PreviousAuditIncomplete);
    } else if ((incomplete || state === 'complete') && Number.isInteger(checked)) {
      const issues = [
        ['WAV', storageAudit.wavIssues], [tr(webId.Metadata), storageAudit.metadataIssues],
        [tr(webId.Catalog), storageAudit.catalogIssues], [tr(webId.SyncQueue), storageAudit.queueIssues]
      ].filter(([, quantity]) => quantity > 0).map(([kind, quantity]) => count.format(quantity) + ' ' + kind);
      el('restart-status').textContent = (incomplete ? tr(webId.CheckIncomplete) : tr(webId.LastCheck)) + formatWeb(webId.CheckedNotes, {count: count.format(checked)}) +
        (issues.length ? formatWeb(webId.ReportedIssues, {issues: issues.join(', ')}) : tr(webId.NoIssues)) +
        (firstNote ? formatWeb(webId.FirstAffected, {id: firstNote}) : '') +
        (repaired ? formatWeb(webId.RebuiltIndexes, {count: count.format(repaired)}) : '');
    }
  } catch {
    el('restart-status').textContent = tr(webId.AuditUnavailable);
  }
}

let displayedRestart = 0;
async function checkRestartOutcome(ticket) {
  if (displayedRestart !== ticket || el('restart-note').hidden) return;
  let message = tr(webId.PromptInactive);
  try {
    const { confirmation } = await request('restart.status', {});
    if (displayedRestart !== ticket || el('restart-note').hidden) return;
    if (confirmation && confirmation.ticket === ticket) {
      if (confirmation.state === 'pending') {
        setTimeout(() => checkRestartOutcome(ticket), 3000);
        return;
      }
      if (confirmation.state === 'expired') message = tr(webId.RestartExpired);
      if (confirmation.state === 'cancelled') message = tr(webId.RestartCancelled);
      if (confirmation.state === 'confirmed') message = tr(webId.RestartConfirmed);
    }
  } catch {
    message = tr(webId.ReconnectStatus);
  }
  if (displayedRestart === ticket && !el('restart-note').hidden) {
    el('restart-status').textContent = message;
    displayedRestart = 0;
  }
}

function requestRestart(mode) {
  return run(async () => {
    const response = await request('restart.request', { mode });
    if (response.pending !== true) throw new Error(tr(webId.RestartPromptMissing));
    const prompt = tr(webId.RestartPromptHelp);
    displayedRestart = response.ticket || 0;
    if (displayedRestart) setTimeout(() => checkRestartOutcome(response.ticket), 31000);
    el('restart-status').textContent = prompt;
    status(prompt);
  });
}

async function showSettings(data) {
  const wasHidden = el('trash').hidden;
  show(data);
  await readStorageAudit();
  if (el('settings-content').hidden || el('trash').hidden) {
    el('trash-disclosure').open = false;
    trashRead = false;
    return;
  }
  if (wasHidden) openLinkedTrash();
  await readTrash();
}

async function run(action) {
  if (busy) return;
  busy = true;
  el('display-pages-fields').disabled = true;
  el('sleep-fields').disabled = true;
  document.querySelectorAll('main > :not(dialog) button').forEach(control => { control.disabled = true; });
  el('status').dataset.error = 'false';
  try {
    await action();
  } catch (error) {
    if (!passwordAccess) el('refresh').hidden = false;
    status(error.message || tr(webId.NoteUnreachable), true);
  } finally {
    busy = false;
    el('display-pages-fields').disabled = false;
    el('sleep-fields').disabled = false;
    document.querySelectorAll('main > :not(dialog) button').forEach(control => { control.disabled = false; });
    await readOpenedTrash();
  }
}

function refresh() {
  return run(async () => {
    status(tr(webId.ReadingSettings));
    const data = await request();
    await showSettings(data);
    status(data.ok ? '' : responseMessage(data, webId.ConnectOrPair), !data.ok);
  });
}

function save(op, fields, message, disconnect = false) {
  return run(async () => {
    status(op === 'auth.login' ? tr(webId.SigningIn) : tr(webId.SavingSettings));
    const revision = drafts.get(op)?.revision;
    if (op === 'auth.save' && savedTransport === 'USB') {
      // Renew the page's write permission before sending the password.
      const current = await request();
      if (!current.ok) throw new Error(responseMessage(current, webId.CheckUsb));
      if (!savedTarget || current.targetKey !== savedTarget || current.transport !== 'USB') {
        clearPasswords(...newPasswordFields);
        await showSettings(current);
        throw new Error(tr(webId.PasswordAgain));
      }
    }
    await request(op, fields);
    if (revision !== undefined && drafts.get(op).revision === revision) {
      if (op === 'wifi.save') clearPasswords('wifi-secret');
      if (op === 'auth.save') clearPasswords(...newPasswordFields);
      acceptDraft(op);
    }
    if (disconnect) {
      await showSettings({ ok: false, capabilities: {} });
      status(message);
      return;
    }
    try {
      await showSettings(await request());
      status(message);
    } catch {
      status(message + tr(webId.RefreshHint));
    }
  });
}

function pair(transport) {
  return run(async () => {
    const dialog = el('pair-dialog');
    const prompt = el('pair-prompt');
    const code = el('pair-code');
    const match = el('pair-match');
    let ticket;
    let cancelled = false;
    let confirmed = false;
    let submitted = false;
    let completed = false;
    const cancel = () => { cancelled = true; };
    el('pair-cancel').onclick = cancel;
    match.onclick = () => { confirmed = true; match.disabled = true; };
    dialog.oncancel = event => { event.preventDefault(); cancel(); };
    code.hidden = true;
    match.hidden = true;
    match.disabled = false;
    prompt.textContent = transport === 'usb'
      ? tr(webId.ConnectCable)
      : tr(webId.PairButtons);
    dialog.showModal();
    status('');
    try {
      const started = await request('pair.start', { transport });
      ticket = started.ticket;
      if (typeof ticket !== 'string' || !ticket) throw new Error(tr(webId.PairStartFailed));
      const deadline = Date.now() + 100000;
      while (Date.now() < deadline) {
        if (cancelled) return status(tr(webId.PairCancelRequested));
        if (confirmed && !submitted) {
          submitted = true;
          await request('pair.confirm', { ticket, accepted: true });
          code.hidden = true;
          match.hidden = true;
          prompt.textContent = tr(webId.ConfirmIfPrompted);
        }
        const result = await request('pair.status', { ticket });
        if (result.state === 'paired') {
          completed = true;
          try { await showSettings(await request()); } catch { /* Pairing has already been saved. */ }
          return status(tr(webId.PairAdded));
        }
        if (result.state === 'cancelled') return status(tr(webId.PairCancelled));
        if (result.state === 'failed') throw new Error(responseMessage(result, webId.PairFailed));
        if (result.state === 'confirm' && !submitted) {
          if (typeof result.code !== 'string' || !/^\d{6}$/.test(result.code)) {
            throw new Error(tr(webId.InvalidCode));
          }
          prompt.textContent = tr(webId.ConfirmCode);
          code.textContent = result.code;
          code.hidden = false;
          match.hidden = false;
        }
        await new Promise(resolve => setTimeout(resolve, 600));
      }
      throw new Error(tr(webId.PairTimeout));
    } finally {
      dialog.close();
      if (ticket && !completed) {
        await request('pair.confirm', { ticket, accepted: false }).catch(() => {});
      }
    }
  });
}

el('refresh').addEventListener('click', refresh);
el('restart-normal').addEventListener('click', () => requestRestart('restart'));
el('restart-audit').addEventListener('click', () => requestRestart('audit'));
el('display-pages-form').addEventListener('submit', event => {
  event.preventDefault();
  if (!el('display-pages').hidden) {
    const fields = { pages: displayPages.join('') };
    if (!el('page-wrap-field').hidden) fields.wrap = el('page-wrap').checked;
    save('pages.save', fields, tr(webId.PagesSaved));
  }
});
el('wireless-form').addEventListener('submit', event => {
  event.preventDefault();
  const choice = el('wireless-choice').value;
  if (!el('wireless-priority').hidden && ['wifi', 'bluetooth'].includes(choice)) {
    save('wireless.save', { preferBluetooth: choice === 'bluetooth' }, tr(webId.PrioritySaved));
  }
});
el('radios-form').addEventListener('submit', event => {
  event.preventDefault();
  if (el('wireless-radios').hidden) return;
  const wifiEnabled = el('wifi-enabled').checked;
  const bluetoothEnabled = el('bluetooth-enabled').checked;
  const disconnect = (!wifiEnabled && savedTransport.startsWith('Wi-Fi')) ||
    (!bluetoothEnabled && savedTransport === 'BLE');
  save('radios.save', { wifiEnabled, bluetoothEnabled }, disconnect
    ? tr(webId.WirelessSavedReconnect)
    : tr(webId.WirelessSaved), disconnect);
});
el('developer-mode-form').addEventListener('submit', event => {
  event.preventDefault();
  if (!el('developer-mode').hidden && savedTransport === 'USB') {
    save('developer.save', { enabled: el('developer-mode-enabled').checked === true }, tr(webId.DeveloperModeSaved));
  }
});
el('sync-timing-form').addEventListener('submit', event => {
  event.preventDefault();
  const mode = el('sync-mode').value;
  if (!el('sync-timing').hidden && ['0', '1', '2', '3'].includes(mode)) {
    save('sync.save', { mode: Number(mode) }, tr(webId.TimingSaved));
  }
});
el('sleep-form').addEventListener('submit', event => {
  event.preventDefault();
  const minutes = el('sleep-minutes').valueAsNumber;
  if (!el('sleep-timeout').hidden && Number.isInteger(minutes) && minutes >= 1 && minutes <= 99) {
    save('sleep.save', { minutes }, tr(webId.SleepSaved));
  }
});
el('sleep-default').addEventListener('click', () => {
  if (!el('sleep-timeout').hidden) save('sleep.save', { minutes: 0 }, tr(webId.SleepRestored));
});
el('access-login-form').addEventListener('submit', event => {
  event.preventDefault();
  if (el('access-login').hidden) return;
  const password = el('access-password').value;
  clearPasswords('access-password');
  save('auth.login', { password }, tr(webId.SignedIn));
});
el('note-protection-form').addEventListener('submit', event => {
  event.preventDefault();
  if (el('note-protection-form').hidden || savedTransport !== 'USB') return;
  save('auth.policy', { required: el('note-protection').checked }, tr(webId.ProtectionSaved));
});
el('note-password-form').addEventListener('submit', event => {
  event.preventDefault();
  if (el('note-password').hidden) return;
  const old = el('note-password-old');
  const password = el('note-password-new');
  const repeat = el('note-password-repeat');
  const fields = { old: old.value, password: password.value, repeat: repeat.value };
  save('auth.save', fields, tr(webId.PasswordSaved));
});
el('note-password-logout').addEventListener('click', () => save('auth.logout', {}, tr(webId.SignedOut)));
el('note-form').addEventListener('submit', event => {
  event.preventDefault();
  const fields = { name: el('note-name').value.trim(), language: el('note-language').value };
  if (!el('note-codex-limit-row').hidden) fields.weeklyCodexLimit = el('note-codex-limit').value === 'weekly';
  save('settings.save', fields, webText[fields.language === 'sk' ? 0 : 1][webId.SettingsSaved]);
});
el('wifi-form').addEventListener('submit', event => {
  event.preventDefault();
  const ssid = el('wifi-name').value;
  const password = el('wifi-secret').value;
  if (!password && !keepsWifiPassword && savedNetworks.includes(ssid)) {
    status(tr(webId.UpdatePassword), true);
    el('wifi-secret').focus();
    return;
  }
  save('wifi.save', { ssid, password }, tr(webId.NetworkSaved));
});
el('bridge-form').addEventListener('submit', event => {
  event.preventDefault();
  const draft = drafts.get('bridge.save');
  const previous = JSON.parse(draft.saved);
  const fields = ['name', 'weatherLocation', 'holidayCountry'];
  const changes = {};
  draft.values().forEach((value, i) => {
    if (value !== previous[i]) changes[fields[i]] = value.trim();
  });
  save('bridge.save', {changes}, tr(webId.BridgeSaved));
});
el('kubo-processing').addEventListener('change', () => {
  el('kubo-processing-fields').hidden = !el('kubo-processing').checked;
});
el('bridge-processing-form').addEventListener('submit', event => {
  event.preventDefault();
  save('bridge.processing.save', {
    mode: el('kubo-processing').checked ? 'kubo' : 'transcribe',
    taskList: el('kubo-task-list').value.trim(),
    calendarId: el('kubo-calendar').value.trim()
  }, tr(webId.BridgeProcessingSaved));
});
el('kubo-check-login').addEventListener('click', () => run(async () => {
  status(tr(webId.CheckingCodex));
  await request('bridge.processing.check', {});
  status(tr(webId.CodexSignedIn));
}));
el('bridge-address-form').addEventListener('submit', event => {
  event.preventDefault();
  save('bridge.address', { address: el('bridge-address').value.trim() }, tr(webId.AddressSaved));
});
el('recorder-archive').addEventListener('submit', event => {
  if (el('recorder-archive').hidden) { event.preventDefault(); return; }
  if (savedTransport !== 'USB' && savedTransport !== 'BLE') return;
  event.preventDefault();
  if (!savedTarget) return;
  return run(async () => {
    // Bridge hands off BLE access through an HttpOnly archive cookie.
    if (savedTransport === 'BLE') await request('archive.open', {});
    try {
      window.sessionStorage.setItem('note.archive.target', savedTarget);
      window.sessionStorage.setItem('note.archive.transport', savedTransport);
      window.location.assign('/archive');
    } catch { status(tr(webId.SettingsReadFailed), true); }
  });
});
el('move-all-form').addEventListener('submit', event => {
  if (el('memories').hidden || el('move-all-confirmation').value !== 'MOVE ALL') event.preventDefault();
});
window.addEventListener('hashchange', openLinkedTrash);
el('trash-disclosure').addEventListener('toggle', () => {
  if (!trashIsOpen()) {
    trashRead = false;
    return;
  }
  return readOpenedTrash();
});
el('trash-more').addEventListener('click', () => run(appendTrashPage));
el('trash-retention-form').addEventListener('submit', event => {
  event.preventDefault();
  if (trashIsOpen()) changeTrash('trash.retention', { days: el('trash-days').valueAsNumber }, tr(webId.RetentionSaved));
});
el('trash-empty').addEventListener('click', () => {
  el('trash-confirmation').value = '';
  el('trash-dialog').showModal();
});
el('trash-cancel').addEventListener('click', () => el('trash-dialog').close());
el('trash-empty-form').addEventListener('submit', event => {
  event.preventDefault();
  if (!trashIsOpen() || el('trash-confirmation').value !== 'EMPTY TRASH') return;
  el('trash-dialog').close();
  emptyTrash();
});
el('save-order').addEventListener('click', () => save('bridge.order', { ids: bridgeOrder.map(peer => peer.id) }, tr(webId.OrderSaved)));
el('pair-usb').addEventListener('click', () => pair('usb'));
el('pair-ble').addEventListener('click', () => pair('ble'));
el('pair-enable').addEventListener('click', () => save('pair.enableBle', {}, tr(webId.PairingWindow)));
const values = (...ids) => () => ids.map(id => el(id).value);
trackDraft('settings.save', 'note-form', values('note-name', 'note-language', 'note-codex-limit'));
trackDraft('wifi.save', 'wifi-form', () => [el('wifi-name').value, Boolean(el('wifi-secret').value)]);
trackDraft('auth.policy', 'note-protection-form', () => [el('note-protection').checked]);
trackDraft('auth.save', 'note-password-form', () => newPasswordFields.map(id => Boolean(el(id).value)));
trackDraft('pages.save', 'display-pages-form', () => [displayPages.join(''), el('page-wrap').checked === true]);
trackDraft('sync.save', 'sync-timing-form', values('sync-mode'));
trackDraft('developer.save', 'developer-mode-form', () => [el('developer-mode-enabled').checked]);
trackDraft('wireless.save', 'wireless-form', values('wireless-choice'));
trackDraft('radios.save', 'radios-form', () => [el('wifi-enabled').checked, el('bluetooth-enabled').checked]);
trackDraft('sleep.save', 'sleep-form', values('sleep-minutes'));
trackDraft('bridge.save', 'bridge-form', values('bridge-name', 'weather-location', 'holiday-country'), false);
trackDraft('bridge.processing.save', 'bridge-processing-form', () =>
  [el('kubo-processing').checked === true, el('kubo-task-list').value, el('kubo-calendar').value], false);
trackDraft('bridge.address', 'bridge-address-form', values('bridge-address'));
trackDraft('bridge.order', 'bridge-order', () => bridgeOrder.map(peer => peer.id));
trackDraft('trash.retention', 'trash-retention-form', values('trash-days'));

for (const id of ['access-password', 'wifi-secret', ...newPasswordFields]) {
  el(id + '-eye').addEventListener('click', () => showPassword(id, el(id).type === 'password'));
}
const passwordStrengthHelp = () => [
  tr(webId.WeakHelp),
  tr(webId.StrongHelp),
  tr(webId.StrengthExplanation),
].join('\n\n');
for (const id of ['note-password-new', 'wifi-secret']) {
  el(id + '-strength-help').textContent = passwordStrengthHelp();
  el(id).addEventListener('input', () => showPasswordStrength(id));
}
for (const id of ['note-password-new', 'note-password-repeat']) {
  el(id).addEventListener('input', showPasswordMatch);
  el(id).addEventListener('change', showPasswordMatch);
}
applyWebLanguage(initialPageLanguage());
refresh();
</script>
</body>
</html>
)PALAHTML"
