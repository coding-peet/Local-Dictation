# Fresh checkout, rebuild, and agent recovery

## What Git restores

A checkout restores application/server source, tests, scripts, icon assets,
offline Help, product requirements, and agent instructions. It must not depend
on an old chat, untracked file, generated EXE, or the original worktree path.

This is source reproducibility with documented dependencies, not a promise of
byte-identical builds across different SDK/package versions or machines.
The verified development SDK is .NET 10.0.403 on Windows x64.

Git does not restore model weights, Python environments, SDK installations,
settings, recordings, pending reviews, or operational logs. Preserve these
separately. Current-user DPAPI files require the original Windows user/key
context; copying them to another account is not a supported recovery procedure.

## 1. Preserve work before removing a checkout

Commit and push intended changes first. Confirm the remote branch and commit,
and separately back up private data that matters. Never delete a dirty checkout
or assume files under .worktrees have their own independent Git database.

The current implementation branch is `feature/native-windows`. A default clone
of main does not select that branch automatically. Until integration into main,
clone or check out this branch explicitly.

Stop any candidate service that imports code from the checkout before removing
or moving that checkout. The verified stop script refuses busy candidates and
the production port:

~~~powershell
.\scripts\Stop-CandidateServer.ps1 -Port 48125
~~~

This stops only the identified idle candidate. It does not delete source,
recordings, models, environments, or the separate production API on 8123.
An ordinary source cleanup must not stop that production API.

## 2. Recover the canonical checkout

On this PC, continue all development in D:\Git\Local-Dictation\repo with
ordinary branches. Do not create additional worktrees. If that folder already
exists, inspect its branch and changes and continue there; do not clone over it,
delete it, or replace its work. The detached former worktree is a preservation
copy and may still be needed by a running candidate service.

Only when the canonical source folder is absent, use these commands to restore
it. They create source files; they do not alter the installed app or runtime data:

~~~powershell
git clone --branch feature/native-windows --single-branch https://github.com/coding-peet/Local-Dictation.git D:\Git\Local-Dictation\repo
Set-Location D:\Git\Local-Dictation\repo
git status --short --branch
git rev-parse HEAD
~~~

If Git requests authentication, use the normal configured credential helper.
Do not paste credentials into project files, agent prompts, or command examples.

## Local project folders

Use D:\Git\Local-Dictation as the project root on this PC. Keep source and
runnable output in sibling folders.

| Folder | Contents |
| --- | --- |
| repo | Source, tests and documentation |
| app | Installed Local Dictation application |
| candidate-* | Separate Windows or firmware candidates and their build records |
| bridge-dependencies | Runtime dependencies for the installed Bridge |
| build | Junction to protected historical output in D:\AI\Codex\Backups\Pala Note\legacy-build |
| backups | Junction to the recovery folder under the same protected root |
| archive | Junction to the historical archive under that root |

The [workspace layout](workspace-layout.md) lists the current cache, shared
documents and local work locations. Keep historical links for old receipts.
Use D:\AI\build for new runs.

Before cleanup, check that a retained candidate or rollback copy is complete.
Keep the installed client and verified rollback material. Project data,
service runtimes, and the paired device flash backups have their own existing
locations and should be left with their owning application.

## 3. Build and test without the old output

Install/provide a .NET 10 SDK on Windows x64. An installed SDK path can be found
with `Get-Command dotnet`. On the configured PC use the existing portable SDK:

~~~powershell
.\scripts\Build.ps1 -DotnetPath D:\AI\tools\dotnet-10.0.403\dotnet.exe
~~~

The command restores NuGet packages as needed, runs Core tests, and publishes
Release output into the separate app folder. It can use already cached packages;
otherwise configured package feeds must be reachable. It does not start the
client/API, capture audio, or replace the existing installed application.

Each default run uses D:\AI\build\Local-Dictation\<run>\client-candidate
for the published client. See [workspace layout](workspace-layout.md) for
cache locations, budgets and recovery. Deployment is a separate step.
Both build and publish output must be separate from the installed app, checkout,
configured-PC data/backend locations, and running client directories. Junction
and symbolic-link aliases are rejected. Client paths are checked before tests
and again before publish; an inspection failure stops the build. Do not launch
a client from the output while building. The script never terminates a process.

Build.ps1 runs Core tests and publish only. It does not run backend, detached WPF
or deployment tests. Build-script and historical MSI contract tests run separately:

~~~powershell
py -B -m unittest discover -s tests/deployment -p 'test_*.py' -v
~~~

These use temporary fixtures and never install/launch the client or contact APIs.
The [MSI pilot](msi-pilot.md) is obsolete for the current Material Design client;
its contract tests are not current-installer acceptance. Use the complete publish
folder for controlled client deployment until packaging is qualified again.

Keep every published file together. `LocalDictation.exe` requires its adjacent
assemblies/runtime configuration and the .NET 10 Windows Desktop runtime.
`Help.html` is included. No prebuilt executable or installer is required as input.

