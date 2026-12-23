# Stage 3 physical acceptance on the dev Note

Run these trials when the dev Note is released from Stage 2. The four sections
cover REC lock and rollover, spoken continuity, archive deletion and REC
during an Ask Kubo voice answer. The full physical acceptance suite remains open.

## RC21 on the white development Note (16A8), 23 December 2026

| Image | Bytes | SHA-256 |
| --- | ---: | --- |
| stage3-rc21 | 2,801,776 | 42351b509bdbfec5cfe3ffcde857a73ccd48f6bd369547efb82917a49cb7bf7a |
| trial2-diag14 | 2,862,176 | d929cc69ee040cc12650d56865f30520dbd4b17cb968aabc72c7f49e31c9daed |

Only the diagnostic image went onto the development Note. The grey
production Note (B128) stayed on RC20. Verify the sole USB identity,
paired profile and idle card before entering the ROM loader. Check
the MAC, boot selection and installed trial2-diag13 image. Retain the
verified 8 MiB flash backup and previous application separately. The
removable SD card is outside this backup.

The installation at 0x10000 preserved the final sector tail. All
5,526,432 bytes outside the image matched the original in the full
readback before restart. The paired queue first reported ready at 73.9 s.
The next check at 75.0 s confirmed Home and the original counts.

### USB and capture

Twelve paired status checks passed in 42.19 to 55.41 ms. Dropping
the first AUTH acknowledgement recovered in 3.066 s. Withholding
HELLO responses for 3.93 s recovered in 3.951 s. Each application
request appeared only once.

Use an isolated Bridge profile and disable both radios during capture.
Select After Recording. Send BENCH input test-clip on the paired USB
link. The diagnostic image accepts this only on the development Note
with developer mode on. It times a two-second REC hold and replaces
the microphone samples with a deterministic signal before storage.
Compare the emitted CRC, durable intake bytes and archived WAV. Limit
WORK4 to the new ID. Use a separate offline test database per ID and
block network calls. Supply a fixed transcript and a simulated Tasks
provider. Reopen the Bridge before returning the transcript.

All three captures produced 26,880 frames each. The time from REC to
first PCM was 357, 357 and 354 ms. Each archived WAV contained 53,804
bytes. SHA-256 was identical for all three.

~~~text
7ef79bcb0a3a31c8c85defe73a1cd27570e72e9306d8c8e76e3cdf292f110d02
~~~

- The first check at 0.9 s after archive creation did not yet see an
  active transfer. Stop before intake and close the schedule. Verify
  the pending file, inject a triple press and resume over USB. The
  signed unavailable Workspace reply and sparse Home reply cleared
  the manual request. No older work was taken.
- The next two trials observed the automatic request 1.122 and 1.123 s
  after archive creation. Both transferred without a manual gesture.
  The journal showed intake, transcript, claim and one delivery per ID.
- Immediately after the second delivery a new USB journal session
  timed out during HELLO. A separate read confirmed one delivery.
  The corrected client allows five seconds for the second HELLO on
  a journal read. It never retries a delivery to obtain a receipt.
  The third capture's immediate journal read finished in 53 ms.

### Wireless archive recovery

Keep USB connected for power and diagnostics. Use the original BLE
pairing and the development Note's existing access policy. For Wi-Fi
match the station MAC to the verified USB device before each GET.

| Link | Result for the first test WAV |
| --- | --- |
| BLE | Disconnected after 1,200 bytes. Reauthenticated and resumed with 300 bytes of overlap. Reassembly matched 81.657 s after the cut. |
| Wi-Fi | Closed the first GET after 2,048 bytes. All 10 downloads from zero matched, taking 0.225 to 0.406 s each. Companion returned to Home. |

These wireless tests covered file reads. They did not submit recordings
to a live provider or test radio delivery on battery power.

### Recovery and final checks

From idle Home, BENCH input watchdog paused the main loop in a
restart-safe window. The Note restarted automatically and reported
recovery reason 2 with the monitor active. The queues were ready at
77.441 s after boot, 168 s after arming the trial.

After the restart, withhold the first HELLO response for 3.93 s on the
PC. All three journal reads succeeded in 4.016 to 4.019 s. Each sent
two HELLO commands and one AUTH. All three recordings still had exactly
one confirmed delivery each. Their archived WAVs matched the original
test waveform byte for byte.

The final check showed idle Home, battery at 93%, 471 MiB used on the
1,904 MiB card and the original 51 pending audio items and eight
pending deliveries. Both radios were enabled, Wi-Fi was preferred,
sync was Before Sleep and sleep was 30 minutes. The three test clips
remain in the archive. Earlier recordings were excluded from the tests.

