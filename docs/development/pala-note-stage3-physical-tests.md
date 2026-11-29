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

## Prepare the bench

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

Use an isolated paired Bridge that can give a spoken answer through the
normal Ask Kubo gesture. Stage the public question and a long response
before starting the measurement. Use the Note speaker as the cue.

~~~powershell
py -B -X utf8 $capture watch interrupt $bridgeState "$trialEvidence/interrupt.jsonl"
~~~

1. Hold the lower button to ask a public question with a long answer, such
   as asking Kubo to describe the route of the Danube in five sentences.
2. Once speech is audible, immediately hold upper REC and say
   **Modrý bicykel stojí pri bráne.** Release after speaking. Check the
   playback stops and does not restart. Check that the answer stays readable
   when returning from REC.
3. Save the transcript of that REC, return to Home and read the card over
   USB. Eject safely after the check.

~~~powershell
py -B $archive mount $bridgeState "$trialEvidence/interrupt-settings.json"
# Set $testCard to the current Pala Note SD drive.
py -B -X utf8 $capture verify "$trialEvidence/interrupt.jsonl" $testCard
~~~

The trace reports REC edge to playback shutdown, shutdown to first PCM,
and REC edge to first PCM, all from the Note clock. Playback shutdown is
measured in firmware after releasing audio I/O. Record the speaker and
screen observations separately. Pass when the trace shows a single
interrupted playback, valid microphone frame count and CRC, and the card
transcript contains the complete test sentence including the first word.

The rest of the release matrix, including live Workspace views and
provider checks, is in [Stage 3 PC acceptance](pala-note-stage3-pc-tests.md).