The client can start a missing session API using the existing candidate environment.
The development Start local service action resolves the checkout that built
that EXE. Rebuilding from the new checkout records the new location; it does not
depend on a linked worktree called native-windows. If that source is later removed,
restore the canonical checkout and rebuild or start the API explicitly from
that restored canonical source. A running API is a separate
prerequisite, not part of the client EXE.

## 4. Reuse the existing local API environment

On this PC the candidate environment is outside Git:

~~~powershell
$env:VIRTUAL_ENV = 'C:\AI\build\Local-Dictation\server-env'
py -B -m unittest discover -s server -p 'test_*.py' -v
~~~

`VIRTUAL_ENV` selects the existing environment for the Windows `py` launcher.
These tests use synthetic inputs/lightweight engines, not GPU model inference.
The deployed batch environment alone lacks some session API dependencies.

If the candidate environment is missing but the shared ASR environment still
exists, review and run:

~~~powershell
.\scripts\Setup-CandidateServer.ps1
~~~

This creates/prepares the candidate environment, references the existing shared
ASR packages, and installs pinned API dependencies into the candidate only.
It requires the same Python ABI as the shared environment. It is not an export
of the environment for an unrelated PC.

For another PC, prepare a compatible Python/CUDA environment from
`server/requirements-lock.txt` plus `server/requirements-api.txt`; see
[native development](native-windows.md) and [backend setup](../../server/README.md).
Provide the original model files and manifests separately. Package locks do not
install GPU drivers or download model weights.

### Start the first speech API candidate

Use a free loopback port and a separate data root. This command starts the
candidate, creates its private key files on first use, and reads the paths to
the installed Lili voice from the existing Bridge speech profile.

~~~powershell
$candidate = 'D:\Git\Local-Dictation\build\local-speech-candidate-20261122'
New-Item -ItemType Directory -Path $candidate -Force | Out-Null
.\scripts\Start-CandidateServer.ps1 `
    -Port 48126 `
    -DataRoot (Join-Path $candidate 'server-data') `
    -ApplicationKeyDirectory (Join-Path $candidate 'app-keys') `
    -PiperProfile (Join-Path $env:LOCALAPPDATA 'PalaBridge\speech-voice.json')
~~~

The Local Dictation key grants speech, transcription and model management
to the native client. The Bridge key initially grants transcription. To enable a selected Note
speech model, the operator can add speech to this key in its existing private
registry. From the checkout, run the following only for the intended installation.

~~~powershell
py -B server/provision_candidate_keys.py D:\AI\LocalDictation\api-keys --enable-bridge-speech
~~~

This updates the registered Bridge permission without rotating credentials.
The API checks the registry on each request. Both keys bind
to the configured loopback endpoint. Supply the path to the corresponding
private file through the client process environment.

| Client | Endpoint variable | Key file variable | File name |
| --- | --- | --- | --- |
| Native Local Dictation | `LOCAL_DICTATION_API_KEY_ENDPOINT` | `LOCAL_DICTATION_API_KEY_FILE` | `local-dictation.key` |
| Pala Bridge | `PALA_BRIDGE_LOCAL_API_ENDPOINT` | `PALA_BRIDGE_LOCAL_API_KEY_FILE` | `bridge.key` |

For the native client, set `Endpoint` in its isolated settings to the same
address and set `LOCAL_DICTATION_HOME` to the isolated client profile before
launching the candidate EXE. Set the Bridge variables in the process that
runs the candidate Bridge worker. The Windows user who provisions a key
owns its private file. The service authorizes requests using the digests in
`app-keys\registry.json`.

`GET /health` reports candidate readiness. The speech endpoint is
For Read aloud Auto, the current API environment includes the pinned
`py3langid` dependency from `server/requirements-api.txt`. The desktop client
resolves the language through the speech-scoped, loopback-only
`POST /v1/audio/speech/language` endpoint before it requests audio. Language
detection runs locally and keeps the chosen speech model.

`POST /v1/audio/speech` with a Bearer key that has the speech permission and
a JSON body such as `{"input":"Toto je skúška syntézy hlasu."}`. It returns
24 kHz PCM WAV with `X-Speech-Backend: cpu`. This candidate accepts up to 500
characters per Slovak Lili request. The first-release plan tracks chapter
playback, the API settings page and additional voices as later tasks.

The installed Windows client and managed Bridge use separate keys in
D:\AI\LocalDictation\api-keys for the default loopback address.
Keep the directory private to the Windows user. The client starts the keyed
API with the existing Piper Lili profile when it finds this directory in the
standard installation. Candidate profiles can still supply explicit keys.

Start from the new checkout when its source should own the candidate:

~~~powershell
.\scripts\Start-CandidateServer.ps1
Invoke-RestMethod http://127.0.0.1:48125/health
~~~

