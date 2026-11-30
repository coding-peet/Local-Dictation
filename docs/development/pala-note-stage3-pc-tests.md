# Stage 3 PC acceptance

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
The operator confirmed the recording went through. Direct observation of
the waiting and delivered indicators on the Note display remains open.

The Python suite ran 440 tests with one skip. The native Stage 3 suite
covered monthly navigation, waiting counts, Wi-Fi intake, and Workspace
views. Live Docs writes still need a scoped test destination and readback.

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
