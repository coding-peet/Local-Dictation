param(
    [string] $OutputDir,
    [string] $ArduinoJsonInclude,
    [string] $VsEnvironment = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
)

$ErrorActionPreference = 'Stop'
$note = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
$vcvars = (Get-Item -LiteralPath $VsEnvironment).FullName
if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    . (Join-Path $PSScriptRoot '..\..\..\scripts\BuildStorage.ps1')
    $OutputDir = Get-BuildRunPath -Project Kubo-Note
}
Write-Output "Host test output: $OutputDir"
$stage3Output = (New-Item -ItemType Directory -Path $OutputDir -Force).FullName
$include = Join-Path $stage3Output 'stage3_archive_handlers.inc'

py -B (Join-Path $PSScriptRoot 'prepare_stage3_archive_host.py') $include `
    --recording-screen (Join-Path $stage3Output 'recording_screen_host.inc') `
    --wifi-intake (Join-Path $stage3Output 'stage3_wifi_intake.inc') `
    --silent-work (Join-Path $stage3Output 'stage3_silent_work.inc') `
    --display-pages (Join-Path $stage3Output 'stage3_display_pages.inc') `
    --home-result (Join-Path $stage3Output 'stage3_home_result.inc') `
    --archive-settings-version (Join-Path $stage3Output 'archive_settings_version.inc')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$viewTests = ''
if ($ArduinoJsonInclude) {
    $jsonHeaders = (Get-Item -LiteralPath $ArduinoJsonInclude).FullName
    $viewTests = @"
cl /nologo /EHsc /std:c++17 /utf-8 /I"$jsonHeaders" "$note\tests\test_stage3_workspace_view.cpp" /I"$note\pala_note\src\app" /Fe:test_stage3_workspace_view.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_workspace_view.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 Workspace view cases passed.
cl /nologo /EHsc /std:c++17 /utf-8 /I. /I"$jsonHeaders" "$note\tests\test_stage3_workspace_cache.cpp" /I"$note\pala_note\src\app" /Fe:test_stage3_workspace_cache.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_workspace_cache.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 Workspace wake cache cases passed.
cl /nologo /EHsc /std:c++17 /utf-8 /I. /I"$jsonHeaders" /I"$note\pala_note\src\app" "$note\tests\test_archive_settings_version.cpp" /Fe:test_archive_settings_version.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_archive_settings_version.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 archive capability and BLE frame cases passed.
cl /nologo /EHsc /std:c++20 /utf-8 /I. /I"$jsonHeaders" /I"$note\pala_note\src\app" "$note\tests\test_stage3_wifi_intake.cpp" /Fe:test_stage3_wifi_intake.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_wifi_intake.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 Wi-Fi intake receipt and queue cases passed.
"@
}
$captureFixture = Join-Path $stage3Output ("long-recording-" + [Guid]::NewGuid().ToString("N"))
[void][IO.Directory]::CreateDirectory($captureFixture)
$launcher = Join-Path $stage3Output 'stage3-host-tests.cmd'
@"
@echo off
set "PATH=%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem;%SystemRoot%\System32\WindowsPowerShell\v1.0"
call "$vcvars" >nul
if not "%errorlevel%"=="0" exit /b %errorlevel%
set "NOTE=$note"
cl /nologo /EHsc /std:c++20 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_home_result.cpp" /Fe:test_stage3_home_result.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_home_result.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 paired Home result cases passed.
cl /nologo /EHsc /std:c++17 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_recorder_date_choice.cpp" /Fe:test_recorder_date_choice.exe /link crypt32.lib
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_recorder_date_choice.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Recorder Calendar date choice cases passed.
cl /nologo /EHsc /std:c++17 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_display_pages.cpp" /Fe:test_stage3_display_pages.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_display_pages.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 monthly display page cases passed.
cl /nologo /EHsc /std:c++20 /utf-8 /DPALA_SPEECH_STREAM_HOST_TEST /I"%NOTE%\tests" /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_speech_stream.cpp" "%NOTE%\pala_note\src\app\speech_stream.cpp" /Fe:test_stage3_speech_stream.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_speech_stream.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 speech stream cases passed.
cl /nologo /EHsc /std:c++20 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_archive_host.cpp" /Fe:test_stage3_archive_host.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_archive_host.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 archive cases passed.
cl /nologo /EHsc /std:c++17 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_archive_settings_read.cpp" /Fe:test_archive_settings_read.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_archive_settings_read.exe "$captureFixture-settings"
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 USB and BLE archive file cases passed.
cl /nologo /EHsc /O2 /std:c++17 /utf-8 /I. /DPALA_TEST_RECORDING_SCREEN "%NOTE%\tests\test_long_recording.cpp" /Fe:test_long_recording.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_long_recording.exe "$captureFixture"
if not "%errorlevel%"=="0" exit /b %errorlevel%
cl /nologo /EHsc /std:c++20 /utf-8 /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_archive_month_job.cpp" /Fe:test_stage3_archive_month_job.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_archive_month_job.exe "%CD%\archive-month-fixture.job"
if not "%errorlevel%"=="0" exit /b %errorlevel%
echo Stage 3 archive deletion job cases passed.
cl /nologo /EHsc /std:c++20 /utf-8 /I. /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\test_stage3_silent_work.cpp" /Fe:test_stage3_silent_work.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
test_stage3_silent_work.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
for %%R in (full partial error delivered) do (
  test_stage3_silent_work.exe sleep %%R "$captureFixture-rtc"
  if errorlevel 1 exit /b 1
  if not errorlevel 0 exit /b 1
  test_stage3_silent_work.exe wake %%R "$captureFixture-rtc"
  if errorlevel 1 exit /b 1
  if not errorlevel 0 exit /b 1
)
echo Stage 3 Home outcomes survived deep-sleep restart cases.
for %%T in (test_recorder_work test_note_ui_locale test_companion_agenda test_ask_transfer test_recording_sync_interrupt test_sync_queue_file test_stage3_diagnostic_events test_delivery_journal test_capture_slots test_app_recovery test_bluetooth_handoff) do (
  cl /nologo /EHsc /O2 /std:c++20 /utf-8 /I"%NOTE%\pala_note\src\app" "%NOTE%\tests\%%T.cpp" /Fe:%%T.exe
  if errorlevel 1 exit /b 1
  if not errorlevel 0 exit /b 1
  %%T.exe
  if errorlevel 1 exit /b 1
  if not errorlevel 0 exit /b 1
)
echo Stage 3 localization, Companion, manual sync and backlog cases passed.
$viewTests
cl /nologo /EHsc /std:c++17 /utf-8 "%NOTE%\tests\stage3_mcp_note_helper.cpp" /Fe:stage3_mcp_note_helper.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
cl /nologo /EHsc /std:c++17 /utf-8 "%NOTE%\tests\test_recording_owner.cpp" /Fe:test_recording_owner.exe
if not "%errorlevel%"=="0" exit /b %errorlevel%
"@ | Set-Content -LiteralPath $launcher -Encoding ascii

Push-Location -LiteralPath $stage3Output
try { & $env:ComSpec /d /c stage3-host-tests.cmd } finally {
    Pop-Location
    if (Test-Path -LiteralPath "$captureFixture-rtc") { Remove-Item -LiteralPath "$captureFixture-rtc" }
}
exit $LASTEXITCODE