Live speech at the end of an Ask Kubo answer, real Calendar choices
and field use with the restarted Windows Bridge remain separate
acceptance checks. No account changes or production installation were
part of this trial.

## RC21 on the grey production Note (B128), 23 December 2026

The white Note qualified the diagnostic build first. Following separate
approval, the grey Note received the regular stage3-rc21 image shown
above. No diagnostic buttons or synthetic captures were used on B128.

- Exit Local Dictation normally. Verify the grey Note twice using the
  existing USB pairing. Confirm empty queues, no maintenance and the
  installed RC20 release image. Check the ROM MAC and boot selection.
- Save the full 8 MiB flash, compare it with the device and retain the
  previous application partition. The SD card is outside this backup.
- Write 2,801,776 image bytes at 0x10000 and preserve the sector tail.
  The complete readback matched. All 5,586,832 bytes outside the image
  were identical to the fresh backup.

After startup two direct USB reads and two reads through the updated
Windows client confirmed RC21 and empty queues. The direct reads showed
the original 29,801 MiB card with 80 MiB used. Battery was 92%. Both
radios remained enabled, Wi-Fi was preferred and synchronization was
set to After Recording. This check did not exercise a new recording,
a live Google account or automatic radio delivery on RC21.

### Local Dictation and Bridge

Retain all 18 original application files and both previous Bridge
sources for rollback. The installed folder matched all 18 candidate
files after replacing five changed files. The executable still reports
the base revision 47473d7. Use the deployment manifest to identify the
exact client and Bridge file hashes.

The managed USB and network processes started from the checked source
folder after the update. Network readiness took longer than the initial
25-second check. The managed listener on port 8443, loopback settings
and archive pages, and health endpoints on 48125 and 8123 then passed.
The local speech APIs were left running. A separate synthetic check
through the local model matched all ten words with an attenuated start.
Noise alone produced no inference calls.

### Automatic delivery on battery power, 23 December 2026

With USB disconnected and both radios enabled, record one fresh sentence
per priority on the grey RC21 Note. Release REC and leave the Note alone.
Only open Bluetooth settings after delivery to read the journal and change
or restore the priority. No triple press or manual retry was used.

The Note journal identified the same link at intake, transcript save and
delivery for each recording. Times are local. Elapsed time starts at
intake acceptance and excludes recording and initial transfer time.

| Link | WAV bytes | Duration | Accepted | Transcript saved | Delivered | Elapsed |
| --- | ---: | ---: | --- | --- | --- | ---: |
| Wi-Fi | 145,964 | 4.560 s | 03:00:49 | 03:01:17 | 03:01:23 | 34 s |
| BLE | 161,836 | 5.056 s | 03:06:15 | 03:06:47 | 03:06:51 | 36 s |

Both intake payloads matched their stored PCM CRC32 and SHA-256.
Each transcript and task title matched all five expected Slovak words,
including accents, ignoring punctuation and case. The first live
monitor encountered a provisional receipt with no title. A read-only
check of the completed receipts confirmed one acknowledged Google Tasks
ID per recording, two distinct IDs and one delivery confirmation each.

After the second recording, restore Wi-Fi preference and verify it twice.
Both radios remained enabled, After Recording was unchanged and the Note
reported zero pending audio items and zero pending deliveries. The
Bridge intake was also empty. These are two individual successful trials.

## RC20 USB interruption tests, 22 December 2026

### White development Note (16A8)

Use the digests below to identify the corrected candidate. The grey
production Note (B128) stayed on RC19. Tests used the paired development
profile and the Bridge source from the checkout. The installed Windows
application and its production enrollment were left untouched.

| Corrected image | Bytes | SHA-256 |
| --- | ---: | --- |
| stage3-rc20 | 2,801,056 | cbac2ffb376c74599b4ff4fce8db8bf1a3341ac68c41dd62a1e827a7f92c4e78 |
| trial2-diag13 | 2,860,752 | 973ed0681061549121b4cba8acb2dbfe2bbbb0bdb139934592c6b1079449707d |

Before both installations, verify the idle development Note, USB identity,
ROM MAC, flash capacity, boot selection, partitions and installed image.
Save and reread the full flash and compare its digest with the hardware.
Write only the application at 0x10000. Preserve the tail of the final
sector and compare the full 8 MiB again before booting.

Both readbacks matched. The corrected trial2-diag13 image left all
5,527,856 bytes outside the image unchanged. Separate local recovery
copies retain the RC19 and trial2-diag12 applications. Flash backups
exclude the removable SD card. While booting the Note did not yet
answer some requests. Two checks after startup confirmed Home, the
original settings and counts, with the second at 81.7 seconds.

### Reproducing the interrupted USB refresh