Do not start a second listener on an occupied port. The client and launcher
inspect the OS TCP listener table without opening probe connections. An existing
listener is preserved even if its backlog or preparation would make a connection
time out. An enumeration error stops the launch; it is not evidence of a free
port. Repeated client launch requests retain the two-minute preparation guard.

Wait for `ready=true`. Do not run inference concurrently with the production
service on the same GPU.

## 5. Continue with a new agent

Open D:\Git\Local-Dictation\repo as the agent's workspace. Give it the task, then
ask it to read `AGENTS.md` and `docs/PRODUCT_REQUIREMENTS.md`. It should inspect
the branch, current changes, and validation status before editing.

The current requirements and Help take precedence over older design proposals.
`docs/superpowers` preserves decision history and prior plans. Temporary files
in a previous chat's workspace are not inputs to the build or future work.

Update the product requirements whenever a user changes behavior. Update Help
for changes visible to a user. Keep implementation commands and recovery details
here; keep agent workflow/safety constraints in AGENTS.md.

## 6. Validate an update before replacing the installed client

1. Build to a candidate folder and run the relevant tests.
2. Keep automated policy/controller results distinct from microphone and native
   destination acceptance. Diagnostic instructions are in `diagnostics/*/README.md`.
3. Finish active dictation and exit the installed client normally so it can save.
4. Verify the client process ended, back up its complete payload, then replace
   the app folder files. Preserve external settings/history/models and API processes.
5. Launch normally for shortcut testing. Use Help or F1 in the main window to
   verify the offline guide.

Outlook and Codex-field insertion are Peter's manual acceptance tests. The
delivery incident update passed all 15 controlled native delivery checks;
passing synthetic fields is not a substitute for a particular application's
acceptance. See native-acceptance-20261113.md for the prepared-Review Outlook
check and its limits.

When testing a failed native destination, optionally launch the client with
LOCAL_DICTATION_DELIVERY_DIAGNOSTICS=1 in its process environment. This enables
bounded local delivery-metadata.jsonl under the client logs directory. It records
provider identifiers, phases, counts, timing and confirmation flags, with no
transcript, audio, clipboard values, UI names or document paths. Leave it unset
for normal operation. Do not substitute a custom external-window inspection tool
when application-control permission is missing.

Current clipboard-return builds restore the user's clipboard after every attempt,
regardless of insertion confirmation. Unconfirmed text stays in the banner with
Insert. Actual Windows restoration failures retry automatically, without a
recovery dialog. Never overwrite loaded assemblies; use normal tray Exit first.

For an older client that still reports clipboard recovery pending, open Resolve clipboard
recovery from the banner, Settings or tray. Inspect the destination and stop any
delayed paste, tick the inspection checkbox, then restore before updating or
stopping that process. Its previous clipboard backup lives only in memory;
force termination cannot preserve it.

The older DeliveryProbe and CompactFlowProbe recovery assertions describe the
previous manual-recovery policy. They are historical, not current clipboard-return
acceptance. Use VerificationBannerRender for quiet controller/lifetime checks;
native Outlook/Codex insertion and clipboard-format preservation still need a
separately authorized manual acceptance test. Do not launch the Defender-blocked
DeliveryProbe executable or work around its block.

The settings/output update adds same-window settings search, contextual help
and independent After recording and Verify after recording choices. Old settings
without AfterRecording retain InsertDirectly. PreviewFirst blocks automatic
delivery and retains the live-insertion preference. Unknown modes fail closed;
choose a valid output before recording. Pending Preview/further-transcript items
persist RequiresExplicitInsert, including language replay. These JSON additions
do not migrate, rewrite or delete protected history/audio as part of deployment.

See settings-search-help-output-20261113.md for candidate, manifests and checks.

See review-before-push-20261114.md for the full pre-push review, corrections,
Help validation and the distinction between committed source and installed build.


## Personal-tools API compatibility

The personal-tools client can search local History independently of server
capabilities. Standard mono 16 kHz PCM16 WAV imports use the session protocol.
Other supported audio requires the updated API normalization endpoint.

This command only reads service identity/readiness/capabilities. It does not
restart a process, change settings, open an audio device or load a model:

~~~powershell
Invoke-RestMethod http://127.0.0.1:48125/health |
    Select-Object process_id, ready, busy, max_seconds, capabilities
~~~

The new source advertises capabilities.audio_normalization and vocabulary_prompt.
The latter confirms protocol plumbing, not per-model tokenizer or quality
qualification. Dictionary activation remains off until the paired evaluation.

An already running Python process retains its loaded source. Publishing a new
client does not update that service. Preserve the existing API processes during
development. A controlled session-API handover requires an idle service, normal
client Exit, verified process/listener identity and specific authorization to
replace that API process; keep the TypeWhisper API on 8123 unchanged.

Synthetic import transport tests use their own fake API on 48226 and no real
models or private files. See ../../diagnostics/ImportApiFixture/README.md.
