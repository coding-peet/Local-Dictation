# Kubo Note PC qualification on 27 November 2026

This historical snapshot records PC tests before hardware acceptance.
Use current project instructions for paths and deployment decisions.

## Where it started

The side thread prepared PC tests for Stage 2 while the main thread used the dev Note. Work
then expanded to the Stage 3 Bridge, Google Workspace views, Web Companion and long
recordings. All firmware qualification described here ran on the PC.

## Decisions and results

**Stage 2 restart and delivery diagnostics.** The USB collector starts before the restart
request, sends the request once and reacquires the same device if its COM port changes. The PC
verifier checks the WAV against microphone frames and CRC, the selected transport, the SD
receipt and one matching Google task. The main thread owns the physical restart, Wi-Fi
delivery and second-Bridge takeover trials.

**Saved items, Calendar and OAuth.** A lower tap on Home opens up to 32 open items from the
selected Tasks list in provider order. Calendar combines scheduled tasks and primary Google
Calendar events. The mixed task/event view was tested on synthetic data. The
read client requests `tasks.readonly` and `calendar.events.readonly`. Google grants event-read
access more broadly than one calendar, so the Bridge queries `primary` explicitly. Renewable enrollment and refresh on the device path remain open.

**Workspace writes.** Live Tasks MCP created one task in a dedicated list and read it back
exactly once. Calendar MCP rejected `calendar.app.created` with HTTP 403. With separately
authorized `calendar.events`, create and readback succeeded for one private test event.
Deletion of the identified empty disposable calendar was verified by HTTP 404. These were
individual test operations. The installed Bridge still uses its existing production write
transport. For Tasks, Calendar and Docs, PC doubles exercised lost replies, readback and
takeover by a second Bridge. Live Docs text, revision and named-range readback remain
unverified. Peter selected Tasks for ordinary dictation and deferred Docs.

**Ask Kubo and Web Companion.** A lower hold on Home routes questions to the paired Bridge.
Public questions use web search. Private scheduled-task questions use read-only Tasks. PC
tests also covered interrupting synthesized speech with REC, monthly log viewing, confirmed
month deletion and replay, preservation of later files, and refreshing SD usage after
deletion. The synthetic disposable-card fixture and its manifest are separate from Peter's
original 2 GB card.

**Hands-free recordings.** The first PCM block triggers the REC screen. It shows a dot,
battery and sample-based elapsed time. A lower press in the first five seconds marks a moment.
Then the lower button offers LOCK. The Slovak confirmation reads `ZAMKNUTE`. Releasing the
original presses keeps recording. A fresh press of either button stops it.

At 16 kHz mono PCM16, each full part contains 4,800,000 samples. The Note retains one
recording ID, including across a month change. The Bridge verifies part checksums, reuses
confirmed parts on retry and returns one transcript. Web Companion downloads a contiguous WAV
and the full UTF-8 text. Oversized Tasks text uses a preview with an archive reference.

## Key files for the next session

- Recorder plan, including remaining Stage 3 acceptance tasks —
  `docs/superpowers/plans/2026-11-25-pala-note-recorder-rework.md`.
- Stage 2 restart, WAV, Google readback and takeover procedures —
  `docs/development/pala-note-stage2-pc-trials.md`.
- Stage 3 PC commands, component coverage, fixture checks and hands-free results —
  `docs/development/pala-note-stage3-pc-tests.md`.
- PC candidate and evidence — `C:/Git/Local-Dictation/build/pala-note-handsfree-20261127`. The
  directory contains the firmware, build and test logs, synthetic speech and the offline voice
  probe.
- Disposable fixture —
  `C:/Git/Local-Dictation/build/pala-note-stage3-mcp-card-20261127/stage3-card-fixture.zip`.
  Its SHA-256 is `d1e5d4ff3421fcb82058e8c57534530915c426639d3649dd938439cf6bd33d4a`.

## Verification

| PC evidence | Observed result |
| --- | --- |
| Native writer, PCM ring and readback | One simulated hour produced 12 WAV parts and 57,600,000 samples. A 6.512-second writer stall at the first rollover used 408 of 1,024 buffer slots at peak. Input and joined WAV CRC32 both equalled `2f6f41f8`. |
| Interrupted capture and transfer | Host tests recovered a torn final WAV and a pending transcript. Bridge tests exercised corrupt or missing parts, lost responses, a second Bridge, Wi-Fi to USB continuation and one transcript commit. |
| Real local ASR | Synthetic Slovak speech crossed the physical part boundary. Local Whisper returned “Na stanici čaká červený vlak. Na námestí stojí modrý bicykel.” Digital silence at the edges was skipped for inference. The source WAV retained it. |
| Regression suites | 402 Python tests, 32 Node tests and native host programs passed. Host checks exercised the REC and LOCK paint functions and Web Companion downloads. |
| Firmware | `pala_note_stage3` built to 2,639,104 bytes. SHA-256 is `075b3754eff629c187ff7a2aadd9fc06f635f7eeeba26b0ba48fbb9faa7b59a2`. |

To check the saved binary on this PC:

~~~powershell
$results = 'C:/Git/Local-Dictation/build/pala-note-handsfree-20261127'
Get-FileHash -Algorithm SHA256 -LiteralPath "$results/firmware/pala_note_stage3/firmware.bin"
~~~

## Deferred and open work

The main chat should select firmware and Bridge from a compatible checkout after integrating
the final Stage 2 changes. The hash above identifies the PC-tested image. A later rebuild has
its own identity. The separate destructive month-deletion and power-loss trials require
disposable media. Other Stage 3 hardware checks include paired Workspace refresh, real e-paper
and speech interaction, and FAT32 capacity accounting.

## Pick up here

1. Finish Stage 2 first. Then identify the dev Note and the same 2 GB card. Start the trace
   and tell Peter when to hold upper REC.
2. Verify visible REC and battery, the lower LOCK offer after five seconds and the persistent
   lock confirmation. Release both buttons and keep the device recording on the table.
3. Run for about 5 min 15 s. Give Peter a cue early enough to speak one identifiable sentence
   across 5:00. Stop with a fresh press. Use a second short locked take for the other STOP
   button.
4. For the long take, verify one ID and two ordered WAV parts. Part one should contain
   4,800,000 samples, or 9,600,044 bytes with its header. Check the total sample count, joined
   audio, one Web Companion WAV and one stored transcript containing the boundary sentence in
   order. Compare joined PCM CRC32 with the microphone trace when the chosen build emits it.
   Record the image identity, card, observations and any missing measurement.

Record the physical result in the main thread and the hardware qualification record.