Use the paired development device and an isolated Bridge profile.
Exclude production enrollments, active transfers and recordings.
Keep USB connected. Record power, sleep, radio settings, card usage
and both queue counts. Do not claim recordings from the bench card.

1. Turn off both radios for this test. Use BENCH input triple on Home.
   Read the manual request and verify the signed Workspace generation.
2. Send 20 alternating 96-byte and 256-byte PUT blocks and close before
   committing. Reconnect and verify that both request IDs are unchanged.
3. Start a fresh upload. After two complete 96-byte blocks, send only
   the first 11 hex characters of the payload at offset 192. Withhold
   the line terminator. First report the actual short write to the
   client. In a separate case, report a full host write and leave the
   Note with only that prefix twice, including on the retry.
4. Expect the incomplete transfer to fail without a commit. Verify a
   new authenticated session with the original request IDs. Repeat
   with a two-second watcher interval before reconnecting. Use the
   default 450 ms first HELLO. The original client allowed three seconds
   for the retry. The final client allows five seconds for manual Home
   requests and keeps three seconds for other USB operations.
5. Use a synthetic unavailable snapshot. Drop one returned OK at
   offset 192. Require exactly one restart at zero, a signed offline
   receipt and a failed Home result. No delivery can be marked done.
6. Restore the original radio and sleep settings. Check the idle screen,
   the cleared request, a working monitor and unchanged queue counts.

The first RC20 image (trial2-diag12) passed 100 ready-state USB checks.
It also recovered three lost AUTH acknowledgements in 3.05 to 3.07 s.
A short PUT recovered immediately. Two consecutive PUT timeouts
exposed a separate delay after a successful CLOSE in two trials.
A diagnostic run with longer host waiting measured 3.93 s to the first
challenge. The normal client deadline expired before that response.
The diagnostic timeout override was confined to that process.

### Corrected diagnostic build

| USB trial | Short PUT recovery | Recovery after two truncated PUTs |
| --- | ---: | ---: |
| Immediate reconnect | 15.8 ms | 22.6 ms |
| Two-second watcher interval | 26.6 ms | 20.5 ms |
| Two-second interval with final client | 19.6 ms | 14.0 ms |

The times exclude the two deliberate six-second timeouts and any
two-second wait before the new HELLO. They include authentication,
verification of the preserved Workspace generation and the Home request.
All three trials saw the manual request 17 ms after the last release.
The connecting panel appeared about 580 ms after the request. All three
recovered the withheld acknowledgement at offset 192 and restored both
radios, the original 30-minute sleep setting and idle Home.

The first two trials needed an extra status probe after the signed
offline result. This was a separate transition after completion. The
client now allows five seconds for the second manual HELLO only. Other
USB polls keep a three-second retry. The five-second limit also applies
when the attachment watcher checks a manual Home request. With that change the first
manual status check succeeded 3.998 seconds after the result, including
the test's 400 ms pause. No extra write was issued.

The first 50 USB opens and 50 further status pairs completed, but a
follow-up check timed out. A repeat including the final check passed.
The maximum times in the repeat were 27.62 ms per authenticated open
and 13.39 ms per pair. One initial lost-AUTH trial returned an unexpected
command sequence. The exact order was not captured. Repeating with
command-name tracing recovered all three dropped AUTH responses in
3.05 to 3.063 s. Each used a fresh HELLO after CLOSE and one pair of
diagnostic reads. These checks do not reproduce the earlier Windows
device descriptor fault.

### Archive transfers with the corrected build

The same 66,092-byte, 2.064-second mono 16 kHz bench WAV was compared
in memory against the known SHA-256. USB remained connected for power
and diagnostic input. Bluetooth used the original pairing. The Wi-Fi
station MAC was checked before network requests.

| Link | Measurement |
| --- | --- |
| USB | 30 authenticated full reads matched, 1.758 to 1.781 s, median 1.768 s |
| BLE | Disconnected at 1,200 bytes, reauthenticated, checked 300 bytes of overlap and resumed. The reconstructed WAV matched about 85 s after the cut. |
| Wi-Fi | Closed the first GET after 2,048 bytes. Restarted from zero. All 30 full reads matched, including 29 repeats in 13.15 s. |

The deliberate socket close coincided with a NetworkClient error.
No storage error was reported. The settings endpoint returned HTTP 200
in 54.9 ms before the transfer loop and 35.4 ms afterwards. The current
archive root took 135.9 ms. The legacy root took 4.68 seconds.

Internal heap usage was 82% after BLE, 65% at both Wi-Fi samples and
52% back on Home. Free internal memory rose from 46,472 bytes after BLE
to 120,052 bytes on Home after Wi-Fi.

