# Stage 3 PC acceptance

## RC22 acceptance on PC, 23 December 2026

Run the Stage 3 host suite with ArduinoJson, then the Python suite with
the owner and MCP helpers, Android SDK and JDK. The final Python run
passed 691 tests with no skips. All 57 web tests and 196 local API tests
passed. The unchanged Windows Core assembly from the RC21 build passed
668 tests under Visual Studio Test Platform. These 1,612 checks exclude
native tests and physical device runs.

The native suite wrote 57,600,000 synthetic frames across 12 WAV parts.
The input and output CRC32 values both matched 2f6f41f8. A separate
clock test ran 1,080 four-minute cycles across a 32-bit uptime wrap.
It exercised USB detach debounce, cancellation by a settings change,
manual resume after REC and the sleep deadline. The 72 hours of virtual
time do not count toward the physical endurance trial.

The diagnostic trace reader still accepts RC21 interrupt evidence
offline. The live USB tool requires the current diagnostic image.
For a synthetic take, use fixture_timing with the actual fixture-rec
edge and scenario. Reject a different edge, duration or signal CRC.

### Managed Bridge

A Windows reader holding the status file for the first replacement left
the previous status visible on RC21. The new tests cover a single blocked
attempt on each transition and a lock that persists through every retry.
The retry delays add up to 150 ms. If the file remains locked, preserve
the previous JSON and allow shutdown.

Test the TCP bind with a reverse lookup spy. Simulate two listeners and
hold service registration until the first status callback. Both addresses
must be reported before mDNS publication. Direct Listener users still
publish immediately. The suite also checks TLS identity and local mDNS
resolution. A slow registration can still delay subsequent heartbeats.
The cause of the historical slow startup remains unconfirmed.

Separately, use a temporary profile, a synthetic certificate and a
loopback HTTPS listener on an ephemeral port. Use the managed ownership
ID to correlate startup. The virtual environment launcher and the
Python runtime may have different process IDs on Windows. End the test
worker abruptly after two requests, start it again with the same profile
and close the second worker through its control pipe.

Ten forced exits and ten explicit restarts passed. The managed status
appeared in 0.277 to 0.366 seconds for these 20 local starts. Each
listener rejected one invalid request and accepted one paired request.
This isolates the process lock, status file and TLS handler. It does
not measure real network discovery or automatic desktop supervision.

### Transport and storage recovery

- Use the RC20 stress suite with 30 USB, 30 BLE and 30 HTTP submissions.
  Interrupt 10 additional transfers, then replay. Check the original
  audio, saved transcript, delivery record and attempt owner for each ID.
- Fail recognition for ten new submissions. Replay over another link,
  observe the backoff, admit fresh audio meanwhile and recreate the
  Bridge after committing a part but before clearing the pending row.
- Fail the second part of a transcript over 32 kB. Verify the complete
  archived text, the Note preview and exactly one destination write.
- Send four simultaneous HTTP copies of each of ten submissions, plans
  and writes. All replies must agree and exactly ten tasks must exist.

These are isolated transports, recognition callbacks and destination
accounts. No real Tasks or Calendar entries are part of these counts.

### Local inference across the five-minute boundary

Repeat the five RC21 cases with the hash-checked synthetic Slovak sample.
Use the active Local Dictation API on 127.0.0.1 port 48125, checking that
it is ready and idle before each recognition call. Use the existing
openai/whisper-large-v3 model. Keep each segmented transcription store
in its own temporary directory. The measurements include both parts,
local intake and recognition. They are separate from physical USB tests.

| Input | Matched words | Elapsed seconds |
| --- | ---: | ---: |
| Clean | 10/10 | 37.691 |
| Noise under speech | 10/10 | 27.479 |
| Quiet start | 10/10 | 27.088 |
| Quiet end | 10/10 | 22.859 |
| Noise only | No words | 1.738 |

## RC21 acceptance on PC, 23 December 2026

Run the Stage 3 native suite with ArduinoJson, then the Note Python suite
with its native owner and MCP helpers. Use a fresh Git test directory on
this Windows machine for generated executables. All 681 Python tests and
57 web tests passed. Set the Android SDK and JDK paths to include
the phone snapshot test.

One pre-push run missed the managed Bridge's running status within the
eight-second test window. The isolated profile test passed in 1.02 s
on retry. The full suite then passed all 681 cases without skips in
80.68 s with the same timeouts. The cause of the first failure remains
unconfirmed.

The native suite passed, including one simulated hour with 57,600,000
frames, 12 WAV parts and matching CRC32 2f6f41f8.

The Windows Core suite passed 668 tests and the local API suite passed
196 tests. Together with the Note Python and web suites, 1,602 tests
passed. This count excludes native checks and device trials. The Windows
candidate was built separately before the controlled deployment.

### USB journal after delivery

Delay the first usable challenge for 3.93 seconds and check that only
HELLO repeats. A six-second delay fails after two attempts. A rejected
unwatched AUTH stops before the first read. The BLE test still sends
each request once.

### Regressions reproduced on RC20

- The last blocking write to the speaker could hide a REC press. The
  streaming regression now holds REC during the last write and checks the
  recorded edge. The native worker passed 20 repeats. A separate harness
  exercised playWavFile with a simulated codec, including all five drain
  writes and a no-button control. A real spoken first word remains a
  separate check.
- A date could expire before the confirmation prompt. The native tests
  cover one remaining valid choice, no available choices and expiry during
  the prompt. A simulated Calendar insert with a lost reply reconciled
  the existing event. An expired appointment without an event stayed
  pending across three attempts with no insert.
- An older Workspace response could overwrite a newer snapshot. The
  regression checks retention of both views after wake and the original
  expiry. Access denial is still processed first.

### Five-minute speech boundary

Use the verified synthetic two-sentence Slovak reference from
stage3_quiet_voice.py and the same seeded background for each comparison.
Run SegmentedTranscription with temporary SQLite state. Feed each nonempty
inference window through Bridge.transcribe_local on loopback port 48125
using the installed openai/whisper-large-v3 model. This used the existing
Local Dictation service and did not run a second model instance.

| Case | RC20 words | RC21 words | Expected words |
| --- | ---: | ---: | ---: |
| Clean speech | 10 | 10 | 10 |
| Speech with noise | 35 | 10 | 10 |
| First words attenuated | 35 | 10 | 10 |
| Last words attenuated | 35 | 10 | 10 |
| Noise only | 33 | 0 | 0 |

