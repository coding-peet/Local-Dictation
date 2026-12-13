# TypeWhisper compatibility gateway

Deployed on this Windows PC on 2026-12-13. The existing Startup shortcut
calls C:\AI\PalaNote-ASR\Start-Dictation.ps1. Its Start-Server.ps1 uses
the canonical checkout and the Local Dictation server environment.
Keep server/typewhisper_gateway.py available in the checkout.
The login script skips the optional TypeWhisper client if its package is absent.
Do not start a development instance on the production port.

## Ownership

Local Dictation on 127.0.0.1 port 48125 owns the ASR engine, CPU cache,
GPU lifecycle and transcription admission. It also serves speech synthesis.
The gateway only implements the old native loopback batch interface.
It never imports a running engine or falls back to local inference.

The gateway accepts the original two model IDs and aliases, sk/en/auto
and the existing JSON, verbose JSON and text response formats. It forwards
only reconstructed transcription fields. It ignores client credentials.
It rejects browser origins and exposes no synthesis or key management route.
As with the former batch service, local native clients are trusted on this port.

The gateway checks the connected Windows TCP peer, user and Python entry point.
The expected command uses python.exe -B and the absolute repository api_main.py.
A different launch layout must be reviewed before changing this check.

## Tests

Run from the canonical checkout with the server environment and a private
temporary folder allocated using Get-BuildRunPath.

    py -B -m unittest discover -s server -p test_typewhisper_gateway.py

Tests use ephemeral ports, synthetic keys and a simulated backend.
A live check should use synthetic speech and a separate candidate listener.
Leave the production listener in place during tests.

## Handover and rollback procedure

1. Confirm neither client is recording and both services are idle. Preserve
   the existing login shortcut, launcher, stop script and registry for rollback.
2. Provision a separate random typewhisper.key in the owner-private api-keys
   directory. Add its SHA-256 digest with only the transcription grant to
   registry.json atomically. Preserve every other entry and its permissions.
   Never substitute the desktop or Bridge credential in production.
3. Switch the legacy launcher and stop identity check together. Keep the
   TypeWhisper readiness check and normal app startup. Use the existing
   server environment with psutil and the canonical repository script.

       py -B server/typewhisper_gateway.py --port 8123 --manage-backend

4. The supervisor starts Start-CandidateServer.ps1 after a refused connection.
   A busy, preparing, timed-out or unrecognized listener is left alone.
   The API binds before initializing weights. A lost upload is never replayed.
   Restart the gateway itself through its launcher if it exits.
5. Verify an actual login, simultaneous starts, desktop and TypeWhisper audio,
   both model profiles, Bridge, synthesis, revocation and idle memory.
   Check the reported backend_pid against the session API process_id.
   The gateway PID is distinct from the inference PID and the py launcher.
6. For rollback, wait for idle, stop only the identified gateway, restore
   the original startup and stop paths, revoke only the new grant and start
   the original batch service. Verify both interfaces again.

## Isolated tests before deployment

The synthetic Slovak WAV round trip used a caller-restricted temporary
listener and the installed desktop client's authorization in the test harness.
The dedicated transcription grant and revocation were tested separately
with an isolated registry, empty model directories and a disposable API.
The supervisor recovered after loss of the disposable API process.
These isolated tests preceded the production handover.

## Deployment verification on 2026-12-13

The original launch and stop scripts were backed up locally. The previous
registry remains in the private api-keys directory. Preserve later grants
on rollback. Both existing grants were checked against the prior registry.

The installed 8123 listener transcribed the same synthetic WAV before and
after handover. The text matched. Both existing application keys transcribed
it directly on 48125. Speech synthesis returned WAV audio. The gateway key
was denied speech and model listing. Re-running the login script reused
the gateway. The TypeWhisper package was absent. An actual Windows login
and physical Note recording were not tested.

Combined private working set and private bytes of the two listener processes
after 30 seconds idle, in MiB

    Before    7132.6    13882.3
    After     3612.0     7074.0

This is a warm comparison. Windows can trim resident pages during longer idle
periods. The old process used only 150.5 MiB of private RAM before the test.