These archive reads did not create new recordings, run ASR, claim queue
items or contact a provider. They do not establish 30 unique automatic
deliveries per transport or a 72-hour soak. The PC test report covers
the separate 100-item synthetic run.

### Recovery and final checks

A controlled pause during a restart-safe operation triggered the
independent monitor after 90.6 s. Reset reason 2 was recorded and the
queues were ready at 73.1 s after boot. On that guarded boot the
simulated two-button hold entered Companion. Both releases were
observed before restart at approximately 17 s. Recovery reason 1 and
both ready queues were observed at 75.6 s after boot.

A further full USB read matched the same WAV. The final ten lost-AUTH
checks all recovered in 3.040 to 3.057 s with the same command order.
No application write was replayed. These trials used USB power and
simulated button levels. They do not exercise a physical cable fault.

The last check showed Home at 94% battery with the monitor active.
The 1,904 MiB card still reported 471 MiB used, 51 pending audio items
and eight pending deliveries. Bluetooth and Wi-Fi were enabled, Wi-Fi
remained preferred, the schedule was Before Sleep and the sleep limit
was 30 minutes. The checks covered counters and settings. No full card audit was run.

### Grey production Note (B128) on RC20, 23 December 2026

The installed Windows client reported 0.1.0+47473d7. The regular
2,801,056-byte RC20 application matched the image above. Full 8 MiB
readback confirmed that 5,587,552 bytes outside the application image
were unchanged. Two authenticated checks and the managed USB service
confirmed RC20, the card and the empty queues.

With USB disconnected and both radios enabled, the user recorded one
new sentence per priority. All three journal events for each recording
used the intended link. Elapsed time starts at intake acceptance.

| Link | WAV bytes | Duration | Accepted | Transcript saved | Delivered | Elapsed |
| --- | ---: | ---: | --- | --- | --- | ---: |
| Wi-Fi | 135,724 | 4.240 s | 01:12:38 | 01:13:20 | 01:13:31 | 53 s |
| BLE | 183,340 | 5.728 s | 01:16:15 | 01:16:46 | 01:16:51 | 36 s |

Both PCM checksums matched. The five words in each sentence matched,
including accents. The Bridge recorded two distinct confirmed task IDs
and one acknowledgement per recording. The Note reported zero pending
audio and deliveries. The original Wi-Fi preference was read back twice.
These trials used RC20 and do not count as RC21 acceptance.

## RC19 recovery and transport, 22 December 2026

### White development Note (16A8)

The grey production Note (B128) was excluded. No Windows application,
pairing record or service was replaced. The white Note was idle with
Developer mode enabled. It reported a 1,904 MiB card, 51 pending audio
items, eight pending deliveries and a 30-minute sleep limit.

Both images passed the embedded digest, version and partition checks.

| Image | Bytes | SHA-256 |
| --- | ---: | --- |
| stage3-rc19 | 2,800,736 | 428ce2ceffb3f5f3ac051eb1b230862d980f62f1803df3729ba42a557fc390bf |
| trial2-diag11 | 2,860,384 | a027fb8c0a83cd0eb0220ff1befa986c81e812d5672157798930e1cf89d5f341 |

The paired USB identity, ROM MAC, flash size, boot selection, partition
map and original RC18 application matched the baseline. A fresh full
flash backup was saved and reread before writing. Only trial2-diag11
was installed, at offset 0x10000. Full 8 MiB readback matched the
intended bytes, including all 5,528,224 bytes outside the new image.
The flash backup excludes the removable card.

First authenticated Home was sampled at 58.6 seconds with the queue
still loading. Both queues were ready at 73.8 seconds. The independent
monitor was running. Internal heap usage was 47%.

### Repeated Bluetooth to Wi-Fi transitions

USB stayed attached for button injection and tracing. HTTP traffic went
to the verified station MAC. GATT used the existing pairing. Audio was
compared in memory without playback, transcription or provider calls.

The first Wi-Fi session before BLE returned settings in 71 ms and the
current archive root in 110 ms. The legacy root exceeded the initial
four-second client limit. With a 12-second allowance the next six legacy
reads succeeded in 4.47 to 4.54 seconds. The current root always returned
HTTP 200. No SDMMC failure or archive 503 was observed.

The table lists internal heap percentages and free byte counts.
Cycles 1 through 4 ran without a reboot. In cycle 5 the first radio
used after watchdog recovery was BLE.

| Cycle | Free after BLE disconnect | Free before Wi-Fi starts | Wi-Fi used | Home used | Free on Home |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 42,704 | 120,904 | 65% | 52% | 120,864 |
| 2 | 42,532 | 120,848 | 65% | 52% | 120,800 |
| 3 | 42,620 | 120,896 | 65% | 52% | 120,848 |
| 4 | 42,608 | 120,872 | 65% | 52% | 120,824 |
| 5 | 47,284 | 125,476 | 65% | 52% | 120,872 |

