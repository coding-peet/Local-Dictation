# Stage 3 physical acceptance on the dev Note

Run these trials when the dev Note is released from Stage 2. The four sections
cover REC lock and rollover, spoken continuity, archive deletion and REC
during an Ask Kubo voice answer. The full physical acceptance suite remains open.

## Historical trial1 checkpoint, 28 November 2026

This checkpoint belongs to `2.0.0-stage3-trial1`. Its PC reference image
was `firmware/pala_note_stage3_trial/firmware.bin` under
`C:/Git/Local-Dictation/build/pala-note-stage3-four-trials-20261128`,
SHA-256 `a207d06974279c4ccb443f9520435ae532b3092cf6f2672d34075543edfed42a`.

The dev Note locked REC and stopped with the upper button. The display
updated the timer every five seconds. One 365.76-second recording yielded
two WAV parts of 300.00 and 65.76 seconds under the same recording ID.
Audio joined from USB matched the microphone PCM checksum. The equivalent
Web Companion download still needs a physical check.

In a separate local run, Whisper Large v3 transcribed that WAV in 170.074
seconds, with a 1,800-second processing deadline and a 1,860-second Bridge
wait. The earlier run in the normal Bridge produced no verified result.
Its cause remains open.

A different physical recording went through the ordinary USB recorder
worker with the opt-in Google Tasks MCP adapter. The dev Note saved the
transcript and acknowledged delivery. Provider readback found exactly one
task with the complete matching text in the designated development list.
The Note was returned to BeforeSleep after the trial. Calendar and Docs
writes and physical use of the other transports remain open. All 69
targeted Python tests for the MCP adapter, recorder delivery, USB and
Google Tasks passed for this checkpoint.

## Diagnostic profile diag3, 29 November 2026

The dev Note ran `2.0.0-stage3-trial2-diag3` with its original 2 GB FAT32 card.
Full flash readback verified the application and all bytes outside it.
Application SHA-256:

    891ded054464e9afb1b894f76bb69b119909bc40c6ae666b4c4170213e49151d

Developer mode was off at first boot. The paired USB settings page saved
and read back both states. With the mode off, the device rejected the
diagnostic snapshot, simulated input, immediate USB card service and the
request to enter card service at next boot. Enabling the mode persisted
through the SD service reboot. Recording sync timing returned to BeforeSleep.

- A simulated upper triple tap triggered manual sync 16 ms after the last
  release. Physical button behavior still needed a separate live USB run
  when this checkpoint was recorded.
- Companion previously panicked during mDNS teardown. Diag3 uses the
  active responder for Companion and stops it before removing the Wi-Fi
  interface. With simulated button input, the panel acknowledged Connecting
  after 3,607 ms and displayed the address after 5,682 ms. The device
  returned to Home without a reset.
- The archive listed a single link for the long take. The 10,416,684-byte
  download matched all 5,208,320 microphone frames and PCM CRC32
  `2ee233d4`.
- The SD dump contained 66 events, including all 54 events captured across
  the three corresponding live USB runs.