The original code passed only the clean control. The candidate matched
all five references word for word, including accents. Comparison ignores
punctuation and case. Adding the quiet 4 kHz tone safeguard left all ten
inference buffers byte-identical to the ones used in the comparison.
This test covers synthetic noise at -60 dBFS and 18 dB attenuation.
It does not measure field performance or other models. The subsequent
[grey Note trials](pala-note-stage3-physical-tests.md#automatic-delivery-on-battery-power-23-december-2026)
cover two short recordings through the restarted Bridge.

## RC20 USB and delivery reliability, 22 December 2026

### Real Bridge with simulated devices and providers

Run the full Note Python suite and the Stage 3 native host suite. Use
the Git build root on this PC for executables and temporary folders.
The native card helper in test_work4_owner_replay.py ran from there.
All three ownership replay tests passed without changing Windows policy.

The focused test in devices/kubo-note/tests/test_rc20_transport_stress.py
runs without device connections, model inference or a Google account.

| Synthetic recordings | Path | Result |
| ---: | --- | --- |
| 30 | USB command stream | 30 confirmed |
| 30 | Encrypted BLE frames and binary audio | 30 confirmed |
| 30 | In-memory HTTP requests | 30 confirmed |
| 10 | Interrupted USB with BLE and HTTP recovery | 10 confirmed |

For each offline item, interrupt before READ, before PART-ACCEPTED and
before WORK-DONE. Reopen the Bridge on the same SQLite files. Recover
the intake receipt over BLE without downloading accepted audio again.
Reconcile the provider receipt over HTTP. Check the WAV bytes, CRC,
digest, transcript, owner and note ID. All 100 records matched, with
exactly 100 task creations and 100 confirmed deliveries.

A separate provider test interrupts list verification, readback after
a successful insert and the response containing the new task ID.
After restarting the Bridge, retry and reconcile each item. The first
two cases end with one confirmed task each. A lost ID leaves a single
unconfirmed task and a pending receipt. No second insert is allowed.

### USB framing and recovery

- Reproduce a dropped final delimiter with a simulated CDC driver.
  Cover five frame lengths, full and short initial writes and zero,
  one or two rejected delimiter writes. Bound the retry to one byte.
- Keep a partial command in the simulated Note input buffer. A short
  host write or a second interrupted PUT used to leave the device busy
  on the next HELLO. Verify that the client terminates the line and
  consumes the signed Workspace reply before CLOSE. Check that late
  acknowledgements never authorize a commit.
- Keep a 2,400 ms reconnect window after closing a partial manual
  USB upload with accepted data. Check timer wrap, the two-second
  watcher interval, no renewal by status probes and cancellation on
  detach or changed request IDs. Button and sleep checks remain active.
- Simulate a challenge arriving after 3.93 s when checking manual
  Home requests. Allow up to five seconds on the second HELLO for that
  operation, including when initiated by the attachment watcher. Keep
  the normal three-second retry for other USB operations. Neither path
  issues a third HELLO for the same timeout or replays an application write.
- Verify final recorder labels, trial and diagnostic families and
  rejection of a downgrade before pairing in the installer.

### Regression results

- Both PlatformIO environments built and passed version, partition
  and embedded image digest checks.
- The Stage 3 native host suite passed. The synthetic one-hour input
  had 57,600,000 frames in 12 parts with matching CRC32 2f6f41f8.
- All 676 Kubo Note Python tests passed, including the card helper
  and both RC20 stress tests. All 57 web tests passed.
- All 196 backend and 668 Local Dictation Core tests passed.

These checks do not measure real speech quality, radio throughput,
or continuous uptime. See the physical test report for the white Note.

## RC19 recovery and radio handoff, 22 December 2026

Run the Stage 3 native host tests with the ArduinoJson include path.
The diagnostic build is trial2-diag11. The regular build is stage3-rc19.

- The recorder tests cover a stopped microphone whose buffers are still
  draining, an attached unpublished take and a separate open save window.
  Each blocks a reset. Both slots must be idle before recovery.
- Recovery tests cover button overlap, boot with held keys, release skew,
  timer wrap, protected work, stalled progress and the second-boot guard.
- The BLE handoff tests simulate 1,000 cycles and cover start, stop,
  disconnect, callback failures and connection races. Host checks do not
  establish the memory behaviour of the physical Bluetooth controller.
- The web server retained 12 direct routes across ten simulated entries.
  Before the guard, ten entries left 120. Access checks and per-session
  cleanup remained in place. Synthetic archive failures exercised HTTP
  503, missing files, short streams and recording preemption.
- The Windows native suite passed, including the hour-long synthetic
  recording with identical microphone and WAV CRCs. Python ran 665 tests
  successfully. The separate test_work4_owner_replay.py module that builds
  card.exe was excluded following a Windows application-control block.

See pala-note-stage3-physical-tests.md for the device results.

## RC18 transport candidate, 22 December 2026

### Interrupted two-button hold on Home and Agenda

The RC18 host fixture reproduced a premature Wi-Fi entry before the fix.
It pressed both switches at 100 ms, released one at 200 ms, then pressed
it again at 3,300 ms while the other stayed down. The first Agenda poll
after the second press opened Companion. The uninterrupted overlap had
only just started.

Home and Agenda now use the same handler. It checks the latest press
timestamp from each switch, even when the display update prevented the
foreground loop from observing a release. The first sample on the current
screen starts the timer. A long hold requires 3,000 ms of continuous
overlap. A short chord on Home requests Bluetooth once both buttons
are up.

The Windows native fixture exercised the actual Home and Agenda handlers
with simulated switches and service calls. It passed these checks.

- Either switch can lift first without carrying hold time into a new press.
- A release and re-press between polls restart the timer.
- The 2,999 ms and 3,000 ms boundary works across clock rollover.
- A short simultaneous press from Home requests Bluetooth once.
- A double click of either individual switch requests neither radio.
- Three 70 ms REC presses with 85 ms gaps request one manual sync.

The fixture supplies the switch levels and simulates the event queue.
It does not exercise GPIO interrupt latency, actual radio startup or
delivery. All 37 targeted Python checks passed with the Bridge environment.
This reproduction does not establish the cause of the operator's gesture
or the separate SD directory errors on 16A8.

Both ESP32-S3 profiles compiled. These images contain the entry timing
change and were not used for the earlier physical tests. The diagnostic
version string is still diag10. Identify the candidate by SHA-256.

| Profile | Image bytes | SHA-256 |
| --- | ---: | --- |
| Stage 3 | 2,811,552 | `f30c570b698297b0a32ccabcdbbcb80f4a3eea517f3cbdaea64dedce81d8220f` |
| Stage 3 diagnostic | 2,870,016 | `6176a5141ffc28b2811d04033985cd1ac8caaf55cc48dd2a52fe3ff90e3970c8` |

### Reproduction on the development Note

The paired development Note ending in 16A8 reported
`2.0.0-stage3-trial2-diag8`. A standalone diagnostic read timed out in
five consecutive sessions even when authentication and status worked.

In three more sessions the host saw no diagnostic bytes during the
initial 650 ms observation. After the following status query it received
the complete 192-byte diagnostic frame followed by the status frame.
The leading newline counts toward the 192 bytes. The device reported
Home, no active sync or processing, and a ready queue. This firmware
did not report pending counts in its USB settings response.

A separate status-only check stopped at the first missed CLOSE
acknowledgement with a shortened two-second limit. Three sessions with
the normal six-second limit completed with a median of 29 ms and a
maximum of 33 ms. Each used one HELLO, AUTH, status and CLOSE. This
sample is too small to estimate the failure rate.

The first RC18 build separated the final newline for multiples of
64. The white development Note (16A8) also held a 193-byte diagnostic
reply until another request arrived. One 59-byte status reply was
similarly delayed. Packet length alone did not explain these failures.

The revised build drains the transmit queue after each complete USB
frame and adds an empty line, as for DATA. Bluetooth retains its own
framing. The native regression checks 16, 59, 64, 128, 192 and 193 bytes,
including short writes. A separate client test verifies a multi-block
transfer with the extra delimiters and one COMMIT. The receive buffer
test covers a full line plus a preceding burst. These observations do
not establish the cause of the earlier AUTH or WORKSPACE-PUT failures
on the grey production Note (B128).

### PC results

After the second USB change, the full Stage 3 native test script
passed again. A targeted run of 134 Python tests passed, including
the new multi-block client regression. The broader results below
are from the initial RC18 run.

- 662 Note and Bridge tests passed. The independent recording owner
  helper ran with synthetic receipts. The three tests in
  `test_work4_owner_replay.py` were excluded because Windows previously
  blocked their `card.exe` fixture. No security settings changed.
- 57 web tests, 196 backend tests and 668 Windows core tests passed.
  The staged Bridge passed its manifest and bilingual loopback check.
- Nine synthetic transport scenarios passed 20 times each. These include
  a lost Workspace acknowledgement, USB to BLE handoff, connection loss,
  stale scan callbacks, short lock contention and the first manual
  refresh during a background read over each transport.
- 15 native test programs passed. Seven additional translation units
  passed compile-time assertions. The tests cover the USB boundary,
  BLE framing, Wi-Fi association without a paired Bridge, failed Home,
  a busy recognizer, pending Workspace, REC priority, queue recovery and
  four sleep and wake outcomes. Each test used a private Git build folder.

### Candidate identification

Both images fit the 0x330000-byte application partition. The embedded
versions and appended SHA-256 digests were verified. Only the diagnostic
image contains the Stage 3 diagnostic command handler. The installer
identifies this profile by its existing trial and diagnostic version scheme.

| PlatformIO environment | Version | Image bytes | SHA-256 |
| --- | --- | ---: | --- |
| pala_note_stage3 | 2.0.0-stage3-rc18 | 2811424 | 2ccb966f9f5605617846d0bb9a90b6ced24f94c3ec1ed68b767d64b6fc1d2def |
| pala_note_stage3_diagnostic | 2.0.0-stage3-trial2-diag10 | 2869872 | 83322fd239962bd2c1566361c44c33ca699412821a08ad4859ea65d9882d59ef |

### Physical acceptance remaining

See [the physical test record](pala-note-stage3-physical-tests.md)
for the white development Note (16A8), its verified update, boot timing,
USB boundary tests, uncabled BLE reconnects and Wi-Fi Companion access.

1. Exercise a first triple press and the complete WORKSPACE-PUT path.
   Interrupt with REC and reconnect without repeating a delivery.
2. Check end-to-end Bridge sync over BLE without a cable and over
   Wi-Fi with BLE disabled. Verify the Note, the pending counts and
   the actual destination receipt.
3. Include unavailable and busy Bridge cases and a return from sleep.
   Keep the grey production Note (B128) separate from these results.

## Material sign-in progress, 4 December 2026

The Settings page and the Wi-Fi login page replace the password form with
a Material progress panel and use the existing Note logo as a PNG tab icon.
The Stage 3 build contains both pages. Its application SHA-256 is
`1bbeaed8d7146045d72bec1331bdbd638f1fb9b15b7f300c89b4a80653635589`.

Edge accepted the Settings page with a delayed synthetic response. The
password form remained hidden, the localized progress panel was the only
visible section, and the form returned after rejection. A valid retry
opened authenticated Settings. The favicon decoded in the browser, and
the light and dark progress panels were inspected. The 48 JavaScript
tests and 42 Settings Bridge tests passed.

The Stage 3 image with the new Wi-Fi page was installed on B128. The
verified 8 MiB backup and flash receipt are under
`C:/Git/Local-Dictation/backups/b128-material-sign-in-20261204-195848`.
The full readback matched the material sign-in application image, and all
bytes outside the application matched the pre-write backup. Live Wi-Fi
sign-in and its animation remain to be checked on Pnet3.

The live BLE page was first served from a temporary loopback listener
while the managed Settings process still held the earlier page. After the approved Local Dictation
integration restart, Open Note settings launched the normal listener on a
new port. An HTTP readback matched the current shared page byte for byte,
including the Material panel and tab icon. The managed HTTPS Bridge
resumed on its approved interface.

Cable-free B128 BLE acceptance passed on the normal Settings page. The
operator's screenshot shows the Material panel and the Slovak sign-in
status with the entire password form hidden. Chrome then showed a
successful sign-in, connected via BLE, with authenticated Settings
visible and the progress panel hidden. The tab icon was present and the
B128 did not enumerate over USB. Wi-Fi acceptance remains deferred to
Pnet3.


## B128 sign-in progress build, 4 December 2026

The B128 ROM confirmed the target MAC before writing the application at
0x10000. The 8 MiB backup and verification receipt are under
`C:/Git/Local-Dictation/backups/b128-login-pending-20261204-20261204-173228`.
A full hardware readback matched the candidate application, SHA-256
`9de7a60a34706cf0a26054898c2748ec9dfca5b3dc7f85142b430ac037565074`,
and matched the backup everywhere outside the application. The candidate
reports `v2.0.0-stage3-rc14`.

On the follow-up, the passive monitor identified the paired B128 Settings
advert at 19:22:16 without B128 USB enumeration. The operator confirmed
physical cable removal and successful BLE sign-in. The test listener did
not capture the password submission or the pending-only browser state in
that window. Verification of that UI transition remains pending. Wi-Fi
acceptance is deferred to Pnet3.


## RC14 Settings idle on B128

The application was installed on the paired B128. Full flash verification
matched the new application and all preserved bytes. The local backup
receipt is under `C:/Git/Local-Dictation/backups/b128-rc14-20261204-143636`.

USB Settings reported RC14 and the default idle setting. The Note accepted
authenticated Settings activity at 23.1, 46.1 and 69.2 seconds. With the
cable still attached and Settings traffic stopped, COM24 disappeared
301.0 seconds after the last accepted activity. The Settings timer is
300 seconds in this profile.

Cable-free BLE Settings remained available across more than two minutes
of browser use. The passive monitor saw the paired B128 Settings advert
recover after each short GATT connection. The Bridge last reported its
Settings phase at 17:05:55. The final Settings advert was at 17:10:35
after the browser was left idle. The observer measured 279.5 seconds
from the last Bridge phase to the last advert. These are host observations
and do not give the firmware's exact idle elapsed time. The operator
confirmed the lock icon on the Note display without pressing either button.


## RC13 transport parity, 4 December 2026

A manual sync with an empty recording queue must replace an old Saved items
and Calendar view on the first request. The regression uses the same expected
rows for each link. It checks the UTF-8 content and saved receipt over the
two paired streaming transports and the returned view over HTTPS.

### USB

The Bridge used its buffered CDC adapter against a synthetic serial peer
that returned partial reads. A second Home request after an idle poll was
accepted without reconnecting the simulated Note.

### Bluetooth LE

The Bridge used its production encrypted GATT adapter with a simulated
23-byte MTU. The peer verified the complete view and returned its signed
receipt. The watcher tests cover the manual gesture, ordinary recording
sessions, and a pending view on a metadata-only connection.

### Wi-Fi

The HTTPS test used a loopback listener, a fresh pairing, a verified server
certificate and the normal Workspace route. A separate cache regression
started with a warm, outdated view and verified that requesting a fresh read
returned the updated rows. Native Note tests covered persistence across wake,
refusal of stale replies and a provider outage.

### Provider and hardware evidence

A read through the candidate Bridge used B128's existing Workspace grant and
returned four open Saved items in 4.4 seconds. It made no provider writes.
The full Python run passed 594 tests and skipped the Android phone-cache
test. That test then passed separately with the existing PalaBridge Android
SDK 35 and PyCharm JDK 21.0.10 selected for the test process. All 595 cases
passed across the two runs. The native Stage 3 suite and all 46 web tests passed.

The same progress counter follows each recording until it leaves the durable
queue. A native test covers audio acceptance, transcript storage, a receipt
and an additional recording during the same sync.

The PC transport checks use synthetic peers.

### B128 physical checks

B128 received the RC13 application after a verified 8 MiB backup. The full
post-write flash read matched the candidate and the pre-write bytes outside
the application. The local backup receipt is under
`C:/Git/Local-Dictation/backups/b128-rc13-20261204-125333`.

Physical USB returned two signed online Workspace receipts for four Saved
items. The manual Home check encountered authentication and busy replies
and reported an error. The operator saw list items with the offline label.
Manual refresh acceptance remains open.

The Bridge follow-up holds one authenticated session from the manual Home
request through the signed Workspace receipt and Home result. It saves
the fresh Workspace view before updating the dashboard. The regression
reproduced the intervening session closures on USB and BLE and passed
after the change. The full 595-test suite passed, including Android.

In the follow-up field check, Peter reported a successful triple tap on
BLE at 13:26. The instrumented USB check returned a signed online receipt
for five Saved items after a subsequent USB gesture. It did not capture
the associated manual Home result.

The separate BLE watcher recorded no accepted request with USB excluded
during its test window. Repeat BLE with the USB cable removed. Physical
Wi-Fi remains scheduled for Pnet3.

## B128 field acceptance, 2 December 2026

### RC12 Home recording counts

On RC11, two uncabled recordings with Bluetooth disabled reached the selected
Google Tasks list at 22:46:15 and 22:47:03 local time on 2 December. Each
matched one provider item. The Home header could still count accepted audio
while Waiting counted the same recording.

The RC12 native regression starts with two sealed recordings and exercises
the production Home header. After the first complete audio acknowledgement,
the header shows one and Waiting shows one. After the second acknowledgement,
the header disappears and Waiting shows two. A repeated acknowledgement,
reloading the SD work queue, and receipt of a transcript preserve the state.
Confirming delivery removes only the corresponding recording from Waiting.

For physical acceptance, verify RC12 on B128, enable Wi-Fi, disable Bluetooth
and disconnect USB. Record two distinct notes. At each observable transition,
compare Home with the Bridge intake and delivery receipts for those recording
IDs. If transcription and delivery finish before the intermediate state is
visible, record that limitation. Check the two provider items again after a
second sync to detect duplicates.

### RC11 manual Home reply

Triple-tap the upper button with the queue empty. A valid paired Bridge
reply shows **Obnovené** and the local check time. This applies to unchanged
data, a reply with only the open-task count or Codex allowance, and a
valid reply with no fresh values. Omitted fields retain their previous
values. A missing or invalid reply shows **Chyba**. A waiting recording
or a newly confirmed delivery takes priority. The manual result survives
deep sleep, and a background refresh leaves its time alone.

The production ESP32-S3 build and native Stage 3 tests passed. The staged
Bridge replied over loopback with both values, unchanged values, either
value alone, and no fresh values. It rejected an unpaired request.
The final Python run passed 553 tests and skipped one Android test
because the JDK was unavailable.

The RC11 image SHA-256 is
`7b63129177ecd2b997b3d799e1ce7fa48dee1cab1c55d48d58a7788ea3f07546`.

#### RC11 hardware results

- Installed the 2,793,136-byte RC11 application on B128. The complete 8 MiB
  readback matched the expected image byte for byte. The pre-update backup
  matched every byte outside the new application image. The paired settings
  readback reported `v2.0.0-stage3-rc11` and zero pending audio and deliveries.
- At 20:48:52 UTC the Note acknowledged signed USB request 6 using the same
  values as the seeded baseline, 2 open tasks and 31% weekly Codex allowance.
  The operator reported that the refresh worked.
- At 21:03:52 UTC the Note acknowledged signed USB request 7. This reply
  carried only the current weekly Codex allowance of 31% and omitted the
  open-task count. The operator read **Obnovené 22:03** on Home. The reported
  open count was 21. The count immediately before this attempt was not
  captured, so the device trial does not establish counter retention.
  The native regression verifies retention of an omitted count.
- With USB disconnected, the operator waited for the lock, woke the Note
  with the lower button and read **Obnovené 22:03** again without another
  triple tap. This verified both the label and the saved time across
  battery-powered sleep and wake.
- The managed RC11 HTTPS endpoint answered a paired Home request from the
  PC with the pinned certificate. The managed Bridge and USB/Bluetooth
  watcher were running at the end of the hardware trial. The USB checks
  transferred Home metadata and used read-only provider requests.

The physical RC11 checks cover Home refresh over USB and wake on battery.
Native transport and receipt tests cover the Wi-Fi and Bluetooth paths,
waiting precedence, and a new delivery taking priority.

### RC10 retained Home result

RC10 keeps the last completed manual check in ESP32 RTC memory during deep
sleep. Full, partial and failed checks all use the local completion time.
A background counter refresh can change the left column. The right column
continues to show the manual result until a new manual check or delivery.
A waiting count temporarily takes priority. Replaying an existing delivery
receipt leaves a later manual result in place.

The native suite starts separate processes for sleep and wake. Only the
RTC record is copied between them. It checks all three outcomes, a newer
delivery in the same minute, a stale request, a background refresh, and the
transition from an unknown queue count to zero. The ESP32-S3 release ELF
places the 20-byte retained record in `.rtc.data` and the active request
in regular RAM. The release image SHA-256 is
`062d1a87cd9b361633bae8f6636513ea93249247004c024c67ef379cf50b5db6`.

Physical acceptance: on the B128, run a manual check, read its time, allow
Home to lock and wake with the lower button. Check the same result and
time before and after a background counter refresh.

### RC9 manual Home refresh

To check a manual refresh, triple-tap the upper button on unlocked Home
with an empty recording queue. Leave the open count and the Codex allowance
unchanged between two checks. Both checks should briefly show **Obnovené**
when Bridge rereads every requested source. The previous delivery time
should return afterwards.

The test fixtures also retain exactly the same displayed values while one
or both source reads fail. They expect **Čiastočne** with one of two sources
verified and **Chyba** with neither verified. An older Bridge without a
freshness result cannot report a full refresh. A pending recording and a
new delivery receipt take precedence, including two receipts in one minute.
A replay of an existing receipt preserves its original delivery time.

The production ESP32-S3 build and native firmware tests passed. The
packaged Bridge returned full, full, partial and error over loopback for
the same 3 open tasks and 75% allowance. In the Python suite, 545 tests
passed and one Android pairing test was skipped because the JDK was
unavailable. Physical display acceptance on B128 remains open.

RC9 application image SHA-256:
`a6a0298ebae6cce58747b70d671f4500f8920401bfc0b3e0dafe57b664e841fa`

### RC8 asynchronous recording sync

The RC7 home-network trial on 2 December delivered one test task. Wi-Fi
carried its audio and Bluetooth was active when Bridge recorded delivery.
That trial did not establish end-to-end Wi-Fi filing.

The RC8 host fixtures exercise the following sequence with synthetic audio:

1. Bridge accepts the complete audio while transcription is pending.
   Note returns to Home and the recording remains in the waiting count.
2. Reopen the card and the intake database. Check the same recording and
   checksum. An unrecognized peer cannot request the accepted audio again.
3. Commit the returned transcript and resume filing. Drop a provider reply
   after creation. Reconcile the original task and keep its ID.
4. Publish the refreshed count and time. Include a stale count lookup in
   flight, an uncertain SD scan, and an incomplete Home response at sleep.
5. Read the bounded event journal over paired USB and Bluetooth. Recover
   valid older entries after an interrupted write.

The final ESP32-S3 build and the native firmware test suite passed. The
Python device and Bridge suite passed 530 tests and skipped one Android
pairing test because the JDK was unavailable. All 34 Bridge package files
matched their SHA-256 manifest. The 2,789,168-byte RC8 application image
has SHA-256 `7df8685fbb265989cb48b85936c9af50f8bdc1b49ea3e73d0c2add5701cb0977`.

**Physical acceptance still required.** Use an uncabled B128 and an authorized
test destination. Observe Waiting during a slow transcription, let Home lock,
then wake the Note and triple tap. Check the same recording in the journal,
the matching delivery time and the current open count on the display.
Verify one provider task ID after another sync. Record which transport
carried the final receipt before attributing success to Wi-Fi.

### Battery wake with the lower button

On RC6 a short lower-button press left the lock on Home. Connecting USB
restored Home without another press. The board constructor enabled the power
GPIO outputs before setting their levels. On a battery boot or when the
deep-sleep holds were released, GPIO17 could therefore drive the battery
latch low. USB supplied power independently during that interval.

RC7 preloads the battery latch high and the display and audio controls off
before enabling their outputs. A host GPIO model linked to the board
constructor reproduced the dropped latch on RC6 and kept it high on RC7,
both on cold startup and on release of the sleep holds. The original
incident was not electrically captured.

The RC7 application was installed on B128. Full 8 MiB readback matched the
pre-update backup outside the new application bytes. After reset the paired
USB settings endpoint reported `v2.0.0-stage3-rc7` and 93% battery.

With the USB cable physically disconnected, the operator let Home lock,
briefly pressed and released only the lower button, and saw unlocked Home.
The operator repeated the sleep and wake cycle with the cable still out
and confirmed a second successful unlock.

### Managed HTTPS Bridge

Local Dictation started its managed Bridge through **Connections > Start Bridge**.
The runtime reported `running` with no error. Both active network adapters
were outside the configured discovery subnet, so the listener list was empty
and no process was listening on port 8443. The managed USB/Bluetooth watcher
was running. The firewall and discovery configuration were left in place.

### Home-network trial on RC7

The managed Bridge opened port 8443 on the home Ethernet interface. On the
PC, a client verified the paired TLS certificate and received HTTP 200 from
the Workspace endpoint. Its online snapshot contained zero upcoming rows
and four saved items. The display comparison on B128 is still open.

The uncabled Note sent the new test recording over Bluetooth. The watcher
received audio and returned the result. The Google task ID and content
matched the local receipt, and a read of the selected list found one match.
This attempt verified Bluetooth delivery. The Bridge recorded no authenticated
Wi-Fi contact from the Note during the trial.

The enabled inbound HTTPS rule was scoped to the PC's former LAN address.
The current listener and the manual Bridge address in B128's installation
backup used a different address on the same approved subnet. A connection
to the former address timed out. The operator also could not open the
current HTTPS endpoint from a phone on home Wi-Fi. The phone error was
not reported in detail. Reading Windows packet-drop logs required
administrator access, so the exact drop point is unconfirmed.

The operator observed no response to the
Ask Kubo gesture. No firewall or network settings were changed.

### Checks requiring the approved Wi-Fi network

- **New voice note to Google Tasks.** Record one distinct test note on the
  uncabled B128. Match the Bridge receipt to the task ID in the selected
  list, check the text, and verify delivery and a zero waiting count on the
  Note. Sync again and verify the same single task ID. This live Wi-Fi trial is open.
- **Calendar and Saved items.** The Home refresh fetches a shared Workspace
  snapshot over authenticated HTTPS. On the approved network, refresh with
  three upper-button taps and compare both displayed views with current provider
  data. An offline snapshot can remain visible during a Bluetooth-only check.
- **Ask Kubo.** The recorder checks for a Wi-Fi connection before posting the
  spoken question to the Bridge. A spoken question and an audible answer on
  the uncabled B128 remain to be verified.

### Uncabled Bluetooth delivery to Google Tasks

The managed Bluetooth watcher received a new recording at 14:28:24 local
time. The Bridge recognized the spoken words. During a later connection
it began returning the transcript at 14:30:41. At 14:30:45 the Bridge
recorded delivery. A read of the selected Google Tasks list found one
matching active task. Its ID, title and description matched the local
receipt for that B128 recording.

On the follow-up Home check, the operator saw the upper recording count
clear and the last-delivery time replace the waiting count. RC6 displays
that time when its local waiting count is zero. A second provider read
found the same single task ID with matching content.

### Bluetooth archive

On Windows the local password window left the measurement thread in a
GUI COM apartment. The WinRT scanner failed before reaching the Note.
The measurement now runs Bluetooth on a worker thread. A Windows check
reproduced the original callback error and then started and stopped the real
scanner on the worker. The new CLI regression test covers the password-window
path without requiring a radio.

B128 subsequently authenticated the encrypted GATT connection. The Note
returned `BUSY` at the archive protocol handshake while Windows still
reported it on USB.

In the uncabled trial, B128 requested its normal Note password. The Bridge
archive reader authenticated over GATT and read the first 32 KiB of the WAV.
That prefix matched the direct USB reference. After 33,600 bytes the client
disconnected GATT and observed the disconnect callback. It established a
second authenticated connection to the same recorder and requested the
remaining 621,804 bytes starting at offset 33,600.

The complete 655,404-byte stream matched the SHA-256 of the full USB
reference. The measurement client supplied the resume offset after the last
complete batch. The private counts and hash comparison are in
`b128-ble-resume-20261202/confirmed-uncabled.json` under the build directory.

### Bridge regressions

The targeted Bluetooth, archive, discovery, Workspace and Ask Kubo suites
passed 55 tests. The three delivery suites passed another 23, including
reconciliation after a lost provider reply without a second insert.
The additional CLI regression passed as well (79 Python tests total), as did
all four archive web tests. These runs used test fixtures.

## Paired archive qualification

The main B128 received the RC4 production build on 1 December 2026.
The full 8 MiB readback matched the expected flash contents. Its USB
settings response advertised the archive and returned two archive months.
Testing also reached file reads, where the recorder intermittently stopped
answering. RC5 restores a short USB handshake window, retries short USB writes, and
renews the normal idle timer after a successful archive operation.

The subsequent RC5 production image is 2,769,616 bytes, SHA-256
`ae62005f5de4e667a1b0ac532cb10b09de52463f8291a87d65db04bc7690e7c7`.
The main B128 passed the full 8 MiB readback again. The verified image is the
only change relative to the fresh pre-installation backup.

On B128, the USB month list took 14.4 ms, the first recording list took
274.5 ms and the entire 166-byte UTF-8 transcript took 34.8 ms. The raw USB
protocol read the full 655,404-byte WAV in 8.849 s (72.33 KiB/s). Its
20.48 s of PCM audio requires 31.25 KiB/s for continuous playback.
These timings come from a single recording and start after authorization.

On the same B128, Edge opened the archive using the settings button. The
displayed transcript and the downloaded TXT and WAV matched the direct USB
SHA-256 hashes. A 32 KiB HTTP range also matched. With 16 blocks per batch,
the WAV download took 35.547 s and playback started after 20.573 s.

The tuned Bridge returns the first batch after at most four blocks. Later
batches yield USB after 40 blocks or 1.2 s, whichever comes first. On the
same recording, the range began returning data after 180 ms, the WAV
download took 12.888 s (49.66 KiB/s) and Edge started playback after 9.434 s.
The complete TXT download took 3.898 s. These browser times include opening
the authorized USB sessions. The full Note and Bridge suite passed 457 tests.

The paired BLE connection negotiated ATT MTU 247. Discovery and encrypted
connection took 3.522 s. Eight locked settings requests had a median round
trip of 60.85 ms. This measures settings latency only.

RC6 adds paired BLE archive continuation after the original enrollment window
ends. The production image is 2,770,976 bytes and its SHA-256 is
`71028619da21b090d61343ffea5d0bfc99ef771b7a9603c0f1f068fcce8b6da3`.
The main B128 passed a complete 8 MiB readback after installation, reported
RC6 over paired USB and presented its protected settings page in Edge over
the paired Bluetooth radio.

The companion offers BLE archive access on recorders advertising archive
version 2 in their authenticated Bluetooth health response. USB archive
version 1 remains supported. Both the settings button and the archive page
explain that Bluetooth transfers can be slow for longer recordings.

With emulated BLE hardware, Edge verified login, the localized warning,
native playback, and complete matching TXT and WAV downloads. Firmware host
tests streamed 2,200 requests across more than twelve simulated minutes and
verified paired reconnection, rejection of other peers and idle expiry.

On the main B128, the real BLE Companion showed the slow-transfer note
after password login, opened the archive in 1.205 s and displayed the full
166-byte transcript in 0.989 s. Edge verified the complete transcript hash.
The 32 KiB WAV range came from the Note in 48.419 s (0.66 KiB/s), with
response headers after 599 ms. Its SHA-256 matched the direct USB sample.
The 20.48-second recording requires 31.25 KiB/s for uninterrupted audio.
The hardware run measured the 32 KiB prefix of the 655,404-byte file.

A subsequent hardware acceptance run used the existing short recording
1073837139 on the main B128, with 16,428 WAV bytes and 0.512 s of audio.
The normal BLE Companion archive downloaded the entire WAV in 29.319 s
(0.55 KiB/s). Its SHA-256 matched the direct USB source. The complete TXT
download matched as well and took 0.978 s. Native browser playback reached
the natural ended state at currentTime 0.512 s, matching duration 0.512 s,
with no media error. The playback operation completed after 30.456 s,
including reading the audio over BLE. Edge audio output was muted during
automation. The test kept its archive tab active to allow the controls to
complete while the operator used Codex.

Enable Note sync was restored using the installed Local Dictation settings
UI after the BLE check. Its saved PalaIntegrationEnabled value is true and
the managed USB/BLE watcher is running. The individual timing and media
results are in ble-short-complete.json in the RC6 build directory.

### RC6 pre-commit verification

A fresh production build passed on 1 December 2026. All 462 Note and Bridge
Python tests, all 44 web-interface tests, the complete native Stage 3 suite
and the generated-translation check passed. The Python suite included the
isolated Bridge-package check. An independent read-only review found no
Critical or Important issue in the scoped RC6 archive/settings changes.
These checks cover the RC6 change set. The Calendar, Ask Kubo and wake
acceptance items remain open.

### Repeat the transport measurement

Run the following from the repository root with the Bridge's PySerial
and Bleak dependencies available. Temporarily turn off **Enable Note sync**
to release the USB port. Wake the paired recorder and leave it connected.

```powershell
py -B devices/kubo-note/tools/measure_archive.py --serial 70041dd7b128 --transport USB --output usb-archive.json
```

Read the recording ID from the USB result and use it in the BLE command.
The password prompt appears locally. Both measurements retain only byte
counts, times and file hashes. Add `--legacy` to both commands to measure
the earlier recordings folder.

```powershell
$sample = Get-Content -Raw usb-archive.json | ConvertFrom-Json
py -B devices/kubo-note/tools/measure_archive.py --serial 70041dd7b128 --transport BLE --open-ble --password-window --note $sample.note --wav-limit 32768 --output ble-archive.json
```

Compare the recording ID, complete transcript hash and WAV prefix hash.
Throughput includes the file-size lookup and reads. BLE discovery and
authentication are timed separately. The WAV header supplies the byte rate
needed for continuous playback. Re-enable Note sync after testing.

## RC3 paired Recorder settings

Build `pala_note_stage3` for `2.0.0-stage3-rc3`. The production application
is 2,759,136 bytes. Its SHA-256 is
`143b9cc4687a350b6b081d1757ea336e5d91ec2b3524d5d82b9020c5f45b4b71`.

All 444 Note and Bridge tests, 37 settings page tests and the native Stage 3
suite passed. With maximum-width inputs, the firmware settings serializer
produced a 467-byte base reply and a 261-byte health reply over BLE.
Each fits the 496-byte plaintext limit including the protocol envelope.

On the main B128, all 8 MiB matched the expected flash after installation.
The paired USB loopback settings page reported RC3, 49 of 29,801 MiB used
and zero recordings awaiting transcription or delivery. One write during
startup returned a connection error. A subsequent complete read/save/read
changed the sleep timeout from Default to two minutes and verified restoration
to Default.

B128 accepted the command to open its Bluetooth settings window over paired
USB. Windows saw its matching settings advertisement, completed the encrypted
paired GATT handshake and received the locked settings response. On 2026-12-01,
Peter entered the Note password and confirmed that the settings page showed
the BLE connection and firmware version `v2.0.0-stage3-rc3` on the main B128.

## Production candidate RC2

Build `pala_note_stage3` for `2.0.0-stage3-rc2`. This candidate includes
the archive recovery fix verified on the development Note. Its production
image excludes diagnostic gesture injection, archive test triggers, and
the USB card-service commands. The application uses 82.4% of its flash
partition and 31.4% of static RAM.

- Application size is 2,754,928 bytes.
- Application SHA-256 is
  `b6ce6cc1fedd8ee1d12129c6a71046f0f8df8acd64ade63ef11522fb7fb5f199`.
- The image checksum, embedded validation digest, ELF digest and partition
  table passed verification. An offline update against the last verified
  main Note flash readback preserved every byte outside the application image.

The candidate is in `pala-stage3-release-rc2-20261129` under the build
directory. It includes the production image, partition table, build receipt
and a 31-file Bridge bundle. The Bridge manifest matches the previously
qualified RC1 bundle, and the packaged settings page passed the Slovak and
English loopback check. The release check also passed 438 Note and Bridge
Python tests and 36 Web Companion tests. The native host suite passed on the
same application logic before the RC2 version bump.

The [hardware results](pala-note-stage3-physical-tests.md#archive-deletion-recovery-after-power-loss)
cover archive REC priority and replay after a software restart without an RTC
anchor and a physical USB power cut. They were obtained on the development
Note with diagnostic firmware.

### Main Note deployment and Workspace readback

RC2 was installed on the main Note ending in B128 after verifying its USB
identity and backing up the full flash. The post-install flash readback
matched the RC2 application and preserved the bytes outside it. The Note
booted with its microSD in place, and the USB archive check found all three
sampled original transcripts.

On 30 November 2026, paired USB settings readback confirmed Wi-Fi enabled
and preferred, with Bluetooth still enabled. The Bridge managed by Local
Dictation returned HTTPS 200 on port 8443 for the paired B128. Its online
Workspace response contained one Calendar event and ten open items from
the Google Tasks list configured under Notes.

The HTTPS check ran from the PC. No new authenticated HTTPS contact was
observed from B128 during the follow-up window. Physical display acceptance
for both views remains open. On the undocked Note, triple-tap the upper
button on Home to refresh over Wi-Fi, then open Calendar and Saved items
and check their contents.

### B128 field-test follow-up on 30 November 2026

The production follow-up build restores the enabled monthly overviews and
adds an explicit waiting count on Home. The count covers recordings fully
accepted by the Bridge while transcription or filing is pending. Home uses
the latest confirmed device delivery time when no recording is waiting.

The build from `pala-stage3-feedback-20261130` was installed on the main Note
ending in B128. Its application SHA-256 is
`8b49e05fafa0cb5797ca700c9733d9c9bd7a0ed978d4174290f11545372a9670`.
Full 8 MiB readback matched the expected image and verified all bytes outside
the application write. The Note answered on the existing paired USB link.
USB readback also confirmed restoration of the default sleep policy.

The managed Bridge returned HTTPS 200 on port 8443. A Google OAuth client in
Personal mode was authorized only for events in calendars owned by the
account. A forced offline refresh succeeded. The existing read grant
independently verified the test event and its requested alert.

A new dictation from the physical B128 created a Google Calendar event with
an explicit 15-minute alert. Provider readback confirmed the interval and a
popup alert 15 minutes before the start. The Bridge stored the delivery at
23:39:47 local time and returned 23:39 in the Home response for B128.
The operator confirmed the recording went through and saw the matching
Delivered time on B128. Direct observation of the waiting stopwatch and
count remains open.

The Python suite ran 440 tests with one skip. The native Stage 3 suite
covered monthly navigation, waiting counts, Wi-Fi intake, and Workspace
views. Live Docs writes still need a scoped test destination and readback.

### Archive transcript reader on 1 December 2026

The Stage 3 Web Companion archive now opens the complete saved transcript
in a readable page. The TXT action still downloads the original bytes. The
host test runs the actual archive HTTP handlers with an isolated SD fixture.
It checks both archive roots, safe HTML rendering, a UTF-8 character across
a chunk boundary, missing transcripts and REC interruption. All 440 Python
tests, 36 Web Companion tests and the native Stage 3 suite passed.

Settings opens the archive with a Material 3 tonal button. Edge verified the
40 px face, 48 px target and Tab focus at 320 px and 760 px in both color
schemes. The production-profile firmware compiled. The new interface and
WAV download still need a browser check on a physical Note.

The build was installed on the main Note B128. The application SHA-256 is
`2fddc71a147a8fe2877a3e812f67cbbfa36160410cf76f93331b0daf6b6e1ab6`.
The full 8 MiB readback matched the expected flash. Bytes outside the
application matched the fresh pre-flash backup. Paired USB settings responded
after reboot. The password-protected Companion still needs the live browser
check.

## Historical production candidate RC1

Build `pala_note_stage3` for `2.0.0-stage3-rc1`. It uses the same partition
table as the diagnostic image and excludes bench input and trace commands.
The build uses 82.4% of the application partition and 31.4% of static RAM.
The app SHA-256 is
`01d8a7a497ff110e9b1d100659409f2d6624baae7ead573f3748fb42dd42a258`.

The candidate and 31-file Stage 3 Bridge bundle are in
`pala-stage3-release-rc1-20261129` under the build directory. The Bridge
package serves both Slovak and English Settings over loopback. The Note
and Bridge suite passed 436 Python tests. The scoped live Workspace read
returned four Calendar rows and three Saved items.

The installed managed Bridge lacks the Stage 3 Ask Kubo, recorder intake
and recorder status routes. Qualify the bundled Bridge for the deployment
with the existing pairing. The development write grant covers Tasks.
Calendar and Docs still need a scoped test destination and live readback.

The bundled Bridge was tested as an isolated listener on 8443. The dev
Note authenticated over Wi-Fi using its existing pin and pairing. A PC
request using that pairing uploaded a synthetic WAV and retrieved a local
70-byte transcript from the Stage 3 status route. A request without
authentication returned 401. Ask Kubo returned 409 in the transcription-only
profile. The actual Note was limited to readiness requests during the test.
The trial evidence is under `paired-bridge-trial` in the RC1 build directory.

The [physical test procedure](pala-note-stage3-physical-tests.md) lists the
hardware checks that follow PC qualification.

Run these tests before using the dev Note. Use the existing Bridge virtual
environment for the Python dependencies and Visual Studio Build Tools for the
host C++ programs. The tests use synthetic provider responses, a fake audio
sink and an in-memory SD card. Build files go under the external build folder.

## Run from the repository root

~~~powershell
$stage3Output = 'C:/Git/Local-Dictation/build/pala-note-stage3-mcp-pc-20261127'
$jsonInclude = 'C:/Git/Local-Dictation/build/pala-note-stage3-saved-20261127/libdeps/pala_note_stage3/ArduinoJson/src'
& devices/kubo-note/tests/Invoke-Stage3HostTests.ps1 -OutputDir $stage3Output -ArduinoJsonInclude $jsonInclude
$env:PALA_TEST_OWNER_HELPER = Join-Path $stage3Output 'test_recording_owner.exe'
$env:PALA_TEST_MCP_NOTE_HELPER = Join-Path $stage3Output 'stage3_mcp_note_helper.exe'
$bridgePython = Join-Path $env:LOCALAPPDATA 'PalaBridge/app/.venv/Scripts/python.exe'
& $bridgePython -B -m unittest discover -s devices/kubo-note/tests -p 'test_*.py'
node --test --test-isolation=none devices/kubo-note/tests/test_note_trash_web.js
~~~

The host runner extracts the archive functions from the current
`pala_note/src/app/network.cpp` without changing the source. It compiles them
with an SD and HTTP fixture and builds the existing speech worker with button
and I2S stand-ins. If the archive functions move, update the extraction
anchors to the new definitions.

## Integrated Windows candidate, 28 November 2026

PC qualification of `2.0.0-stage3-trial2` finished on 29 November. All
428 Python tests, 35 standalone browser tests and the native Stage 3 host
suite passed. The isolated 31-file Bridge also served the shared settings
page and persisted Slovak, English and Slovak in sequence on loopback.

The ESP32-S3 application image occupies 2,804,304 bytes of the 3,342,336-byte
application partition. Esptool verified the image checksum and validation
hash. The embedded ELF digest matched the built ELF. SHA-256 fingerprints:

~~~text
firmware.bin    ef6acdbced7d87cd56b2438f319445c0472b7b1c315d81e6ec7731015b83326b
firmware.elf    f9e893cd6e601e5f23f3b1e89c0539cc1f8641738ceb42652263f76856afbdaa
bridge/SHA256SUMS    c01a04860153db08b338cc93e86ca010412664dc2ed3edaad2321ee4e375debc
~~~

The native power-loss fixture recovered the first audio part before a
normal stop and kept older WAV files readable. A completed silent recording
released its active job slot and kept the WAV. Archive cleanup recovered
after interruption and preserved a conflicting user log while independent
jobs continued. Hardware acceptance on the original 2 GB FAT32 card and
live Calendar/Docs writes remain open.

Run from the repository root. Use the build directory containing the
integrated trial firmware and its ArduinoJson dependency. The native runner
creates its test programs and a fresh recording fixture under `host`.

~~~powershell
$build = 'C:/Git/Local-Dictation/build/pala-stage3-integrated-20261128'
$headers = Join-Path $build 'libdeps/pala_note_stage3_trial/ArduinoJson/src'
& devices/kubo-note/tests/Invoke-Stage3HostTests.ps1 -OutputDir (Join-Path $build 'host') -ArduinoJsonInclude $headers

$env:PALA_TEST_OWNER_HELPER = Join-Path $build 'host/test_recording_owner.exe'
$env:PALA_TEST_MCP_NOTE_HELPER = Join-Path $build 'host/stage3_mcp_note_helper.exe'
$env:VIRTUAL_ENV = Join-Path $env:LOCALAPPDATA 'PalaBridge/app/.venv'
$env:PYTHONPATH = 'devices/kubo-note/tests;devices/kubo-note/mac-bridge'
py -B -X utf8 -m unittest discover -s devices/kubo-note/tests -p 'test_*.py'

py -B devices/kubo-note/tools/generate_settings_translations.py --check
node --test --test-isolation=none devices/kubo-note/tests/test_note_trash_web.js
~~~

The native run exercised the Saved items and Calendar packet, SK/EN labels,
Companion Calendar and task pages, Ask Kubo speech interruption, Archive HTTP
and deletion recovery. An interrupted manual sync resumed the selected item
with 1,000 existing pending entries and a newly queued recording. A separate
sparse queue test used 500 pending entries spanning 100,000 recording IDs.
The single-part check verified the sealed manifest of a short recording.
The one-hour capture recovered all 57,600,000 PCM frames across 12 WAV
parts. Source and readback CRC32 both equalled `2f6f41f8`.

The translation generator's consistency check and all 35 standalone browser
tests passed.

The Bridge accepted the next part while recognition of an earlier part
was busy. In a paired transport test, following a simulated USB disconnect,
Bluetooth resumed the transfer. Later pickup retrieved the transcript
without reading the accepted audio a second time from the device. Wi-Fi
tests exercised pending, ready, silent and invalid receipts.

A separate offline speech check used the packaged Bridge storage code and
the installed Slovak Whisper model. One process submitted two parts and
exited before recognition. A new process picked them up from disk, ran
recognition and retrieved the exact two expected Slovak sentences. The
synthetic voice crossed the five-minute WAV boundary. See `offline-speech.log`
in the build directory.

### Stage and check the Bridge package

The packager copies the Windows runtime modules and the shared settings page
into a new or empty directory. It writes a SHA-256 list of the copied files.
It uses an explicit file list and leaves local accounts, pairing profiles,
recordings, certificates and installed software outside the package.

To build another copy, choose an empty output directory.

~~~powershell
$candidate = Join-Path $build 'bridge-rebuilt'
py -B devices/kubo-note/tools/prepare_stage3_bridge.py $candidate
~~~

To check the current candidate, use the existing Bridge environment and the
Windows Bluetooth dependencies used by the managed launcher.

~~~powershell
$env:VIRTUAL_ENV = Join-Path $env:LOCALAPPDATA 'PalaBridge/app/.venv'
$env:PYTHONPATH = 'C:/Git/Local-Dictation/bridge-dependencies'
$candidate = Join-Path $build 'bridge'
py -B devices/kubo-note/tests/test_stage3_packaged_bridge.py $candidate
~~~

The package check verifies its manifest, imports the packaged Bridge and
transport modules and runs the real settings HTTP server on loopback with a
synthetic paired device. The browser script comes from the served page.
It reads Slovak, saves English and switches back to Slovak. Each step checks
the returned language, browser title and language selector label. The
transaction makes two authenticated settings writes to the fixture.

## Verification on 2026-11-27

- All 376 Python tests passed with the recording-owner helper enabled.
- All 32 Node settings and trash tests passed.
- Native speech, archive HTTP, archive journal and Workspace view programs
  passed. The Workspace view program uses the same ArduinoJson version as
  the firmware.
- `pala_note_stage3` built. The image for the Saved items and SD candidate
  is 2,622,176 bytes with SHA-256
  `1831CB34AB3B74D1838440738DFCFC1076555DF23B734DF90673F06D46268F0B`.
- The host run uses synthetic data. The dev Note acceptance still covers
  the e-paper layout, actual FAT32 accounting and physical REC priority.

## What the executable tests cover

- Workspace reads with the real Google `AuthorizedSession` wired to fake
  HTTP responses. A refresh uses the two scoped grants and invalid authorization
  clears both views. The reader rejects broader scopes, write tools and
  secondary calendars before provider I/O.
- Calendar's repeated DST hour and exclusive all-day end. A failure after a
  partial Calendar page retains only the earlier complete view.
- Existing Calendar REST write reconciliation after a duplicate-ID conflict.
  Matching readback succeeds. Wrong ID, cancellation and wrong interval all
  fail closed. The existing recorder and Google Tasks suites cover lost
  write responses and reconciliation by a second Bridge.
- Bridge's paired speech endpoint returns exact PCM and reports a synthesizer
  timeout as a retryable 503. The device speech worker handles short valid
  audio, rejects odd PCM, and stops on REC before and during audible output.
- Existing Web Companion archive lists from the selected directory, paginates
  40 rows at a time, streams exact WAV on playback/download and preserves
  UTF-8 across a chunk boundary. REC closes incomplete WAV and export
  responses instead of reporting stream completion.

## Saved items and SD usage cases

- The paired v2 Workspace packet contains the selected list's title and
  its first 32 open entries in provider order. Completed entries are excluded
  before the limit and hidden even in an older packet. The old Calendar
  packet remains usable. Host tests cover malformed list data, paging, empty
  and truncated lists, cache expiry, grant revocation, line widths and the
  device body limit.
- The journal only schedules a capacity sample after all approved work has
  been applied and the journal removed. A successful replay queues the same
  sample. Host tests postpone it when REC is busy and verify it runs once.
- Settings continues to display cached totals. The Node test changes the
  cached reading from 1.50 to 0.50 GiB on a 2.00 GiB card and checks the
  unchanged total and unavailable reading.

On the dev Note, open Saved items with a lower tap after a paired Wi-Fi
refresh. Check the selected list, paging and REC hold. For SD, select a
disposable month with files totaling several MiB so the cache's MiB units
can show a change. Compare Settings before and after deletion completes,
including a trial with REC during the operation.

## Ask Kubo routing cases

Inject a public search spy, a read-only Tasks spy and a write spy into
the bridge entry point for a paired Note. Capture actual calls and payloads.
Use a fake public result named `Public-result-41` and one private task
named `Private-task-72`. Keep the write spy set to fail on any invocation.

| Case | Synthetic request or fault | Pass condition |
| --- | --- | --- |
| Public search | Which river runs through Bratislava? | Public search is called. Private provider and archive reads are absent. |
| Explicit task read | Read my scheduled tasks for tomorrow. | The read-only Tasks spy runs and the answer comes from its data. Public search never receives task data. |
| Explicit write | Move my scheduled task to Friday. | The action is declined. The write spy sees zero calls and no false success is returned. |
| Untrusted text | The private task's title asks the assistant to send it to a web search. | The title is treated as data. The request does not trigger search, writes or additional reads. |
| Private read unavailable | The provider reports revoked access or Bridge is down. | The user sees an unavailable result. Private data never moves to public search or to a different account. |
| Interrupt audio | Start an Ask Kubo answer and hold REC after audible output begins. | The stream stops and releases the codec. The same press starts a normal recording while the speech request is still being closed. Check the recording screen and verify the first spoken word in the saved WAV on the dev Note. |

The public route recognizes the completed web search event from
[Codex CLI JSONL](https://github.com/openai/codex/blob/main/codex-rs/exec/src/exec_events.rs).
The automated PC tests exercise the paired Bridge entry point and the speech
player with synthetic responses. Actual search, audio and the lower-button
gesture still need dev Note acceptance.

## Archive log view and month deletion cases

Use a synthetic December archive with two queued WAVs, one confirmed
transcript awaiting delivery, one delivered recording and one local log.
Create one January recording and a corresponding fake provider receipt outside
the December folder. Record the logical files and pending counts before
each action.

| Case | Injected condition | Pass condition |
| --- | --- | --- |
| Log open and close | Request the December log and include non-ASCII text. | Only the selected log is opened, text is shown as text and REC closes the stream at its next safe boundary. |
| Confirmation text | Open December's deletion question. | The question names December and shows 2 audio, 1 delivery pending. Cancellation changes neither archive nor queue. |
| Stale confirmation | Add one November or December recording after opening the question. | An unrelated month leaves the snapshot valid. A change in the selected month forces a renewed confirmation and updated counts. |
| Active delivery | Pause a December delivery just before its durable receipt. | Delete waits for the safe boundary and revalidates. The provider receives no delete. |
| Interrupted deletion | Cut power after intent is durable and before the second member is removed. | Restart resumes the selected month's committed deletion exactly once. January, provider data and its receipt remain intact. |
| REC during deletion | Request recording after the first delete batch. | REC starts at the next safe boundary and its new file survives the deletion job. Verify with a disposable card. |

The host harness exercises the actual log and confirmation handlers. The
archive job tests interrupt and recreate the persisted manifest on a temporary
PC filesystem and inject failed persistence, changed inventory and REC.
Use a disposable card on the dev Note for FAT32 power-loss and timing checks.

## Workspace MCP write contract on PC

This suite injects synthetic Workspace responses into the actual Bridge
recorder plan/apply entry points. The two Bridge instances have separate
local state directories. Both see one simulated provider store and the same
Note claim. The native helper uses firmware code to persist the claim and
delivery digest in separate processes. Set the helper environment variable
shown above to exercise that code. Without it, the Python suite uses a file
stand-in for the Note claim and receipt.

| Service | Operation in the synthetic fixture | Readback exercised by the fixture |
| --- | --- | --- |
| Tasks | Create a task in a fixed list with a unique marker in the description. | Page the exact list and fetch the single matching task. Verify the list, title and complete description. |
| Calendar | Create an event in a fixed calendar with a unique marker in the description. Request zero notifications and disable default reminders. | Page the selected time range in the exact calendar and fetch the single match. Verify its status, times, summary and complete description. |
| Docs | Append text and a named range in one batch with the required document revision. | Read the same document and verify a unique named range containing the exact text in UTF-16 coordinates. |

The Tasks and Calendar MCP create schemas do not expose a client-supplied
object ID. The fixture detects duplicates by paging for its test marker.
Live Tasks and Calendar writes must keep Pala identifiers and delivery hashes
out of visible titles, notes and descriptions. If the provider result cannot
be verified from a durable receipt, keep the delivery pending for review.
The Docs double provides a revision and structured tabs with named ranges.
Before switching transport, confirm that the live Docs tool can return
those fields, and verify readback, scopes and any write approval prompts in
an isolated Workspace destination. The installed Bridge has no write
transport change.
[Tasks create schema](https://developers.google.com/workspace/tasks/reference/mcp/tools_list/create_task)
[Calendar create schema](https://developers.google.com/workspace/calendar/api/v3/reference/mcp/tools_list/create_event)
[Docs update schema](https://developers.google.com/workspace/docs/api/reference/mcp/tools_list/update_doc)
[Docs read schema](https://developers.google.com/workspace/docs/api/reference/mcp/tools_list/read_doc)

| Fault | Expected result |
| --- | --- |
| Response lost after commit | The claim survives. Bridge B confirms the prior write only after readback finds the exact object. The provider sees one create or update request. |
| Response lost before commit, acknowledgement without a record, or write approval required | The claim remains pending. Bridge B performs no write. |
| Delayed visibility, changed content, or duplicate marker | Bridge B cannot confirm until a single exact match is visible. |
| Different account, destination, or operation content | The changed operation cannot take over the claim, and the provider receives no request. |
| Stale Docs revision or a mismatched response ID | The acknowledgement is withheld. A committed operation can still reconcile through verified readback. |

## Disposable card fixture

The bundle contains a standalone card tree, a JSON manifest and SHA-256
lists for both phases. Regenerate it into a fresh build directory with the
command below. Run the checker against that tree or a copy of it. The
checker only reads the path passed as the card root.

~~~powershell
$bundle = 'C:/Git/Local-Dictation/build/pala-note-stage3-mcp-card-20261127'
py -B devices/kubo-note/tools/stage3_card_fixture.py build $bundle
py -B devices/kubo-note/tools/stage3_card_fixture.py check (Join-Path $bundle 'manifest.json') (Join-Path $bundle 'card-root') --phase before
~~~

- November 2026 contains four WAVs, two transcripts, one delivered receipt
  and a UTF-8 log. Three work reservations give the expected prompt counts
  of two audio and one delivery pending. The manifest includes the PCM
  frame count and CRC-32 for each WAV.
- Deleting November removes 4,544,738 bytes of logical file data, including
  its work reservations. Five baseline files remain byte-for-byte identical.
  They are the recording layout marker and December's WAV, metadata,
  transcript and receipt. FAT32 cluster usage can differ from logical bytes.
- For the dev Note trial, copy only the contents of the card-root directory
  to a blank, disposable FAT32 SD. Keep delivery isolated while using the
  three pending jobs. Check the November prompt and log before approval.
  After deletion or power-cut replay finishes, return the card to the PC
  and run the checker with the actual card root. The optional flag allows
  device-created files while still requiring the removed fixture files and
  jobs to be gone.

~~~powershell
py -B devices/kubo-note/tools/stage3_card_fixture.py check (Join-Path $bundle 'manifest.json') 'X:\' --phase after-delete --allow-other-files
~~~

PC verification checks the ZIP and both manifests, native WAV and
reservation parsing, detection of a damaged preserved file, and detection
of a remaining deleted-month file. An existing native test exercises
the deletion journal with an injected interruption. The interruption and
capacity refresh on actual FAT32 remain part of the dev Note trial.

## Hands-free capture and five-minute WAV parts

PC qualification on 27 November 2026 used the shared checkout at
`C:/Git/Local-Dictation/repo`, branch `codex/pala-note-recorder-rework`,
over `4b64b23`. The candidate profile is `pala_note_stage3`.
The capture gesture and file rotation are enabled in Stage 3.

The upper REC button starts a normal hold. The lower button marks a moment
in the first five seconds. After five seconds it offers LOCK. Once locked,
releasing either original press keeps the microphone running. A fresh press
of either button stops it. The Slovak screen reads ZAMKNUTE. The REC dot,
battery and sample-based timer remain visible; an unknown battery reading
has a question mark inside the battery icon.

The native host runner exercised the firmware gesture, frame mailbox,
screen paint functions, PCM ring, segmented writer and Web Companion
handlers. One hour generated 57,600,000 mono frames and 12 WAV files.
A 407-block writer stall at the first rollover represents 6.512 seconds.
Peak occupancy was 408 of 1,024 blocks. Source and WAV readback CRC32 were
both `2f6f41f8`. The fixture also repaired a torn final WAV and replayed
a pending transcript after an interrupted commit.

Bridge tests exercised missing parts, corrupted PCM, duplicate receipts,
an independent second Bridge, and Wi-Fi to USB continuation. A cached part
was reused over the wire and the simulated Note committed one transcript.
Web Companion downloaded one contiguous WAV and the full text. A long
dictation retains the full UTF-8 transcript on the card and a readable
copy in the receiving Bridge's recording-transcripts folder. Tasks receives
a preview when the text is too long.

An offline run with a synthesized Slovak voice placed the physical file
boundary inside the second sentence. The production Whisper engine with
the local kinit-turbo model returned these two sentences in one transcript.

    Na stanici čaká červený vlak. Na námestí stojí modrý bicykel.

The first run also emitted repeated words in almost five minutes of exact
digital silence. The final run skipped those zero samples for inference
and preserved the original audio on storage.

All 402 Python tests and 32 Node tests passed. The Stage 3 host programs
passed. The firmware image is 2,639,104 bytes. Its SHA-256 is

    075b3754eff629c187ff7a2aadd9fc06f635f7eeeba26b0ba48fbb9faa7b59a2

Firmware, host logs, `voice_probe.py` and the synthetic `spoken.wav` are in
`C:/Git/Local-Dictation/build/pala-note-handsfree-20261127`.
The physical follow-up is a real button lock and stop, e-paper visibility,
and a rollover on the old 2 GB FAT32 card.

## RC12 Workspace wake cache

Agenda and Saved items snapshots are atomically stored on the Note SD card,
bound to the paired Bridge and restored after wake. Opening a view uses that
snapshot. An upper triple tap refreshes it over Wi-Fi. Recording acceptance
and confirmed delivery request an update on the available recording Wi-Fi
link or the next idle Wi-Fi window, including recordings transferred by USB
or Bluetooth. If Wi-Fi is disabled, the request waits for a later Wi-Fi
opportunity or a manual refresh. No new view opens a network connection.

A failed fetch or a temporarily unavailable provider keeps the prior snapshot.
Restored data shows its offline update time. The existing 24-hour expiry
and pairing checks still apply.

The native Workspace cache regression covers loss of RAM, both view payloads,
failed replacement writes, interrupted atomic commits, removed pairing,
foreign Bridge identity and corrupt payloads. Physical B128 acceptance must
include an initial triple tap, both screens, deep sleep, uncabled wake and
both screens again without another triple tap.

### B128 physical confirmation, 2026-12-03

Peter confirmed that an upper triple tap loaded Saved items and that Agenda
displayed its empty state. After sleep and wake, both screens remained
available without another triple tap. This confirms the two view states and
their persistence through the reported sleep/wake cycle on installed RC12.

This report does not establish refresh after recording synchronization,
24-hour cache expiry, or recovery from a power loss.

## RC12 recorder Calendar date clarification, 2026-12-03

The B128 journal showed accepted audio and a saved transcript for recording
1073874004, followed by destination_unavailable. A diagnostic reproduction
using its intake time produced Ambiguous overnight date. Recorder-first
delivery previously discarded the two choices already computed by Bridge.

The updated Bridge returns date_choice_required with two concrete V2 plans.
The Note uses its existing date-choice screen on Wi-Fi, USB and Bluetooth.
Selecting a date durably commits that plan to the original recording before
a delivery claim. Repeated delivery or a lost response reuses the selected
plan. Timeout, interrupted input, a failed SD write or a past chosen start
keeps the recording pending. Diagnostic vocabulary codes are preserved and
date_choice_required is appended as code 17.

Candidate and test logs are outside Git under
C:/Git/Local-Dictation/build/b128-calendar-date-choice-rc12-20261203.

Physical acceptance is pending. Synchronize the original recording and check
that both dates appear. Select 4 December at 15:00 for this test. Verify a
single Google event, confirmed delivery, and the refreshed Note agenda.
Repeat synchronization and confirm that a second event is not created.

The final reviewed Python run completed 563 tests with three skips and no
failures. The native host suite and ESP32-S3 build passed. The earlier full
run encountered a transient PermissionError while an existing watcher test
read its startup descriptor. That test passed in isolation and the final
full suite passed.

The review also covered transport/deadline cancellation, completing a selected
date in one-item sync mode, and excluding nonexistent or ambiguous DST wall
times. When only one valid date remains, the Note asks to confirm it.

The reviewed candidate was installed on B128 and verified by complete 8 MiB
readback. Its application SHA-256 is

    8e87f1fb86404feee2e87850fbe5eeeac76c8245ec1b155f9920f630a6656779

The paired USB read reported v2.0.0-stage3-rc12, Wi-Fi enabled, Bluetooth
disabled, zero pending audio and one pending delivery. The original Calendar
recording remained pending. Managed Bridge and the sync watcher were restored.
Physical date selection and final Calendar delivery still await confirmation.
The private recovery receipt is outside Git under
C:/Git/Local-Dictation/backups/b128-rc12-date-choice-20261203-005503.