The first handoff reclaimed 78,200 bytes before association. The RC18
sample at the same stage of the web request showed 97% usage and two
archive failures. In RC19 each of the five post-BLE trials returned
HTTP 200 for both roots and transferred the entire matching WAV. The
estimated peak was at most 86%. These runs bound short-run variation,
not lifetime memory growth.

### Interrupted recording transfers

- Wi-Fi completed six comparisons, including one before BLE. The client
  closed the first request at 2,048 bytes, requested the WAV again from
  zero and compared both the prefix and full SHA-256. An interrupted
  socket could log a write error at the deliberate close.
- BLE reinitialized after Wi-Fi. The client disconnected at 1,200 bytes,
  authenticated again, compared a 300-byte overlap and continued from
  offset 1,200. It reconstructed 66,092 bytes of mono 16 kHz PCM WAV
  lasting 2.064 seconds.
- A final full USB read after recovery matched the same digest. The
  interruption tests used the test client. They do not establish automatic
  resume by the installed Windows application.

### Triple press and USB recovery

Three injected REC taps triggered the manual request 17 ms after the
last release. The connecting frame completed 579 ms after the request.
An incomplete 3,520-byte Workspace upload was closed without a commit.
The client reopened the same generation, withheld an acknowledgement
at offset 192 and recovered by restarting the upload. The signed offline
receipt cleared the request without claiming work or confirming delivery.

One USB restore probe timed out. A retry succeeded and confirmed that
both radios, the original sleep setting and both queue counts matched.
After a subsequent boot, 25 authenticated opens and 25 further pairs of
status and diagnostic requests on one open link completed without error.
Maximum observed times were 27.34 ms and 13.28 ms, respectively.
Probes started before the Note finished booting could still time out.

### Emergency recovery on the device

The diagnostic USB client armed each trial and then closed its session.
The Note ran the restart logic locally, with USB power attached.

1. Simultaneous simulated presses entered Companion after three seconds.
   After 16 seconds of overlap and release, the Note reported software
   reset with recovery reason 1 (buttons). Queues were ready by 75.7 s.
2. A bounded diagnostic pause in a safe section stopped foreground
   progress without an active recording or storage write. The independent
   monitor restarted the Note after about 90.6 s. It reported reason 2
   (stalled) and both queues were ready by 73.9 s.
3. A second emergency gesture worked on the guarded boot following
   automatic recovery. Reason 1 and ready queues were observed by 74.5 s.
   Final checks reported Home, monitor active, original settings, 51
   pending audio items, eight pending deliveries and 93% battery.

Automatic recovery is limited to designated safe operations. An early
mount failure, a blocked write or loss of the scheduler can still prevent
recovery. No active recording was interrupted. The original Windows
descriptor failure and total loss of input were not reproduced.

### Physical emergency gesture on the white Note (16A8)

The operator confirmed that the Note restarted after both physical
buttons were released and returned to Home. The operator did not need
to remove the battery. The exact hold duration and USB connection
state were not recorded for this manual trial.

### Grey production Note (B128) on RC19

A later, separate RC19 deployment on 22 December used the regular
stage3-rc19 image listed above. The full 8 MiB readback matched.
All 5,587,872 bytes outside the new image were identical to the backup.

With USB disconnected, the physical triple press showed the updated
time. The log recorded a saved Home refresh over BLE. The authenticated
Bluetooth archive and Web Companion returned the same 16,428-byte
test WAV. The complete file hashes and PCM checks matched.

Two new recordings ran automatically with both radios enabled. Elapsed
times below start at durable intake acceptance, after audio transfer.

| Preferred and observed link | WAV bytes | Accepted | Transcript saved | Delivered | Elapsed |
| --- | ---: | --- | --- | --- | ---: |
| Wi-Fi | 137,260 | 20:25:19 | 20:25:47 | 20:25:58 | 39 s |
| Bluetooth | 213,036 | 20:57:29 | 20:58:00 | 20:58:05 | 36 s |

Both five-word transcripts matched. Each had one confirmed task receipt
and the Note acknowledged delivery. Neither queue had outstanding work.
Wi-Fi preference was restored and read back twice. These are RC19
results. They do not qualify RC20 or isolated Wi-Fi-only triple press.

## RC18 USB, Bluetooth and Wi-Fi, 22 December 2026

The white development Note (16A8) used its existing pairing and SD card.
The grey production Note (B128) was excluded. Both RC18 test images
report `2.0.0-stage3-trial2-diag10`. Use the image digest to distinguish them.

### First build

Application SHA-256

    72b7723e1c65c89eff1f271f0ed6424b0d20c379096e72d2f146ca7b94de86a6