All 430 Python tests, 36 browser tests and the native host suite passed.
For the live collector and SD dump commands, see
[Stage 3 diagnostic firmware](../../devices/kubo-note/README.md#stage-3-diagnostic-firmware).

## Diagnostic profile diag4, 29 November 2026

The dev Note ran `2.0.0-stage3-trial2-diag4` with its original 2 GB FAT32 card.
A complete 8 MiB backup and full flash readback verified the application
and identical bytes outside it.

Application SHA-256

    3a16fcba9ab10eb949471efc5fb0084b8c9ac4326c17810d2ee7a2c2b1e27c53

The earlier diag3 physical test accepted the upper triple tap 21 ms after
the last release. With the PC USB Bridge stopped, the firmware first
requested the Wi-Fi sync screen 25,789 ms after accepting the gesture.
A separate diag3 run using simulated input and a paired USB session
received the first verified audio block after 186 ms.

Diag4 shows Connecting when it accepts manual sync. Queued recording work
gets the first transport attempt before the separate Home metadata refresh.
The firmware continues serving the transport while the panel refreshes.

The diag4 tests used simulated button edges on the physical dev Note.
Display and Wi-Fi timings are measured on the Note from accepted gesture.
USB audio and handoff timings use the PC monotonic clock from receipt of
that gesture event.

| Event | Bridge stopped | Paired local USB Bridge |
| --- | ---: | ---: |
| Last release to gesture acceptance | 17 ms | 16 ms |
| Panel acknowledged Connecting | 577 ms | 577 ms |
| First Wi-Fi sync screen requested | 9,693 ms | |
| First verified USB audio block | | 640 ms |
| Panel acknowledged Syncing | | 2,480 ms |
| Resumed handoff acknowledged | | 18,871 ms |

The resumed test used the previously verified 9,600,044-byte first
WAV part in the local Bridge cache. The remaining 816,684 bytes arrived
over USB and matched the archived WAV exactly. Local Dictation transcribed
the recording. USB readback from the Note matched the saved 275-byte UTF-8
transcript byte for byte.

The ESP32-S3 build, 431 Python tests, 36 Web Companion tests and native host
suite passed. Local evidence is under the build directory
`pala-stage3-manual-sync-20261129/device-qualification-01`.

### Physical upper triple tap on diag4

The dev Note `70041DD816A8` ran diag4 with the original 2 GB FAT32
card (`CE57-D728`). The operator pressed the actual upper button three times
and observed the Slovak Pripájam caption. The SD diagnostic dump contains the
three physical release timestamps and the accepted gesture. The acceptance
came 20 ms after the final release, and the e-paper panel acknowledged the
Connecting image 577 ms after acceptance. The firmware requested the Wi-Fi
sync screen after 6,593 ms, then the Bluetooth sync screen after 10,340 ms.
The trace returned to Home after 26,347 ms without showing Syncing for this
gesture. These events establish the physical gesture and display response.

The verified diagnostic copy is `device-qualification-01/diag4-physical-triple-tap-sd.log`
in the same build directory. Windows safe ejection released the FAT32 volume
and the Note returned to its USB recorder interface.

### Archive deletion and Bluetooth on diag4

Peter designated the original 2 GB development card as test media. The
20,180 files in the active recorder data roots were backed up and verified.
Those roots were moved outside the active fixture paths on the card. The
recorder saw only the 20 checked files in the disposable fixture.

Web Companion showed November 2026, two pending transcriptions and one
pending delivery. A fresh confirmation returned HTTP 202. The USB snapshot
confirmed removal of all November fixture files and queued jobs. December
and the remaining fixture files matched their original hashes. Settings
reported 475 MiB before and 470 MiB after. FAT32 free space increased by
4,603,904 bytes for 4,544,738 logical bytes removed.

The Bluetooth-only bench transferred the 152,336-byte synthetic WAV
1074614356 over the authenticated BLE link. The stored PCM CRC32 is
a685caae. A later BLE session retrieved the local transcript, which matched
both the Bridge result and USB SD readback byte for byte. This run used
local transcription without a Workspace write destination.

After the trials, all 20,180 files were restored to their original paths
and matched the pre-test SHA-256 manifest. USB readback confirmed that both
radios were enabled again and sync timing was back to BeforeSleep.

### Wi-Fi, Workspace and speech follow-up

Web Companion opened on the Note's saved Wi-Fi network using its verified
LAN address. That run left the recorder handoff over Wi-Fi open. The regular
Bridge occupied 8443 throughout. The separate development listener on
18443 received no request, including with that port configured as the
Note's temporary fallback. The original fallback was restored.

A live read from the existing development Workspace grant returned four
Calendar rows and three Saved items. The eight synthetic MCP write cases
passed. The configured write grant allows Tasks. Live Calendar and Docs
writes remain open.

The native speech host test passed and the local Piper path produced 24 kHz
mono PCM. The subsequent diag5 trial below covers REC during audible speech.
REC during month deletion and deletion recovery after a power cut remain open
on the development Note.

Archive, BLE, and recovery evidence are in
`device-qualification-01/archive-trial-01` under the same build directory.

### Wi-Fi recorder handoff on port 8443

The dev Note ran diag4 and used a simulated upper triple tap to start
synchronization. Wi-Fi was enabled, Bluetooth was off, and the USB port
sent only the diagnostic gesture. The paired development Bridge on 8443
received the sealed 159,396-byte synthetic WAV 1074613332. Its full WAV
SHA-256 matched the fixture and the PCM CRC32 was d415e867.

A later Wi-Fi sync retrieved the local transcript. USB SD readback matched
all 72 bytes of the transcript returned by the Bridge. The original 56
work files were restored and matched their pre-test SHA-256 hashes. The
Note's radio, sleep, and sync settings were restored and read back.

The regular Bridge returned on 8443 as a standalone process with the
original profile and TLS certificate. A pinned HTTPS check verified a
successful authenticated request. A subsequent handback started the regular
Bridge from Local Dictation and verified authenticated HTTPS on the same port.

Evidence is under the existing build directory at
`device-qualification-01/wifi-8443-trial-01`.

## Prepare the bench

Run button sequencing and interruption regressions in the native host harness
and replay supported gestures on the paired development Note in Developer mode.
Use the trace to verify the order of operations, cancellation, and recovery.

Diagnostic replay covers taps, triple tap, and the Companion chord. On diag6,
the Ask Kubo interruption also runs with simulated input while playback and
capture own the foreground. Run that scenario for firmware regression checks.
Use the physical trial to measure the actual button and check intelligibility
of speech starting at the button press.

- Use the dev Note with USB identity `70041DD816A8` and the existing paired
  dev Bridge state. Use one process at a time on the USB recorder port.
- Use the integrated `pala_note_stage3_trial` candidate from
  `C:/Git/Local-Dictation/build/pala-stage3-integrated-20261128`.
  The application is `firmware/pala_note_stage3_trial/firmware.bin`;
  the matching Bridge is in `bridge`. Verify the application and ELF
  hashes against the [integrated PC qualification](pala-note-stage3-pc-tests.md#integrated-windows-candidate-28-november-2026).
  Keep a verified flash backup. The live capture and card-mount commands
  require the authenticated dev Note to report `2.0.0-stage3-trial2`.
  Offline verification also reads earlier trial1 evidence. Before and
  after evidence and any survivor trace must belong to one build.
- Back up the existing 2 GB card and check it is the test card. Capture and
  playback trials can use its normal dev contents. The archive deletion trial
  requires a verified disposable fixture, so run it separately or last.
- Use the packaged Bridge with the paired development profile. Select
  transcription-only processing for the capture, rollover and interrupt
  trials. After the collector releases the USB port, use the normal paired
  recorder sync to hand off the recording. After Bridge finishes
  transcription, sync again to retrieve the result and verify the
  transcript on the card. Keep Google writes disabled and leave automatic
  sync idle during the archive deletion fixture.
- Sign in to Web Companion using the device's existing password. Open it
  with both buttons held for three seconds on Home. Use the address shown
  on the Note. Leave Companion and return to Home before sending any USB
  maintenance request.
- Arrange a live view of the local PC console. The speech cues are
  1.5 seconds apart. Start REC only after the bench operator sees USB READY.

Run commands from the canonical repository root. Set the actual dev Bridge
state folder and select a fresh output directory for each run. The scripts
refuse to overwrite trace and snapshot files. Update the card drive letter
each time Windows mounts Pala Note SD.

~~~powershell
Set-Location 'C:/Git/Local-Dictation/repo'
$trialBuild = 'C:/Git/Local-Dictation/build/pala-stage3-integrated-20261128'
$trialEvidence = Join-Path $trialBuild 'physical-run-01'
New-Item -ItemType Directory -Path $trialEvidence | Out-Null
$env:VIRTUAL_ENV = Join-Path $env:LOCALAPPDATA 'PalaBridge/app/.venv'
$bridgeState = 'C:/path/to/paired-dev-bridge-state'
$capture = 'devices/kubo-note/tools/stage3_capture_trial.py'
$archive = 'devices/kubo-note/tools/stage3_archive_trial.py'
~~~

## 1. Lock REC, cross five minutes and stop

~~~powershell
py -B -X utf8 $capture watch long $bridgeState "$trialEvidence/long.jsonl"
~~~

1. Hold upper REC until the display offers LOCK near the lower button.
2. Press lower while upper is still held. Wait for ZAMKNUTE, then let go of
   both buttons. Check that the display continues to indicate recording.
3. Stay quiet until the countdown. Speak **Na námestí** on the SPEAK cue at
   about 4:59, then **stojí modrý bicykel** on CONTINUE at about 5:00.5.
   Speak naturally through the boundary. Stop with a new upper press on
   the STOP cue at about 5:15.
4. Repeat the lock sequence with the short trial. Stop with a new lower
   press at the cue near 12 seconds. Run this one from Home.

~~~powershell
py -B -X utf8 $capture watch short $bridgeState "$trialEvidence/short.jsonl"
~~~

The countdown projects the Note's first buffered PCM time onto the PC
monotonic clock using the two timestamps in the USB event. USB transit,
console latency, reaction time and mic sampling drift still affect the cue
heard or seen by the operator. Confirm spoken placement using the recorded
boundary excerpt. Treat the simulated schedule checks as PC evidence.

Wait for the long take's transcript to be committed. Open the archived
month in Web Companion and save the listing as UTF-8 HTML. Use Download WAV
on the measured ID and save that response outside the card. Return the Note
to Home, then mount its card over USB.

~~~powershell
py -B $archive mount $bridgeState "$trialEvidence/capture-settings.json"
# Example drive letter. Verify the dev Note USB volume before using it.
$testCard = 'D:/'
py -B -X utf8 $capture verify "$trialEvidence/long.jsonl" $testCard --listing "$trialEvidence/listing.html" --download "$trialEvidence/download.wav" --boundary "$trialEvidence/boundary.wav"
py -B -X utf8 $capture verify "$trialEvidence/short.jsonl" $testCard
~~~

Pass when both STOP buttons work in their respective trials, the long
capture has exactly one archive item and download link, and the first
WAV has 4,800,000 frames. The second part follows without loss or duplication.
The sealed part index, both WAV checksums, combined frame count and microphone
CRC agree. The joined Companion download and complete card transcript also agree.
On trial2 the short recording must have one manifest entry matching its PCM
length and CRC and a valid end marker. A short trial1 recording has no manifest. Listen to the six-second excerpt for both halves of
the phrase on their respective sides of the boundary. An optional
`--model-root` with the ASR environment independently transcribes those
sides and flags disagreement for listening. Eject the USB volume safely
and verify that the Note returns to Home.

## 2. Check long dictation against noise on PC

This is the repeatable control for the physical rollover. It uses the
actual multipart Bridge and local Slovak Whisper with a fixed synthetic
reference, low-level noise and attenuated words. A fresh results directory
keeps the previous evidence available.

~~~powershell
$env:VIRTUAL_ENV = 'C:/AI/PalaNote-ASR/.venv'
$reference = 'C:/Git/Local-Dictation/build/pala-note-stage3-four-trials-20261128/spoken.wav'
py -B -X utf8 devices/kubo-note/tools/stage3_quiet_voice.py $reference "$trialEvidence/voice-controls" --model-root 'C:/AI/PalaNote-ASR/models'
$env:VIRTUAL_ENV = Join-Path $env:LOCALAPPDATA 'PalaBridge/app/.venv'
~~~

Read each case JSON. The target is both sentences in order and zero added
words. Noise alone should produce an empty transcript. The 28 November
2026 PC run reproduced 11 inserted words in each speech-plus-noise case
and 13 words from noise alone. The clean control matched exactly. Exit
code 1 records an acceptance mismatch and retains the results.

## 3. Verify archive deletion over USB

Use `C:/Git/Local-Dictation/build/pala-note-stage3-mcp-card-20261127`.
Keep its manifest on the PC. Copy only the contents of `card-root` to the
empty disposable FAT32 test volume in the dev Note service mode. Keep a
verified backup of any prior contents before staging the fixture. Leave
the card in the Note and eject the volume. Advance only after confirming
that the device has loaded the fixture and the pending jobs are idle.

1. With Companion open, check the November log and open its Delete
   confirmation. It must identify November 2026 with two pending audio
   records and one pending delivery. Save the confirmation HTML on the
   PC. Keep its session data private. Cancel and return to Home.
2. Mount and collect the before snapshot. Check the USB VID/PID
   `303A:0002`, dev serial and FAT32 volume. Eject and return to Companion.
3. Reopen the confirmation after ejecting. Check the same month and counts
   before approving. The reboot invalidates the previous confirmation.
   Wait for deletion and the Settings SD usage refresh, then return Home.
4. Mount the card again. Verify the after snapshot and eject safely.

~~~powershell
$fixture = 'C:/Git/Local-Dictation/build/pala-note-stage3-mcp-card-20261127'
$manifest = Join-Path $fixture 'manifest.json'
py -B $archive mount $bridgeState "$trialEvidence/archive-settings-before.json"
# Set $testCard to the current Pala Note SD drive.
py -B $archive before $testCard $manifest "$trialEvidence/archive-settings-before.json" "$trialEvidence/archive-before.json" "$trialEvidence/confirmation.html"
# After ejecting, confirming deletion and waiting for completion.
py -B $archive mount $bridgeState "$trialEvidence/archive-settings-after.json"
# Check the drive letter again before running the after comparison.
py -B $archive after-delete $testCard $manifest "$trialEvidence/archive-settings-after.json" "$trialEvidence/archive-after.json" "$trialEvidence/archive-before.json"
~~~

Pass when all November fixture files and work entries disappear, December
and the other baseline files keep their checksums, and Settings and the
FAT32 volume both report more free space. The fixture removes 4,544,738
logical bytes. FAT32 allocates in clusters. Record the actual disk delta.

For REC during deletion, restore the fixture and take a fresh baseline.
With the Note at Home, start `watch during-delete` in its own console,
then enter Companion, confirm deletion and take one short REC during the
operation. The recorder must accept it at a safe opportunity. After
completion, pass `--survivor-trace` with that run's trace to the after
comparison. It verifies the new recording's CRC and pending job. Confirm
actual overlap independently. A good after snapshot alone establishes
preservation and cannot place REC inside the delete operation. Use the
cases in [Stage 3 PC acceptance](pala-note-stage3-pc-tests.md#archive-log-view-and-month-deletion-cases)
for confirmation changes, active delivery and recovery. A physical power
cut requires an observed durable journal and incomplete deletion. Keep
those cases open when the timing evidence is unavailable.

## 4. Interrupt Ask Kubo during speech

### Run the diagnostic scenario without a bench operator

Use diag6 or the current diagnostic build. Enable Developer mode on the
development Note. Start from Home with Wi-Fi enabled, Bluetooth off and
manual sync. Keep the collector's USB port free.

Run the fixture Bridge with the development Note's existing Wi-Fi pairing.
The fixture validates an uploaded question WAV, supplies a fixed transcript
and streams a prepared spoken answer. It leaves the ordinary Bridge profile
and the recording archive outside its data directory. Use port 8443 only
after releasing any listener already using it.

~~~powershell
$fixture = 'devices/kubo-note/tools/stage3_ask_fixture.py'
# Prepare once with local Piper, or use --pcm with an existing answer.pcm.
py -B -X utf8 $fixture $wifiPairing $trialEvidence --prepare
py -B -X utf8 $fixture $wifiPairing $trialEvidence
~~~

After the fixture announces readiness, run the collector in a separate shell.
Use the Note's paired USB state as `$bridgeState`. The collector arms the
lower-button hold, then the device waits for actual playback before it presses
REC. It also releases REC after the new recording starts.

~~~powershell
py -B -X utf8 $capture watch interrupt-simulated $bridgeState "$trialEvidence/interrupt-simulated.jsonl"
~~~

After completion, create the empty file `stop-bridge` in `$trialEvidence` to
close the fixture. Mount the card with the diagnostic tool and run the verifier.
This checks the WAV and its microphone CRC without requiring a transcript.
Restore the Note settings and the ordinary Bridge after the run.

~~~powershell
py -B -X utf8 devices/kubo-note/tools/stage3_diagnostics.py $bridgeState --card
# Set $testCard to the current Pala Note SD drive.
py -B -X utf8 $capture verify "$trialEvidence/interrupt-simulated.jsonl" $testCard
~~~

### Check the real button and first spoken word

Use an isolated paired Bridge that can give a spoken answer through the
normal Ask Kubo gesture. Stage the public question and a long response
before starting the measurement. Use the Note speaker as the cue.

~~~powershell
py -B -X utf8 $capture watch interrupt $bridgeState "$trialEvidence/interrupt.jsonl"
~~~

1. Hold the lower button to ask a public question with a long answer, such
   as asking Kubo to describe the route of the Danube in five sentences.
2. Once speech is audible, immediately hold upper REC and say
   **Modrý bicykel stojí pri bráne.** Release after speaking. Check that
   playback stops and the recording screen appears from the same press.
   Check that releasing REC saves the recording and returns to Home.
3. Once the Note returns to Home, read the saved WAV from the card over
   USB. Listen to its start for the complete first word and use a local
   transcript as a second check. Eject the card safely after the check.

~~~powershell
py -B -X utf8 devices/kubo-note/tools/stage3_diagnostics.py $bridgeState --card
# Set $testCard to the current Pala Note SD drive.
py -B -X utf8 $capture verify "$trialEvidence/interrupt.jsonl" $testCard
~~~

If the transcript is on the PC, pass `--transcript` with its path. The
verifier still compares the CRC of the WAV on the card to the microphone CRC.

The trace reports REC edge to playback shutdown, shutdown to first PCM,
and REC edge to first PCM, all from the Note clock. Playback shutdown is
measured in firmware after releasing audio I/O. Record the speaker and
screen observations separately. Pass when the trace shows a single
interrupted playback, valid microphone frame count and CRC, and the archived
WAV contains the complete test sentence including the first word.

### Physical REC interruption on diag4

The operator held the lower button and asked for a description of the
Danube. The paired development Bridge used local recognition and served
a prepared Slovak answer. The operator heard the answer, pressed REC,
spoke the test sentence, and reported that the recording screen never
appeared.

The USB trace captured one playback start at 2,125,895 ms and a cancelled
playback end at 2,129,413 ms with no playback failure. The 3,518 ms interval
is elapsed playback, since this path recorded no independent REC-edge
timestamp. The only microphone count and CRC in the trace belong to the
lower-button question. No new recorder PCM or archive event was observed.
SD readback found the question WAV and no new archived recording from the
interruption. The first-word check therefore failed at recording start.

The streaming path uses REC to cancel playback. The answer browser waits
for release of that REC press. In this run there was no handoff of the
same hold to the recorder.

Evidence is in the same build directory at
`device-qualification-01/ask-interruption-02` with the suffix `fourth`.

### REC handoff candidate on diag5

The audio worker queues the original REC edge after releasing the codec.
The recorder can acquire PCM while the foreground closes the network request.
The host regression verified one request with the original edge after the
speaker was muted and the codec released.

The development Note `70041DD816A8` booted
`2.0.0-stage3-trial2-diag5` to Home with paired USB and the 2 GB card.
The complete flash readback matched the new image and the backed-up bytes
outside the application.

The physical retest passed on 29 November 2026. One upper REC hold stopped
the audible answer after 32 ms and started microphone capture after 68 ms,
both measured from the original button edge. Playback did not restart.
The operator observed the new recording.

Card readback verified all 84,736 mono PCM frames of note `1073808467`
against the microphone CRC32 `056a0bbe`. Local Dictation transcribed the
full sentence “Modrý bicykel stojí pri bráne.”, including the first word.
The trace and WAV verification report are in
`pala-stage3-rec-interrupt-20261129/physical-retest-01` under the build directory.

### Autonomous Ask Kubo interruption on diag6

The development Note ran `2.0.0-stage3-trial2-diag6`. Flash readback matched
the image and every backed-up byte outside the application.

The Note injected both holds. It uploaded a real question WAV with 10,752
microphone frames, received the fixture transcript and streamed the prepared
spoken answer through the speaker. The first playback block triggered the
REC schedule. Playback stopped 28 ms after the injected REC edge and the
microphone delivered its first PCM block 64 ms after the same edge.

The USB stream missed the first-PCM line. The collector now supports
recovering that timestamp from the Note's retained measurement. For this
run, readback matched the edge, archive ID, frame counts and CRC before the
timestamp was added to the trace. SD verification matched all 31,488 PCM
frames of archived note `1073809491` and microphone CRC32 `18a834f4`.

This run exercised the button and audio handoff with a fixed transcript and
answer. The spoken first-word measurement is recorded in the diag5 trial.
After the run, the original Note settings were restored and Local Dictation's
managed Bridge returned an authenticated HTTPS 200 on port 8443.

Evidence is in `pala-stage3-dev-button-audio-20261129/autonomous-trial-01`
under the build directory.

### Archive baseline on diag6

The diag6 pre-push run passed 436 Python tests, 36 Web Companion tests
and the native host suite. On a synthetic card, the archive job yielded
to REC, reopened the journal after an interrupted delete, and completed
the planned month without deleting the newly recorded WAV.

The device-side REC overlap and physical power-loss results are recorded
below.

### FAT32 restart replay on diag6

The development Note used its original 2 GB FAT32 card. The PC staged an
isolated synthetic month and a complete deletion journal, then removed the
first approved file before the Note booted. After restart, the Note
removed the remaining unchanged approved file and cleared the journal.
It preserved the replacement with the same filename, the new file in that
month and a file in the adjacent month. Their SHA-256 values matched.
Only the fixture files were removed during cleanup. Evidence is under
`pala-stage3-fat-replay-20261129` in the build directory.

This trial validates actual restart replay on FAT32 from a prepared
post-unlink state. The later diag8 trial verifies a cut during deletion
on the device itself.

### Diagnostic archive REC fixture

The diag7 image can inject an upper REC hold after the first real unlink
of a prepared deletion journal on the dev Note. The trigger is limited
to the verified diagnostic device, Developer mode and the one-use
fixture marker. The normal archive loop owns the deletion throughout.

The staging helper uses two unused months on the isolated fixture. It
creates 24 journal entries and a protected file in each month. After
normal boot, collect the retained REC summary and release pages before
remounting the card. Save both pages from the same measurement revision
as `rec-metrics.json` in the evidence directory.

~~~powershell
$overlap = 'devices/kubo-note/tools/stage3_archive_rec_fixture.py'
py -B -X utf8 $overlap stage $testCard $trialEvidence
# Safely eject the card and allow the Note to boot.
py -B -X utf8 $overlap collect $bridgeState $trialEvidence
# Set $testCard to the current drive after the collector requests the mount.
py -B -X utf8 $overlap verify $testCard $trialEvidence --clean
~~~

### Autonomous archive REC result on diag7

The development Note ran `2.0.0-stage3-trial2-diag7` on its original
2 GB FAT32 card. At 723 ms from boot the first approved file was removed,
and the one-use trigger applied REC. The microphone delivered PCM after
357 ms and stopped at 2,731 ms. No unlink was recorded during PCM
capture. Deletion resumed and completed all 24 approved files at
6,065 ms. The one-use marker and journal were gone after the run.

One new WAV survived with all 26,880 microphone frames and CRC32
`99e95d3a`. Its pending work item remained. Both protected files
matched the staging SHA-256 values and were removed during fixture cleanup.
The evidence is in `pala-stage3-archive-rec-diag7-20261129/overlap-trial`.
The final automated run passed all 437 Python tests.

The rest of the release matrix, including live Workspace views and
provider checks, is in [Stage 3 PC acceptance](pala-note-stage3-pc-tests.md).

### Archive deletion recovery after power loss

The archive now reads FAT timestamps in the configured local time zone from
startup, including when the RTC cannot anchor the clock. Network time sync
uses the same time-zone rule.

On the development Note ending in 16A8, diag8 stopped after the first
confirmed unlink in an eight-file fixture. The automated trial restarted
without an RTC anchor. A second trial cut USB power for 11.6 seconds and
confirmed a cold boot.

Both trials removed all eight approved files and cleared the journal. A
same-size replacement with a different modification time, a new file in the
same month, and an adjacent month file matched their original checksums.

After the physical cut, the FAT32 read-only check found no errors and
all 145 compared current-format archive files matched the pre-trial
SHA-256 values. Safe eject returned the device to normal USB mode.

Evidence is in `pala-stage3-archive-recovery-diag8-20261129` under the build
directory, in `restart-trial/verified.json` and `power-trial/verified.json`.
The power trial also retains the USB timing, cold-boot trace, archive
checksums and FAT32 scan.
