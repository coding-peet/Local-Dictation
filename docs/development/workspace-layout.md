# Workspace layout

## Locations on this PC

~~~text
D:\Git\Local-Dictation\
  repo\                        Single working checkout; ordinary Git branches
  app\                         Published Windows executable and dependencies
  bridge-dependencies\         Live Python dependencies for the managed Bridge
  build\                       Compatibility junction to legacy-build
  backups\                     Compatibility junction to recovery
  archive\                     Compatibility junction to archive

D:\AI\
  build\Local-Dictation\       Isolated Windows build and test runs
  build\Kubo-Note\             Isolated firmware build and host test runs
  LocalDictation\              Private client data, logs, models, and keys
  PalaBridge\                  PlatformIO, Android SDK, and Gradle
  PalaNote-ASR\models\         Shared offline models
  Codex\Cache\Local-Dictation\NuGet\    Protected shared package cache
  Codex\Backups\Pala Note\
    legacy-build\              Mixed historical builds, credentials and evidence
    recovery\                  Application rollback and original device backups
    archive\                   Historical source, downloads and print diagnostics
  Codex\Workspaces\Pala Note\  Local project work by date and task
  Codex\Tests\Pala Note\       Reusable test generators and manifests

D:\Optotune_Peter\AI\Codex\Projects\Pala Note\
  README.md                    Index of reviewed OneDrive project notes

C:\AI\
  build\
    Local-Dictation\            Existing Python candidate environment
  PalaNote-ASR\                 Existing deployed backend
    .venv\
    models\                     Junction to D:\AI\PalaNote-ASR\models
    logs\
~~~

The source checkout and installed application are separate sibling trees.
The current user's LOCAL_DICTATION_HOME points to D:\AI\LocalDictation.
The original project and data paths on C: are junctions for older launchers.
The PalaBridge profile stays under LocalAppData; only the three tool folders
listed above are redirected through junctions.
Do not launch a development binary accidentally in place of the installed
client. Build/publish scripts must use explicit output paths.

The native executable has run from the app directory. Later review fixes are
published separately as candidates until a controlled update. The latest review's
native delivery probe was interrupted; full application acceptance remains
separate from compilation and synthetic tests. See README.md for current status.

Source and generated application files can be restored from a fresh checkout;
see [rebuild and recovery](rebuild-and-recovery.md). External models and private
runtime data require their own preservation and are not restored by Git.


## Canonical source

Edit application code, tests, documentation, prototypes, and packaging
scripts only in D:\Git\Local-Dictation\repo. Run tests, builds, commits, and
pushes from that folder. Use ordinary Git branches; do not add worktrees.
The former .worktrees/native-windows folder is retained detached as a
preservation copy, not an active development location. Do not remove it while
a candidate service still depends on its source.

The Python files under server were imported from the working batch backend.
The deployed copy under C:\AI\PalaNote-ASR remains in place so existing
dictation continues working. Future deployment will copy reviewed source
from this repository into that runtime.

Do not move model weights, the Python environment, caches, recordings, or
operational logs into Git. Development candidates must reuse the existing
model files through an explicit model-root configuration rather than
duplicating them.


## Build and publish

Run the project scripts from the checkout. The defaults allocate distinct
run paths. For an isolated direct SDK test, use the same path allocator.

~~~powershell
. .\scripts\BuildStorage.ps1
$run = Get-BuildRunPath -Project Local-Dictation
& 'D:\AI\tools\dotnet-10.0.403\dotnet.exe' test tests\LocalDictation.Core.Tests --artifacts-path "$run\dotnet"
~~~

The allocator checks the project directory before each managed run.
At 1 GiB warn, at 2 GiB pause new optional runs for Peter's decision.
Warn below 100 GiB free on C:. These are preflight thresholds, not disk
quotas. They never affect recording, data saving or running services.
Old mixed directories and shared dependencies are inventoried separately.
Explicit paths and direct IDE builds require the same check by the operator.
Bare MSBuild uses a shared manual directory on this PC. Use the wrapper
or a fresh --artifacts-path for isolated runs.

Build.ps1 reuses the configured NUGET_PACKAGES or the existing cache at
D:\AI\Codex\Cache\Local-Dictation\NuGet. The earlier location below
build\windows\dotnet-home\.nuget\packages is a compatibility junction.
Keep the original recovery manifest intact. The current paths are in
recovery\storage-review-20261212\nuget-restore-current.csv.
Keep the protected access rules on both the cache and the recovery tree.
Do not enumerate junction targets as additional cleanup candidates.
Deploy to D:\Git\Local-Dictation\app only after separate authorization.

Use the dated folder in the local workspace for scripts, draft patches and
private test evidence. Put reviewed project notes in the OneDrive project
folder. Keep live profiles, API keys, raw logs, backups and generated builds
out of OneDrive. Existing archived paths are retained for earlier scripts.
Do not use the build junction for new work.

### Review after each run

Windowless UI checks allocate unique synthetic stores and remove them on
success. Reports and screenshots remain available. On a failed check,
preserve the failed run for diagnosis. The native long recording and
archive settings tests retire their two large generated WAV samples on
success. Keep SD test generators and manifests even after fixture cleanup.

- After verification remove only reproducible intermediates owned by that
  run. Keep candidates needed for deployment. On failure retain up to three
  diagnostic bundles per project for at most 14 days. Review at handoff
  and before the next build. Do not apply age rules to unclassified files.
- Keep unique evidence separately. Never follow links during cleanup.
  Exclude recordings, history, reviews, transcripts, profiles, credentials,
  models, environments, source, device dumps, unclear files and all live
  dependencies. Protect C:\AI\build\Local-Dictation\server-env at any age.
- Before first cleanup, list exact paths, expected savings, exclusions and
  restoration steps. Obtain Peter's approval. Recheck hashes, file identity
  and active use before removing anything. No scheduled deletion.
- Before deployment keep the known-good version and one earlier verified
  recovery point per project outside build and OneDrive. Verify checksums
  and a test restore before retiring older copies. Preserve independent
  recovery paths and avoid redundant model, tool and installer copies.
  A second local SSD does not protect against loss of the PC.

Keep settings and pending reviews in the data tree, so replacing application
files does not overwrite user data. A future update must preserve data and
must not replace a running executable without a controlled handover.


## Retention policy

Application history is separate from build retention. Audio expiry defaults
to seven days and is configurable. Pending Review has its own recovery store.

- Successful ordinary dictation remains in its destination application.
- Pending Review text survives a client restart until explicitly dismissed.
- Copying a Review item does not automatically delete it.
- Live audio uses bounded rolling RAM when no later pass needs the beginning.
- An after-recording primary or an enabled verification pass needs complete
  audio in bounded RAM until the last required pass finishes.
- History saves transcripts and original WAV recordings protected for the current
  Windows user. Audio expiry preserves text until explicit deletion.
- History offers playback, text copy, Review, explicit WAV export, and deletion.
- Exported WAV files are ordinary files in the destination chosen by the user.
- Operational logs do not contain transcript text or audio by default.

The native client protects pending Review and history with current-user DPAPI.
The browser concept remains a design artifact and writes no real user data.


## Existing deployment

The existing endpoint is http://127.0.0.1:8123.
The native client session API is separate at http://127.0.0.1:48125.

Repository initialization does not change its model IDs, weights, startup
shortcut, process, or TypeWhisper profiles. Test new server behavior on an
isolated loopback listener before promoting it.