The first 12 short sessions completed. Session 13 timed out waiting for
a diagnostic response at two seconds. With the normal six-second limit
a status response timed out on session 25 and arrived with CLOSE.

On one open port the fourth diagnostic report took 12,127 ms to reach
the host. The device timestamp advanced only 91 ms from the preceding
report. No bytes arrived before the host issued a separate status
request at 12,121 ms. The host then received the original 193-byte
response followed by the status response. This reproduces a delay
after report generation without identifying the exact driver layer.

### Revised build

Application SHA-256

    83322fd239962bd2c1566361c44c33ca699412821a08ad4859ea65d9882d59ef

The updater verified the paired device, its idle state, the ROM identity,
the previous image, the partition map and the full 8 MiB backup. After
the application-only update the complete readback matched the new image
and all 5,518,736 bytes outside it matched the backup. The SD card was
not part of this flash backup.

Two early HELLO attempts timed out during startup. The first successful
authenticated sample was at 57.58 s uptime. The queue first reported
ready at 74.05 s. The selected settings and counts matched the previous
boot, including 51 pending audio items and eight pending deliveries.

| USB check after queue readiness | Result |
| --- | --- |
| 192-byte diagnostic line | 30 of 30 new sessions |
| 193-byte diagnostic line, one open port | 160 of 160, median 2.66 ms, maximum 3.71 ms |
| 193-byte diagnostic line, reopen each time | 60 of 60 sessions, maximum diagnostic latency 9.11 ms |
| Full settings reads | 12 of 12, maximum 19.06 ms |

Lengths include the leading and terminating newlines, excluding the
additional empty line. Each of the 90 new sessions sent one HELLO,
one AUTH, one status request, one diagnostic request and one CLOSE.
The host did not need a follow-up command to release a reply.

Home was idle. Signed Workspace verification and WORK4 owner and
intake negotiation succeeded. The delivery journal was empty. There
was no pending Workspace generation and no cached weather block, so
these trials did not exercise a live WORKSPACE-PUT or weather download.

### Wi-Fi Companion

Two diagnostic button sequences joined the saved network in station
mode, brought up HTTP and returned to Home. The first immediate host
lookup failed. On the second run the direct mDNS query found no address.
Windows then resolved the local name. The host verified the station MAC
and retrieved the settings HTML with HTTP 200 without logging in.
Both exits showed Wi-Fi off, the web server stopped and unchanged counts.
This verifies Companion access with USB attached. Wi-Fi Bridge sync
and independent wireless failover remain open.

### Bluetooth without USB

After cable removal, the white Note opened its Bluetooth settings window.
The isolated RC18 Bridge test client used the existing pairing. It checked
that the device was absent from USB before and after each exchange.

- All seven BLE connections succeeded, including five successive reconnects.
  The watcher reported no errors. No new pairing was created.
- All seven health responses reported the expected diagnostic firmware,
  51 pending audio items and eight pending deliveries.
- The client verified 26 signed Workspace responses. The first six
  connections used one request each. On the seventh, 20 consecutive
  requests took a median of 57.2 ms and a maximum of 237.9 ms per response.
  These timings exclude scanning and establishing the BLE connection.

No Workspace generation was pending during these connection checks.
The client did not claim work. Recorder uploads, destination receipts
and recovery during delivery are separate from archive reads.

### Real audio transfer and recovery

A test client used the existing pairing and selected one short WAV from
the white Note's archive. The file stayed in memory. The test did not
play or transcribe it, claim work or submit anything to a provider.

The first BLE attempt ended with a Windows GATT cancellation before
the planned interruption. Its cause is unknown. A new run found the
same file size. The client disconnected its GATT connection after
1,200 bytes, authenticated again and compared the last 300 bytes
before continuing from offset 1,200. The assembled WAV contained
66,092 bytes of mono 16 kHz, 16-bit PCM including its 44-byte header.
Duration was 2.064 seconds. The rest of the download took about
90 seconds through the 300-byte Settings archive interface.
The test client managed the resume. This does not establish automatic
resume in the installed application or recorder sync throughput.

On Wi-Fi with USB absent the host checked the station MAC and requested
the same recording ID. Both `/wav` and `/audio` returned HTTP 404 with
the file-not-found response. The month listing timed out before the
HTTP response headers, then the settings endpoint timed out. The user
reported an early exit from Companion. The 404 responses show that the
web server was still serving requests at those instants.

The 70 related PC tests for archive access, Bluetooth, Workspace and
recorder recovery passed using synthetic fixtures.

### Companion follow-up

Both audio URLs call `sendFileByNum` in `network.cpp`. Its file-not-found
reply covers an invalid recording sequence, a trashed item, failure to
open the SD file or a directory in place of a file. The BLE path uses
the same monthly naming logic through the POSIX mount. The selected ID
fits a signed 32-bit integer and has a nonzero sequence. A 404 alone
does not identify the failing branch.

The installed Arduino ESP32 3.2.0 WebServer appends handlers on each
`on` call and retains them through `stop` and `begin`. In this build
`setupTransferServer` guards the middleware registration but adds
the archive and audio routes again on each Companion entry. There is
no measurement yet linking these duplicate handlers to the early exit.

At 10:23:45 local time Windows reported a descriptor request failure
(code 43) at the same port and hub as the previous white Note. The
failed enumeration did not yield a verified device identity or a COM
port. This failure precedes HELLO and AUTH.

A separate PC-only rehearsal interrupted a 4,096-byte Workspace upload
after 3,520 bytes and closed the session without a commit. On the next
upload the test client withheld the acknowledgement at offset 192.
The Bridge restarted at zero and verified the signed offline response.
This test used a simulated serial peer and no provider data.

After the cable change a second Windows check at 10:40 still showed
the failed device with its original arrival time. There was no later USB
arrival for the white Note or new serial port. This does not distinguish
a power-only connection, a cable fault and a stalled USB controller.

### Gesture checks without a device

The ESP32-S3 compiler passed the existing button and Companion control
assertions. A separate compile-time check exercised the firmware's
`ButtonGesture` with 144 combinations. Each case used three equal presses
and two equal gaps. The start times were 500 ms and UINT32_MAX minus
79 ms to cover rollover.

- Press lengths in ms were 13, 14, 15, 70, 165, 270, 319, 320 and 321.
- Release gaps in ms were 13, 14, 35, 85, 200, 359, 360 and 361.

The 70 ms presses with 85 ms gaps produced one Triple action. A 13 ms
gap falls below the 14 ms debounce threshold. The initial test expected
no early action in six cases with that gap. The handler correctly
combined those presses into a Hold at or beyond 320 ms. The corrected
expectations passed without firmware changes. These checks cover the
gesture parser only. Physical switch contact, Home routing and sync
completion need independent checks.

### Wi-Fi and USB follow-up with the cable reported connected

At 10:43 the operator reported opening Bluetooth. Windows received
other BLE advertisements but the Kubo Note service did not appear during
two 20 s and 25 s samples. The production Bridge registry still excluded
the white device. No pairing or driver changes were made.

The host matched the station MAC to 16A8 before each HTTP test. USB
was still absent from the serial inventory. At 10:46 the station
accepted TCP connections. These were separate requests with connection
close. Times are local. Only the BLE test recording was requested.

| Time | GET | Observed result |
| --- | --- | --- |
| 10:46:42 | `/` | HTTP 303 to `/settings` |
| 10:47:08 | `/wav` | HTTP 404, file not found, 0.19 s |
| 10:47:22 and 10:47:29 | Selected month, current and legacy | Both HTTP 404 |
| 10:47:51 | `/archive` | HTTP 404, month unavailable, 1.46 s |
| 10:47:58 | `/archive?legacy=1` | HTTP 404, month unavailable, 0.64 s |
| 10:49:10 | `/settings` | TCP connected in 30 ms, no HTTP headers within 12 s |
| 10:49:28 | `/api/note-settings` | TCP connected in 48 ms, no HTTP headers within 32 s |
| 10:50:05 | `/` | HTTP 303, headers after 151 ms |

In the current firmware, the two root responses identify the failed
`opendir` branch in `handleRecorderArchive`. The paths are
`/sdcard/recordings` and `/sdcard/notes`. Normal startup checks or
creates both. A single incorrect WAV number cannot explain either
root failure. The HTTP responses do not report errno. They establish
neither data loss nor the reason for the failure. The static settings
page comes from flash. Its timeout remains a separate observation.

These active requests refresh the Companion inactivity timer. The
results cannot establish how long the screen stays open unaided.

A later passive check requested `/api/note-settings/status` three
times at 30 s intervals from 10:51:29 to 10:52:30. Without a Settings
page session the expected response is HTTP 403 with `connected` false.
All three replied as expected in 299, 515 and 413 ms. This route
bypasses the activity reset in the HTTP middleware. A fourth probe
at 10:57:29 returned the same expected result in 487 ms. USB was
still absent, and a 370 s BLE listener saw no Kubo Note advertisements.
Small replies were available at four points over six minutes. This does not show
what the panel displayed, how often the Note rebooted or whether a
larger response would complete.

### Restart verification on the installed diagnostic image

The current manual restart protocol requires a device prompt and the lower
button within 30 seconds of its presentation. Diagnostic input requires
paired USB and rejects an outstanding restart prompt.

The operator reported confirming a restart. From 11:11 to 11:26 and
again from 11:26 to 11:39 the test client waited for a verified USB
port or paired Bluetooth settings advertisement. Neither became available.
The client sent no restart command. The waiting process was stopped to
prevent a delayed prompt. At 11:38 the Windows USB error still carried
the original 10:23:45 arrival timestamp. There was no new boot trace.

Between 11:10 and 11:41 the host used only passive Wi-Fi status checks.
The verified station still answered at 11:41:32. Operator input could
have refreshed the idle timer. This is not a controlled sleep test.
At 11:41:45 the WAV returned HTTP 404. Four seconds later the current
archive root returned HTTP 404 with the directory-open error. The
settings request timed out. A successful restart and SD recovery
remain unverified. No new firmware was installed during this check.

### Recovery and radio order, white 16A8, revised diag10

At 12:54:31 Windows again reported a descriptor failure at the previous
USB location. No serial identity was available for that event. After
the operator reseated the battery, COM25 returned at 16:21:40. The
device reported a power-on reset. Home was visible to diagnostics at
64.8 s with the queue still loading. The queue was ready by 78.7 s.

A read-only comparison of all 65,536 bytes of the core dump partition
with the morning backup found the same older record. No new crash was
persisted. An unresponsive task or a loss of power can leave no new dump.

#### Recording and interruption checks

The USB cable remained attached for control and diagnostics. The test
client verified the station MAC and fetched audio directly over Wi-Fi.

- Before starting BLE, the first Companion session timed out on
  settings and audio. On the next two sessions the client closed the
  connection after 2,048 bytes and requested the WAV again from zero.
  Both complete transfers matched the same 66,092-byte BLE and USB
  recording by SHA-256. Both archive roots returned HTTP 200.
- The diagnostic input on the device generated three upper button
  presses. The firmware reported gesture 3 and sync request 3 together,
  16 ms after the last release. The connecting frame completed 579 ms
  after the request. This checks device routing, not physical contacts.
- The USB test closed a partial Workspace transfer without a commit.
  It reopened the same generation, then withheld one acknowledgement at
  offset 192. The sender retried from zero. The Note accepted a signed
  offline result and cleared the pending request. It did not report
  success. The original radio settings and 30-minute sleep limit were
  restored. No production job was claimed.

These retries were driven by the test client. Automatic application
recovery and cable-free Wi-Fi transfer remain unverified.

#### Internal memory pressure

Values are rounded percentages of internal 8-bit heap in use.
The firmware estimates the peak from separate region low-water marks.
A peak of 100% alone does not establish a failed allocation.

| Sequence on the same image | Current | Peak | Result |
| --- | ---: | ---: | --- |
| Clean Home | 46% | 59% | Queues ready |
| Wi-Fi before BLE, third session | 62% | 65% | Settings, archive and WAV available |
| Home before starting BLE | 50% | 65% | Idle |
| Existing BLE pairing, read WAV header | 85% | 86% | Header valid |
| Home after BLE disconnect | 84% | 86% | Memory still occupied |
| Wi-Fi after BLE | 97% | 97% | Settings 200, both archive roots 404, two SDMMC failures |
| Home after another Wi-Fi attempt | 85% | 100% | Station identity could not be verified in time |
| USB reboot, BLE first, then disconnect | 80% | 83% | Header valid |
| Home after the next Wi-Fi attempt | 82% | 98% | Settings and both archive requests timed out |
| Final USB reboot | 46% | 59% | Idle, queues ready, WAV verified |

PSRAM usage stayed at 13-14%. After the 404 responses and again after
the timeouts, USB could read the entire matching WAV before a reboot.
The 404 branch covers a failed directory open. The SDMMC error number
was not captured. The BLE stack remains initialized after disconnect.
Repeated HTTP route registration is another source of memory use.

Treat internal memory pressure as a leading explanation for the archive
failures. The first Wi-Fi timeout before BLE needs separate investigation.
Neither complete loss of input nor Windows code 43 was reproduced here.
Capture SD error codes, errno and the largest free internal and DMA blocks
around each transition before assigning a single cause.

#### Recovery boundary

Three service resets via USB Serial/JTAG returned reset reason 11
(ESP_RST_USB) without flashing. Each required the identified, idle
development device and a working port. The final boot reported ready
at 74 s, with 51 pending audio items and 8 pending deliveries. The same
WAV passed a final USB comparison. No further USB work is pending.

This does not establish recovery through a failed USB descriptor.
A future recovery mechanism should monitor application progress during
startup and operation, protect active recording and storage writes, and
avoid a reboot loop. A two-button recovery gesture should wait for BOOT
to be released before resetting. Neither feature was added in this trial.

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
