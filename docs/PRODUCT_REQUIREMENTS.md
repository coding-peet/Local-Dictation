# Local Dictation product requirements

Status: current input specification, consolidated from Peter's requests on
10-18 November 2026. Update this document when the user changes a requirement.
Older design documents explain decisions; this file defines current behavior.

## Purpose and scope

Provide Windows desktop dictation with local speech recognition, text at the
cursor, optional independent verification, and recoverable recordings.
Application copy and engineering documentation are English. Collaboration with
Peter is normally Slovak. Slovak dictation, diacritics, English technical terms,
punctuation, whitespace, and Unicode must be preserved.

## Read aloud

- Show **Read aloud** immediately below **Dictation** in the main window.
  Save the local speech model, language, voice and speed. **Play sample**,
  the selection shortcut and **Read from clipboard** use the saved choices.
- Read aloud offers **Auto** and **Preferred Auto languages** with the same
  removable tags as Dictation. The local service chooses one language for
  the text, limited to languages the selected model supports. Clear the tags
  to allow every language that model supports. Short or ambiguous text can
  use the first supported preference. The banner and saved reading show the
  language used.
- Configure the optional global selection shortcut alongside the recording
  shortcut in **General**, each in its own card. Both show individual keycaps,
  a pencil to edit, a live preview, release to save and Escape to cancel. Its default is Ctrl+Left Alt+R. Invoke the same
  shortcut again to cancel synthesis or stop playback. Starting dictation
  stops playback before opening the mic.
- Read the current selection from the focused control. If the control has
  no selected range, check its nearest enclosing document in the same
  foreground window. A change in focus invalidates the captured text.
- In **Models**, show the speech synthesis catalog. Download, test and
  remove managed speech models there. Piper Lili remains available through
  the shared runtime. Supertonic 3 supplies ten additional preset voices.
  For synthesis, an explicit Test voice action must produce a complete playable
  sample before it marks that model Tested. The result belongs to the current
  app session and local service address, and clears on install or removal.
- The scoped local speech API reads explicit text up to 500 characters per
  request. Model downloads use public files. Synthesis runs locally on CPU.
  When audio is ready, log the language used, model and voice once per
  synthesis request. Keep the source text and audio out of the log.
- Keep Supertonic 3 loaded between reads. Play the first available segment while
  the remainder is synthesized. Show a non-activating read-aloud banner with
  preparation and playback state, Stop, and Save audio. Enable saving a WAV
  copy only after receiving the complete audio. Include a compact player with
  play, pause, elapsed time, and seeking once the complete WAV is available.
  Group Play/Pause and Stop together. Next to Play/Pause, let users choose
  0.75× to 2× for the current audio without seeking, regenerating, changing
  voice pitch or changing exported audio. Show audio energy behind the seek
  track using the same waveform as the History player. Update it as speech
  is generated and highlight its played portion.
  Use the same draggable, soft-edged surface as the transcription banner.
  Identify reading with a speaker icon and the purple accent.
  Dismissal clears the in-memory copy. Starting dictation cancels playback.
- In the banner, **Save to History** keeps the complete synthesized audio
  as a protected local WAV in **History → Read aloud**. Synthesis and play
  alone do not create history entries. Repeated saves of the same reading
  create one entry with the text read, voice settings and the audio. Open a
  saved entry to see its text and play or export its WAV without running
  synthesis again. Use the same row delete control and confirmation as
  Dictation History to remove a saved reading's text and audio. From a
  reading with source text, choose another installed model that supports
  its language and play it with a selected voice. Saving that rendition
  creates its own entry. Earlier audio-only entries remain playable.
- Give Read aloud History its own search and compact Filters popover.
  Search the complete saved text and model, language, voice and date
  metadata without writing an index. Allow inclusive local saved dates,
  model, language and voice as combinable filters. Show and clear applied
  filters without clearing the search. Keep both History categories' search
  and filters independent.
- **Connections → Kubo Note → Kubo Note voice** and **Read aloud** share
  one saved model and voice. The Note picker lists installed Slovak voices
  by name. Paired Notes use the current selection and Read aloud speed for
  each spoken answer in Slovak through the local speech API with the Bridge
  speech permission. Keep the existing desktop language if supported.
  Retain legacy Bridge profiles when Read aloud settings are absent.
- The installed Models table identifies transcription, synthesis, or both
  capabilities for each installed model.

## User-first interaction priorities

Example: select or highlight a saved transcript, choose Insert at cursor, and
receive the requested insertion with confirmed feedback. A separate Review
window serves an explicit editing/comparison task.

- Design the complete ordinary workflow before choosing components. Preserve the
  user's content, selected object, destination and current work across focus
  changes, navigation and recoverable errors.
- When inputs and authorization are already present, the named command performs
  its result directly. An extra surface resolves a concrete missing decision,
  consequential consent or editing task; implementation convenience does not
  create a user need for another preview or repeated confirmation.
- Selection prepares context and never sends text or starts an external action.
  Keep source data unchanged when reusing a copy. Report actual results and
  actionable recovery inline; never guess another field or claim unconfirmed
  insertion as successful.
- Preserve required consent and existing command timing. Simpler UI does not
  remove destructive-action safeguards or enable unintended real-time behavior.

## Recording and model selection

- Models has two visual cards: Installed models and Add model. Keep the installed
  table first, with Test selected model with audio and Remove below it. Both
  actions operate on the table selection, independently from Dictation settings.
  Remove introductory implementation prose. The lower card offers missing catalog
  models or a public Hugging Face URL, Check size and compatibility, Download model
  and download cancellation. Preserve actionable errors and inspection identity.
- Expose removal only for verified app-owned managed installations. Preserve
  shared original TypeWhisper weights; show a concise restriction. Confirm the
  selected model before removal. Refuse active inference/downloads, unsafe paths
  and links; preserve registry/files on persistence failure and report incomplete
  cleanup. Do not perform any real removal during automated tests or rollout.

- Select the microphone, language, and installed Dictation model in Dictation.
- Keep live transcription and insertion of live text as independent options.
  After-recording transcription remains available when live mode is unavailable.
- Models use original Transformers weights in FP16, without conversion or
  quantization. Keep weights outside the repository under C:\AI.
- Include original OpenAI Whisper Large-v3 Turbo alongside KInIT Turbo Slovak
  and original Whisper Large-v3. Preserve multilingual capability for the OpenAI
  models; do not inherit KInIT's Slovak-only constraint or Large-v3's costly
  encoder offload/beam profile for the smaller original Turbo.
- Select Verification as a generic model role. Large-v3 is the initial option,
  not a hardcoded workflow. It must differ from the Dictation model and support
  the effective language.
- Distinguish installed, runtime-tested, quality-checked, and live-ready states.
  A successful download or test does not prove quality or live suitability.
- The default shortcut is Ctrl+Shift. Make it configurable in General, with
  repeat suppression and a clear disabled/collision state.
  Keep Enable in the section heading, followed by one mutually exclusive choice:
  Press to start/stop (default), or Hold to record. Hold starts on the complete
  shortcut key-down and finishes when a participating key is released. Preserve
  recording ownership, repeat suppression, quick release and cancellation. Apply
  deferred configuration on release or cancellation; never strand a disabled or
  changed binding. A held gesture must not stop an unrelated recording.
  Show the binding as keycaps beside a compact edit icon, without a stretched
  input-field outline. Focus alone must not arm capture. Activate the edit icon
  to enter Listening, acquire keyboard focus and show pressed keycaps. Save only
  after all keys are released, then resume commands. Escape, Tab, blur or cancel
  abandons the change. Invalid input/save failure retains the prior binding.
  Block shortcut capture while recording/transcription is busy, so it cannot
  consume the release needed to finish recording.
- Start the session API automatically when the application opens, using the
  existing local launcher only if no listener is present. Preserve occupied ports,
  preparing services, the separate port 8123 API, models and user data. Serialize
  launch requests and allow warm-up without duplicate processes. Inspect local
  TCP listeners without opening probe connections, so a blocked handshake cannot
  abort startup or imply that an occupied port is free. Failed port enumeration
  must not launch a server. Show readiness and actionable errors; retain
  Start local API for retry. Client Exit leaves the
  service running. This does not install a Windows service or a login task.
- Do not repeat Local Dictation inside the client content; the native title bar
  already identifies the application. Put ordinary recording/connection state in
  a compact bottom status bar, with routine saving feedback on General/Dictation.
  Hide routine saving on History/Models/search; keep saving failures visible on
  every page. Routine action confirmations, including clearing remembered apps,
  use the normal bottom status text. Actionable global alerts remain expanded
  above the content. Let long status/errors wrap without covering content.
  See docs/UI_DESIGN.md.
  Avoid duplicate Recording/Text and verification headings and introductory
  paragraphs on the Dictation tab. Put Insert live text at the cursor immediately
  after Live transcription. Separate Verify after recording with spacing/a rule;
  reveal its model/details only while enabled, retaining the eligible selection
  when hidden. Keep actionable errors visible even when details collapse.
- Persist valid settings changes automatically. Model/microphone choices and
  toggles must not require a separate Save action before shortcut recording.
  Debounce text settings, preserve the last valid configuration on errors, and
  show saving/saved/error status. Changes during a session apply to the next one.
- Provide Search settings inside the main window. Search setting names,
  categories, descriptions and keywords without case or accent sensitivity.
  Open the matching page, scroll to the setting and focus its control. For a
  hidden or disabled dependent setting, reveal its prerequisite without enabling
  it or changing saved values. Ctrl+F focuses search; Escape clears results.
- Align information icons in a dedicated rightmost column on Dictation and
  Settings. Keep all setting controls, including switches and rows without
  help, before that column. Keep icons small and gray, with a compact
  40-DIP column and 32-DIP help actions.
- Put occasional explanations behind a small information icon beside the
  setting. Show the same help on hover and click, support keyboard activation
  and accessible names/help text. Keep actionable errors and saving status visible.
- After recording offers Insert directly or Preview first. It is independent
  of Verify after recording; all four combinations are valid. Do not combine
  these separate decisions into a three-level slider or silently rewrite values.
  Preview first prevents live and final automatic delivery, including agreement
  between models. Open the existing compact Review for successful completed text.
  Resolving its last phrase or saving edited text still requires explicit Insert.
  Keep live recognition available; disable live insertion with a visible reason
  and retain its saved preference for returning to Insert directly. Snapshot
  the mode for the whole recording and persist explicit insertion on its Review.
- Enable live capability for the built-in Large-v3 profile, independently of
  measured latency/readiness. Explain that its partial updates may be slow;
  do not disable a technically supported mode merely because it is experimental.
- Start/stop with the shortcut, or record in the banner from Settings. Escape
  cancels recording or verification. Stop normally at the 10-minute limit.

## Windows Task Manager performance shortcut

Planned for the Local Dictation desktop work after Kubo Note Stage 3.
On **Models**, place a secondary **Open Task Manager** button at the right
of the **Installed models** heading, above the model list. Its tooltip reads
**Open Task Manager on the Performance page**. On a narrow window the button
may wrap below the heading, above the list.

The button opens a system-wide view of CPU, memory and GPU activity. Keep it
available with no model selected and during a model test, dictation or speech
synthesis. Test and Remove remain actions on the selected model below the list.

- Bring the Windows Task Manager window to the foreground on **Performance**.
  Reuse an existing window in the current user session, or launch the system
  `Taskmgr.exe` and wait for its navigation to be ready. A second click
  should return to the same window. Preserve the user's default start page.
- In a standalone, non-elevated probe on Windows 11 build 26300.9974
  (26 November 2026), the UI Automation raw tree for `TaskManagerWindow`
  exposed `NavigationMenu` and the `PerformanceItem` navigation item.
  Calling `SelectionItemPattern.Select()` switched from Processes to
  Performance. Reading `Current.IsSelected` confirmed both the switch and
  a repeat selection. Use a bounded wait outside the dictation UI thread.
  If selection is unavailable, open Task Manager and give the short hint
  **Select Performance**. [Microsoft UI Automation selection API](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.selectionitempattern.select)
- Cold-start check on the same build, with Task Manager closed and Processes
  as the user's start page: an ordinary launch first showed Processes. In a
  standalone button simulation, UI Automation read Processes on the visible
  window at 0.93 s and confirmed Performance at 4.81 s from launch. This
  was one timing sample. A single button action can reach Performance, but
  Processes can be visible during startup. A subsequent ordinary launch
  still opened on Processes.
- Launching with `/7` also opened Processes. With a hidden or minimized
  launch, the probe could not read a selected navigation item within 10 s.
  Use the normal launch and select Performance when navigation is ready.
- Remaining desktop acceptance: click the actual button with Task Manager
  closed, open on another page, and already on Performance. Verify foreground
  activation, the selected page and window reuse while transcription or
  read-aloud continues. The standalone cold-start probe confirmed a visible
  Performance page, but its window did not own foreground focus.

## Input language and correction

- Show a discreet language indicator in the banner: `Auto Â· SK` / `Auto Â· EN`
  from the actual primary detector, or the explicit language code. Show `Auto Â· â€¦`
  before a result. A fixed Slovak-only model shows `SK`, without claiming detection.
- Configure preferred Auto languages as removable tags with a `+` add button.
  Use the heading "Preferred Auto languages" and a smaller muted qualifier
  "(supported by installed models)". A local info icon explains Auto preferences
  and possible live-preview latency. Keep latency guidance out of a permanent
  paragraph; retain actionable model warnings. Do not add a helper sentence
  under the tags. Keep removal marks visually quieter
  than the language codes. Leave enough banner width to display elapsed time
  and the complete detected language, including a queued correction.
  Populate choices from installed models' actual supported language metadata.
  Initial tags are SK and EN; RU, SR and CS are absent. More languages, including
  ES, can be added when installed models support them. Never silently broaden
  KInIT's Slovak-only capability based on its tokenizer tokens.
- With configured preferences, constrain acoustic Auto detection to the selected
  model's supported preference intersection. Reject a nonempty preference list
  with no supported intersection before recording or autosave. Allow all tags to
  be removed; with no preferences, use the model's complete supported language set.
- The banner correction picker offers only configured preferred languages that
  installed models support, plus Auto. Preserve tag order. With no preferences,
  offer all supported languages. Do not silently broaden a configured but
  unavailable preference set. Use the active recording's settings snapshot.
  The verifier must support all effective candidates and use the primary's
  resolved language. A restricted detector still has no accuracy/confidence guarantee.
- Clicking the language opens an explicit correction picker naming any needed
  model switch. During recording, continue capture and queue a complete same-audio
  retranscription after Finish. During verification, cancel that pass and replay
  the recording with the selected language. Reuse the existing original target
  and Finish guard; foreign input/focus still blocks automatic insertion.
- Retranscription never starts the microphone. Retain original text, edits and
  audio in protected History, including audio from empty recognition. A History
  retry creates a separate Review and never automatically replaces inserted text.
- Escape cancels both the current session and any queued retranscription.
  Transfer destination/receipt ownership to the new Review without aliases.

## Live transcription quality

- Retain every accepted original sample through the configured recording limit.
  Slow recognition must not stop capture merely because 32 seconds are queued.
- Use the evaluated adaptive live policy: growing previews after about three
  seconds of audio, quiet-valley commits within 12â€“24 seconds, and a final
  whole-recording primary pass. Suppress isolated quiet live fragments.
- Final primary refinement is separate from optional second-model verification.
  Avoid decoding a tail that will immediately be replaced by the whole pass;
  reuse only an exact unchanged whole-recording inference from the same profile.
- Empty recognition must never erase a nonempty received draft or its recovery
  state. Preserve text for explicit Review when final recognition fails.
- Evaluate paired short-draft/long-repair schedules against the full-context
  method. Longer acoustic corrections own their complete audio span and must
  not be overwritten by stale short hypotheses. Compare repaired-stream quality
  before any global final replacement, with compute and latency costs explicit.
- Keep human corrections separate from frozen experiment inputs. Hash references
  and record their supplied/intended/verbatim provenance before rescoring saved
  outputs; model agreement alone never establishes independent accuracy.
- Evaluate changes with explicit audio identity, inference/profile provenance,
  actual transcripts, coverage and latency. Model agreement is consistency, not
  independent accuracy. Keep private benchmark transcripts/audio outside Git.

## Banner and live cursor delivery

- Use the named-menu desktop layout with a roughly 160-DIP navigation column
  and visible General/Models/Dictation/History labels. Search is at the upper
  left, level with the workspace; do not reserve a duplicate title/header row.
  Place Record above Help in the navigation footer, keeping both available on
  every page; Help is also available with F1. Use Record/Stop labels and explain
  Review recording from the app versus cursor delivery by shortcut. Let native
  title-bar Close close the main window. Preserve autosave, recording and key behavior.
  Empty alerts take no space; actionable errors can wrap and expand.

- Use Material Design 3 throughout the WPF application through the compatible
  MaterialDesignInXamlToolkit controls and MaterialDesign3 defaults. Preserve the
  waveform identity, semantic tonal colors, Roboto typography, readable focus and
  selection, System/Light/Dark and Windows high contrast.
  Action/toggle buttons use true stadium geometry, with semicircular ends and
  straight sides. Compute each layer from its actual dimensions; never stretch
  an ellipse. Keep a 48-DIP hit target around the 40-DIP visible body.
- Share one asymmetric seven-bar sound-wave mark across the application
  icon, recording banner and Kubo Note queue. The desktop banner scales
  the bars with actual input level while recording.
- Keep the movable recording banner minimal: indicator/waveform, short phase,
  duration, small active model name and small finish/cancel actions. The model
  name shares the phase row in subdued 11-DIP text; keep the complete time and
  language line visible. Show Dictation while recording and the verifier during
  Verify, with the full name and role available on hover. Never take keyboard
  focus. Do not show a transcript editor, microphone metadata or clipboard-recovery
  button in the normal banner. Review uses a separate compact window.
- Close the banner promptly after successful automatic insertion. A protected
  pending result may expose a small, low-emphasis Insert action. Clicking the
  completed status opens compact Review with Copy text and access to Input
  language when the original recording is available.
- The banner must be movable by its status area or waveform.
  Initial placement should avoid the native caret when available. Fade its
  decorative window edge to fully transparent pixels, keeping text and controls
  sharp. Do not leave an opaque rectangular toolkit window behind it.
- In Insert directly, a shortcut-started session captures the original external destination even
  when live cursor insertion is off. In that case keep partial text in the
  recognition pipeline and return the completed text automatically after successful
  completion and any required word choices, provided Finish occurred in the original field.
- In Insert directly on desktop Outlook, keep live recognition running and insert the
  complete final text once after Finish and any required verification choices.
  Detect the destination application without reading message content or relying
  on window titles. Keep the original validated caret and surrounding signature.
  This session-specific delivery policy must not disable live recognition or
  overwrite the user's live-insertion preference for other applications. Make
  final-only completion behavior clear in Settings and the short status.
- Only replace the app's owned draft in the validated original field. Preserve
  surrounding text. Switching focus pauses delivery; returning to the same
  unchanged field resumes it, including after a click within that field.
- Explicit Insert places ready Review text at a freshly selected external caret.
  Show a failed Insert result in compact Review even while a manual draft is
  authoritative; generic cursor instructions must not hide it. Preserve the
  draft and keep retry available. Windows access-check failures retain their
  native error code and queried process ID in metadata-only diagnostics.
  Keep the compact Review reachable above the destination. Clicking its Insert
  must preserve that external focus; ordinary editing and wording choices may
  activate Review normally. Capture and validate the selected field after the
  click, with an insertion reservation before asynchronous work. Refuse input
  or foreground changes during capture, fields that reject safe validation, and
  active dispatch or clipboard restoration. The explicit Insert button on the
  banner or Review and History's Insert at cursor action can send one Ctrl+V
  when the focused external field exposes no UIA TextPattern. Require the
  selected window, native keyboard focus, privilege checks and the command's
  input guard to hold through dispatch. The banner and Review report an
  unconfirmed paste and ask the user to check the destination before retrying.
  History shows a warning only when it detects an insertion problem. Keep this
  fallback out of automatic delivery and shortcut placement. An older
  unconfirmed attempt alone does not block a new user-requested Insert.
  Do not reuse a permanently rejected original lease for explicit retries.
- When a fresh capture proves the exact original field, complete document and
  owned draft ending at the selected caret, replace that owned draft. Otherwise
  insert at the chosen caret and leave earlier text elsewhere intact. Never
  guess ownership or delete text from another destination. Preserve exact
  readback, automatic clipboard return, durable receipts and duplicate-click protection.
- At Finish, latch whether the exact original field is still current without
  activating anything. If it is elsewhere, preserve the result for explicit Insert;
  a later return must not start delayed automatic insertion. Automatic completion
  also checks the finish-time input epoch and never activates or focuses a target.
- Remember terminal live transport/ack/range failures by executable name for later
  sessions. Use final-only delivery there while keeping live recognition enabled.
  Focus pauses, cancellation and user edits must not blacklist an application.
  Offer Reset remembered apps in Dictation / Advanced; Outlook remains final-only after reset.
- Prove that a captured UI Automation field belongs to the captured native window:
  use its nearest native host and require the same root window. Recheck that
  association before activation and insertion. A matching PID or text in another
  window is insufficient; an unavailable or foreign association pauses delivery.
- Deliver nonempty live and final replacements as a guarded native paste, with
  exact destination acknowledgement. Preserve supported previous clipboard
  formats and exclude temporary dictation from Windows clipboard history/cloud.
  Refuse unsupported clipboard formats before replacing them.
- Accept a specific initial-paragraph readback projection only for desktop
  Outlook processes named exactly `olk` or `OUTLOOK` (case-insensitive). Require
  final delivery, a first insertion at document offset zero with no owned text,
  a nonempty payload without control characters, and an exact caret at the end
  of that payload. The original full document must begin with exactly two LF
  characters followed by a character other than CR or LF. The observed document
  must equal the complete payload plus the original document with only its first
  LF removed, using ordinal equality. Every other character must remain exact.
- Keep this Outlook projection separate from raw exact-text diagnostics:
  `ExactText` remains false and `OutlookParagraphProjection` records the accepted
  case. Adopt the actual observed full document as the ownership baseline and
  acknowledge the existing paste without replay. Do not trim/normalize text,
  accept other CRLF/NBSP changes or additional edits, or change the payload.
- When appending at an already validated correct caret, avoid reselecting its
  collapsed UIA range. Select a real owned suffix for replacement and retain
  explicit caret restoration when needed. Keep all exact acknowledgment guards.
- Pauses in speech must not require a banner action. Continue updating the complete
  owned live draft, including corrections to earlier wording; Ctrl+Shift finishes
  and returns the final text automatically. Outlook retains final-only insertion.
- TextPattern can expose generated placeholder content in an empty editor. Treat
  an Edit field as empty only when its caret prefix is empty and its own writable
  ValuePattern independently returns an empty value. Preserve real matching words,
  whitespace and all nonempty values; an absent pattern is not proof of emptiness.
  Retire this initial projection after any acknowledged write, including a later
  withdrawal. Retained dictated text equal to the placeholder must never count as empty.
- A first ordinary collapsed native paste may remove a Chromium/ProseMirror
  accessibility placeholder projection. Accept only the exact raw known Edit
  provider, unchanged pre-input identity/text/edge caret, no range selection or
  caret-restoration selection, first-ever insertion, a complete four-event paste,
  complete observed document equal to the entire payload and its exact ending
  caret. Atomically adopt start zero, actual full document and owned payload.
  This acknowledges one already issued paste; it never proves emptiness before
  input, trims text or permits replay. Use the same policy for late readback and
  retain strict complete-document ownership for every subsequent correction.
- If a provider cannot construct the owned suffix through character movement,
  permit a read-only exact backward FindText lookup bounded by the validated caret.
  Require exact full prefix, suffix, document bounds and end endpoint before
  selecting it. Preserve all full-text, identity, focus, input and paste checks.
- A target-check timeout must cancel the waiting operation and refuse fresh work
  while that operation is still running. Once it actually exits, the same bounded
  serialized worker must accept fresh checks again; one slow call must not disable
  cursor delivery for the lifetime of the app. Never replay the expired action.
  Keep all field, input-generation and uncertain-paste checks in force.
- A transient post-paste accessibility/selection state may retry only readback
  within a bounded deadline. Keep the original field, full text and exact caret
  requirements; do not issue another paste to obtain acknowledgement.
- After a fully dispatched but unconfirmed paste, permit read-only late
  acknowledgement for at most ten monotonic seconds from dispatch. Require the
  same unchanged foreground field, input generation, current attempt and exact
  complete-document/caret proof. Clipboard ownership is independent of readback.
  Cancel on focus/input/invalidation; never replay input. Publish and retain a
  confirmed receipt so a worker timeout cannot lose an already proven insertion.
- Every delivery attempt, including explicit Insert, backs up the user's current
  clipboard and restores it automatically whether insertion is confirmed or not.
  Return it as soon as the attempt finishes. Arm an independent one-second return
  timer when replacement completes, and renew the full one-second window after
  dispatch. Refuse dispatch if the lease already expired. UIA stalls must never
  extend the temporary payload's lifetime.
  Keep temporary text out of clipboard history/cloud; a newer user copy wins.
  Unsupported backup formats must still refuse delivery before replacement.
- Unconfirmed delivery leaves the protected transcript in the existing banner
  with Insert. Do not open a clipboard recovery window, offer Resolve/Restore
  actions, require inspection checkboxes or hold the clipboard awaiting readback.
  A fresh explicit Insert captures the selected external cursor and makes a new
  attempt with a fresh clipboard backup; never repeat an uncertain attempt
  automatically. Existing confirmed receipts still prevent duplicate insertion.
- Close the result banner only after confirmed insertion or the user's X.
  X hides it without deleting protected text; clipboard retry notifications must
  not reopen it. If Windows prevents restoration, retain the complete backup and
  retry automatically without a dialog, independently of destination readback.
  Report the temporary restoration error in Settings and preserve newer copies.
- Opt-in support journals record PID/build and fixed capture/readback stages,
  never transcript, field names/values/text, audio or clipboard contents. Ordinary
  operation and fixed-stage logging add no UIA queries. Only an opted-in
  text-pattern capture failure may read the focused provider's bounded technical
  shape: framework/class, numeric control type, PID, focus flags and pattern IDs.
  This metadata must not read Name, Value, text range, AutomationId, siblings or
  ancestors, and must preserve the original failure if collection fails.
- Opt-in focus-interruption diagnostics may use only foreground/identity values
  already read by the ownership guard. Record numeric window handles, process
  IDs parsed from the existing identities and bounded identity hashes. Never log
  raw runtime identities, field text or UI names, or add UIA reads to attach this
  metadata. Opt-out must retain no focus-diagnostic payload.
- An explicit child-only diagnostic switch may expose the recording banner's
  taskbar entry for controlled tests. Preserve its nonactivating behavior and
  destination guards; this does not establish native tool visibility.
- Run UIA operations on a dedicated, windowless MTA worker. Preserve clipboard
  ownership on its separate STA thread. A threading correction, installation or
  successful Notepad delivery does not establish Outlook compatibility.
- Manual edits, a closed field, or failed ownership validation require an
  explicit destination decision. Never adopt arbitrary focus.
- Never submit text or synthesize a send shortcut. Wait for acceptance keys to
  be released before restoring target focus.
- With verification off, normal completion inserts directly into the original
  valid field without opening interactive Review first. Verification agreement
  follows the same path; differences and actionable failures remain in Review.

## Verification and separate compact Review

- With Verify after recording enabled, save the received transcript before
  removing the owned live draft from a validated destination for Review.
- After Finish, keep the first-model text in a bounded, read-only preview while
  final primary processing and verification run. The banner remains nonactivating,
  movable and scrollable for a long transcript; it is not an editor.
  During verification, only the banner holds the withdrawn first transcript.
  With Insert directly, agreement inserts the final result at the original
  validated cursor and closes the banner; differences open separate Review.
  Preview first always opens Review and leaves the destination untouched.
- Open ordinary Review in its own small floating window. Keep the recording banner minimal.
  Underline disputed
  phrases; clicking one shows two exact alternatives without model/source names.
  The live wording comes first, the verifier's wording second.
- Selecting wording automatically activates the next unresolved phrase.
  With Insert directly, the last choice inserts the complete reviewed text at
  the original cursor and agreement inserts automatically. Preview first keeps
  the ready Review open until explicit Insert or Close, even after every choice.
- Allow custom phrase wording and empty alternatives. Preserve unapplied custom
  drafts when changing phrases, closing, or restarting. A held Enter gesture
  must accept only one choice, on release.
- Allow direct editing of the entire visible transcript in the same compact
  Review window, including common text and punctuation. Keep originals and choices.
  A manually edited final draft is authoritative and saved as it changes;
  provide an explicit Save text action that resolves the whole edited draft and
  persists it without insertion or closing Review. Insert remains a separate
  action; ordinary typing and Save text never deliver externally. Report storage
  failures and keep the editable text in memory for retry.
  Pause phrase alternatives while whole-text edits are authoritative, rather
  than guessing new comparison offsets or overwriting the user's changes.
  Keep the current single-paragraph delivery constraint explicit; Enter is not
  approval, and pasted control characters remain recoverable for correction.
- The full editor is optional through Details. Preserve immutable original
  transcripts, provenance, choice history, and the authoritative manual draft.
- Cancelled, interrupted, or failed verification keeps text pending for explicit
  action. Failed insertion waits for explicit retry. Closing/reopening a pending
  item must not insert it automatically.
- For explicit placement, select a destination cursor and click Insert. Keep
  Choose destination plus the recording shortcut as an alternative, including
  after restart. Neither route requires manual copy/paste.
- Offer Transcribe again in compact Review and Details when protected original
  audio and an eligible different model are available. Transcribe that audio
  only with the chosen verifier; preserve the primary output, edits, source
  recording identity and model revisions. Create a separate comparison without
  changing the source item or its insertion receipt. Show the complete second
  transcript read-only as Alternative transcript, alongside phrase choices.
  Show Model selection and Transcribe confirmation inline in the same Review,
  never in another model-picker popup. Keep the compact Review instance open
  while its saved recording is retranscribed and display transcription progress.
  Provide Use this transcript to select and save the entire alternative without
  insertion. Preserve originals/provenance and archive an overridden manual draft;
  update the active editor to the selected text. Agreement in this post-hoc
  workflow still waits for explicit Insert; it must not replace earlier text.
- Preserve cancelled/failed second transcripts for recovery, including source
  provenance. Escape cancels; a language correction reuses the same recording
  through the guarded replay path. Never start the microphone for these actions.
- Keep insertion receipts durable where possible and recover them across History
  and Pending Review. Older snapshots must not overwrite current edits or clear
  an existing receipt. Already inserted items are read-only in compact Review.

## History and recovery

- After an audio write failure, show whether the current text was saved in
  Review or must be copied before exiting. If protected Review saving fails,
  keep the app open on Exit and open the unsaved item.
- Explain the effects of Exit on active dictation, imports, Read aloud and
  private text. Already saved import results remain available. Warn before
  stopping Read aloud or discarding an unsaved reading.

- Present protected unfinished Review items in History with Needs review or Not
  saved status, including Text only items whose audio has expired. Deduplicate
  IDs and preserve current pending edits and durable insertion receipts. Remove
  the separate Pending Review navigation and use History's Open Review route.
  Storage lifetimes remain independent: audio expiry never removes protected
  unfinished text. Explicit Delete removes the selected dictation and
  closes its matching editors before deleting audio/text/choices.
  Put a small Ã— on each row with an accessible 48-DIP interaction target. Confirm
  the clicked ID with date/time and Cancel as default; modal selection changes must
  not redirect deletion. Share this path with More â†’ Delete. Preserve unrelated
  playback and retain existing busy guards. Verify only synthetic deletions.

- History follows the selected second layout: short date/duration rows, status
  when useful and at most two preview lines. The selected transcript receives
  the remaining vertical space. Insert at cursor is the visible primary action
  with Open Review, Copy text and More beside the detail. More contains Change
  language, Save audio and Delete. Playback remains pinned across both
  History columns. Keep named navigation visible even when detail/list stack.
  All selected row text and delete icons use the semantic selection foreground
  in high contrast. Remove the repeated History heading above the list; show
  the count in the existing detail title row. Empty history explains that the
  first completed dictation will appear here and keeps detail actions disabled.
- Embed the complete Recent dictations workspace in the main window's History
  section: list, selected transcript/model/language, player and existing actions.
  History in the notification-area menu opens that same section and main window.
  Do not open a separate History window or require a launcher button.
- Use a list/detail layout with a stacked compact layout and vertical scrolling
  when space is limited. Preserve the selected item during refresh/navigation.
  Load its protected audio only while History is selected; leaving the section
  stops/clears playback. Closing the main window disposes its player/subscriptions.

- Keep transcripts until explicit deletion. In General / History, expose Keep
  recordings for with a 7-day default, 1/7/30/90-day and 1-year choices, and Forever.
  Persist AudioRetentionDays (0 Forever; valid 0..3650), preserving custom values.
  Missing settings migrate to 7 days. Replace the old 20-item eviction policy;
  adding a dictation must never evict another transcript.
- Remove only expired audio belonging to validated history entries. Cleanup runs
  on startup, hourly while idle, and on a saved retention change while idle.
  Busy sessions/Review applications defer cleanup. Preserve text, edits, choices,
  provenance, durations, receipts and separate pending storage. Unknown/corrupt
  entries remain untouched; deletion failures retain files and show local warning.
  Expired audio cannot be restored by choosing a longer retention period.
- Show entries without audio as Text only, retaining Copy/Review/edit/Insert.
  Disable playback/export/retranscription/language replay when audio is absent.
- Protect saved transcripts and audio for the current Windows account with
  DPAPI. Pending Review is separate and must not be evicted by audio cleanup.
- Provide Play, Pause and Stop icons, elapsed/total time, a seekable timeline
  with a round thumb, and a faint RMS waveform under the slider. Keep the
  transport approximately 60 DIPs tall: the existing 48-DIP buttons, seek track
  and time share one row. Keep text actions above it. Use a fixed
  -54 to -12 dBFS RMS display scale, never per-recording maximum normalization.
  Playback state remains available in its tooltip/accessibility; errors stay visible.
  This is an energy aid rather than speech/noise classification. Support
  keyboard seeking. Stop returns to the beginning; Pause retains position.
  Load/render/seek before Play must not open an audio output device. Retire the
  previous output safely before replay, seeking or changing recordings.
- Preserve text copy, Review, explicit WAV export, and deletion. Exported audio
  is an ordinary user-selected file.
- Preserve unsaved text in memory and show saving failures. Skip/report malformed
  individual pending files without deleting them or blocking valid recovery.
- Normal application Exit must await recording cleanup and protected saving.
  Do not silently discard text still marked unsaved.
- An unconfirmed paste must not block a later explicit Insert or normal Exit
  once the clipboard has returned. An active clipboard replacement or an actual
  restoration failure still retains its backup and blocks overlapping delivery
  and Exit until automatic restoration or a newer copy completes. No manual
  clipboard recovery dialog is part of this flow. A forced termination loses
  any in-memory backup that Windows has not yet accepted.
- Operational diagnostics must not record actual transcript text or audio.
- Whisper repetition recovery must re-decode audio using its native generation
  fallback, rather than deleting repeated words from the transcript. Preserve
  legitimate spoken repetition and original model weights/precision.

## Help, build, and agent continuity

- Provide self-contained offline HTML Help. F1 in the main window and Help (F1) open
  the published Help.html in the default HTML viewer. Keep it current with UI.
- Git must contain all required source, icon assets, Help, scripts, tests,
  specifications, and agent instructions needed to rebuild from a fresh checkout.
- Generated EXE/DLL files are build output. Keep the complete published app
  folder together; an EXE alone is insufficient for this framework-dependent app.
- Keep source and application under a common C:\Git\Local-Dictation parent on
  this PC. Keep models, protected data, environments, and SDKs under C:\AI.
- Perform all development in C:\Git\Local-Dictation\repo with ordinary Git
  branches. Do not create additional worktrees. Preserve prior work and report
  the working folder, branch, and latest commit at handoff.
- Do not retain installers as development clutter. Do not commit binaries,
  model weights, environments, recordings, transcripts, logs, or credentials.
- Agent continuity must come from committed requirements, AGENTS.md, build and
  recovery instructions, and honest validation status, not an old chat or local
  scratch directory. New requirements belong here and in Help where relevant.

## Acceptance boundaries

Automated tests must distinguish policy/controller simulation, real protected
storage, WPF input handling, and native UIA insertion. Successful compilation is
not microphone, timing, model-quality, or application-compatibility acceptance.
Codex-field and Outlook insertion require Peter's manual acceptance tests.

Preserve the existing TypeWhisper setup and production API on port 8123 until an
explicit controlled handover. Use the separate candidate API on 48125. Never
change security controls as an implementation shortcut.

See the latest dated validation record for deployed build evidence and README for
current build instructions and remaining manual checks. A process crash between insertion and receipt persistence,
especially when every write fails, is not claimed to have transactional recovery.

## Usability audit follow-up (14 November 2026)

- Dictation model selection offers only installed models. Retain the saved missing
  model warning instead of offering choices that autosave will reject.
- An inline further-transcription picker focuses its model choice. First Escape
  cancels only the picker and returns focus to its trigger; the next Escape closes
  Review as before. Preserve draft, choices and insertion receipts.
- Model table status text must fit its cells at narrow width. Idle download progress
  is hidden; active work remains visible alongside actionable status/error text.

## Dialog and workspace refinements (14 November 2026)

- Confirm History deletion in a theme-aware Material-styled owner modal, without
  the native Windows question box. Use timestamp identity without transcript text,
  explicit irreversible scope, Cancel as initial/default action and explicit Delete.
  Escape, Alt+F4 and close cancel; focused Delete remains keyboard accessible.
  The dialog makes no data changes. Isolate global shortcuts during the modal and
  restore them in finally; busy operations refuse the prompt and deletion retains
  its post-modal operation/identity guards.
- Use 10-DIP scrollbars scoped to History without replacing their Material template.
  Provide an accessible draggable divider between list/transcript in wide layout.
  Hide its grip while idle; reveal a quiet hover cue and clear keyboard focus.
  Preserve its hit target, resize cursor and keyboard/drag behavior.
  Keep minimum 160/240-DIP panes, clamp to available space, retain preferred width
  through narrow/wide transitions, and hide the divider while the panes stack.
  Preserve selected dictation, text and audio lifetime during resizing.
- Use the shared Local Dictation sound-wave icon.

## Search-first shell follow-up (14 November 2026)

- The native window title is the only application heading. Search begins at the
  upper left; Record/Stop sits above Help in the navigation footer.
- Ordinary recording/connection status belongs at the bottom. Keep actionable
  global warnings prominent above content and settings-save errors visible.
- Settings search includes Recording shortcut behavior and its Hold, Press,
  release, toggle and push-to-talk terms. Revealing it must not change the mode.

## Shortcut heading refinement (14 November 2026)

- Enable uses the same 18-DIP bold text and vertical center as its shortcut card title.
  Recording-mode labels use the semantic theme foreground in Light and Dark.


## Approved next functions and quality evaluation (14 November 2026)

Status: implemented and deployed on 15 November 2026; acoustic activation remains gated.
See development/personal-tools-20261114.md for exact validation and rollout status.
The source baseline is b7c4cd62d72054e63c36b3c2f585f616b8752064.

- Personal dictionary: separate recognition hints supported by the actual local
  runtime from explicit exact corrections after recognition. Measure benefit and
  regressions on the same audio before enabling it. Preserve original transcripts.
- History search: search complete content, date and model, with Needs review,
  Text only and Inserted filters. Keep the existing combined History workspace.
- File transcription: History -> Import audio..., multiple files, a serial queue,
  progress and cancellation. Results belong in History. Preserve input files.
  Import must never capture a destination or automatically insert external text.
- Private dictation: decide privacy before capture/persistence and cover client,
  API, temporary files and recovery paths. Automatic incognito activation is a
  requested direction; the browser integration is not yet selected or verified.
  Window-title guessing is not an established privacy detector.
- Optional voice formatting: first measure current model behavior on the same
  samples. Separate natural punctuation from explicit formatting commands. Avoid
  duplicate formatting, preserve literal words, and retain original recognition.
- Silence/noise protection: agree and evaluate tests before changing recognition.
  Never blindly delete a phrase or legitimate repetitions from a transcript.

Peter accepted a 12-recording test plan: eight speech cases and four no-speech
controls, with three independent holdouts. He also explicitly requested reuse of
existing recordings, including keyboard, microphone blowing, children shouting,
office and household noise. Reuse suitable recordings, add an expanded noise
regression set, and request new audio only for missing coverage/clean holdouts.
Children/background voices can contain intelligible speech: do not assign an
empty reference based on their noise label. Do not split identical audio or
segments from one parent recording across tuning and holdout sets.

Keep private audio, labels, references and results outside Git. Historical model
outputs are not human reference text. Historical human intended/corrected wording
is not automatically a verified verbatim listening transcript. Existing assessed
recordings establish regressions, not a previously unseen holdout.

See development/personal-asr-test-protocol-20261114.md for the agreed evaluation
shape and explicit remaining reference/label limitations. The design proposal is
superpowers/specs/2026-11-14-history-import-and-personal-tools-design.md.


## Personal-tools candidate behavior (14 November 2026)

- History search covers complete original/current/archived manual text, dates and
  primary/verifier IDs, with case/accent-insensitive all-term matching. Local
  From/To dates are inclusive; invalid input retains the last valid filter.
  Model/status filters combine; selected identity survives filtering/clear.
  Show matching/total. Keep Search, Filters and Import in one compact header row.
- Import snapshots all source hashes and batch model/language/verification choices.
  Decode serially in memory, preserve input files, and keep results/partial text
  under existing protected History/recovery. Never capture a native destination,
  insert automatically, open completion Review popups or start audio devices.
  Check both advertised/session duration limits and receipt coverage; refuse
  over-limit files without truncation. Cancel awaits worker admission release.
  Preserve a per-source capture failure and show a safe, actionable reason for
  empty/oversize/changed/missing/unreadable files, decode/format failures, API
  availability/timeouts and result-saving failures. Keep raw exception paths,
  response bodies and transcript content out of error text. Retain partial text,
  earlier completed items, source bytes and serial cancellation semantics.
- New API normalization supports tested WAV/MP3/FLAC/M4A/OGG/Opus. Older API
  processes lack this endpoint: only standard 16 kHz mono PCM16 WAV can bypass it.
  Updating a client does not hot-load server source into an existing process.
- Private for next microphone recording is a one-shot controller choice consumed
  only after session ownership. Propagate it to language retries. Protected History,
  Review and pending stores refuse private documents; in-memory JSON clones retain
  the private marker. Private Review stays in memory with explicit discard/Exit
  warnings. Imports do not consume this choice and are blocked while it is armed.
  Offer selection among pending private transcripts (private, nonempty and not
  already inserted) by immutable ID, date/time and a short single-line preview.
  Selection alone does not open Review, insert text or persist settings. Keep
  the selected ID across refresh, fall back after removal, collapse an empty
  picker and disable opening during recording/application operations. The
  selector and its list stay in memory only.
- Personal dictionary entries autosave separately with current-user protection.
  Unsaved editor drafts survive main-window close/reopen in memory, including invalid,
  busy and storage-error cases; Exit asks before discarding an unsaved draft.
  Recognition hint and exact-correction activation remain off pending real runtime
  qualification and paired labelled evaluation. The deterministic correction
  implementation preserves originals/manual precedence and never recurses.
- Keep native microphone, playback, Codex/Outlook insertion, automatic incognito
  and acoustic-quality acceptance separate from synthetic/offscreen validation.

## History presentation update (2026-11-15)

- Use the full list-row width for the transcript preview. A 24 × 24 DIP delete
  action overlays the bottom-right corner only while the row is hovered or has
  keyboard focus. Give its circular background 25% transparency while keeping
  the glyph opaque. On direct button hover, keyboard focus or press, make the
  circle fully opaque; toolkit state layers must not make its fill transparent.
  Hide its pointer target when idle; retain confirmation and
  More → Delete for an alternative full-size action.
- The original separate History filter card is superseded by the compact
  popover behavior below. Keep search, Filters and import in one toolbar row.


## General and Windows startup (2026-11-17)

- Use exactly four main sections in Peter's selected order: General, Models,
  Dictation, History. General replaces the former Settings destination.
  Fresh manual launch opens Dictation. Record/Stop and Help remain available
  across all sections; History commands open the same persistent History panel.
- General contains Startup, Appearance, Dictation shortcut, Read aloud shortcut, History audio
  retention, and collapsed Advanced local-service controls. Retention remains
  in General as named in the explicit approval; preserve all existing warnings.
- Models manages installed/downloadable resources; active dictation and
  verification model roles remain beside the recording choices in Dictation.
- Dictation retains microphone, language, output, live, private and verification
  choices. Move personal dictionary and application compatibility into its
  collapsed Advanced area. Keep unsaved dictionary/error summaries visible
  when collapsed; preserve the dictionary activation gate and draft lifetime.
- Search uses the new categories and expands Advanced before revealing a
  selected target. Navigation, search and refresh never apply settings.
- Start with Windows is opt-in and current-user only. Display real registration
  state; only an explicit switch action changes the app's owned startup value.
  Do not mirror a JSON boolean, modify other startup entries or override Windows
  Startup apps controls. Preserve conflicting values and report read/write or
  readback failure without claiming success or leaking raw diagnostic details.
- Automatic --startup invocation opens only the tray client, never the main
  window or microphone capture. A duplicate startup invocation exits quietly.
  Manual startup retains the normal window and duplicate-instance notice.
  Connection initialization retains existing local API startup/readiness rules;
  enabling/disabling the switch does not stop, restart or configure any API.
- Preserve the current palette, native Material controls and compact rightmost
  help column. Verify through fake stores, synthetic documents and detached
  rendering. Real Windows logon, audio and native insertion acceptance remain
  separate from these automated checks.


## Compact History filters (2026-11-17)

- Replace the permanent Filters card with a small Filters button alongside
  Search dictations and Import audio. With no applied restrictions, neither a
  filter card nor an empty summary row consumes vertical transcript space.
- Open a distinct floating form for From, To, Model, Needs review, Text only and
  Inserted. Draft changes affect results only through Apply. Cancel, Escape,
  outside click, navigation and disposal discard the draft. Validation failures
  keep the applied query intact and show an inline explanation.
- Search text remains immediate and independent of invalid/unapplied filter
  drafts. Date boundaries remain inclusive local dates; model/status conditions
  retain their existing combinations and selected-identity restoration.
- Show the number of applied restrictions on Filters. Show removable chips only
  for applied conditions; From/To together form one range chip. Chip removal
  clears only its own condition. Clear filters preserves the current search text.
- Keep active chips in one horizontally scrollable row with Clear filters
  available beside them. The floating form never resizes the underlying History
  content. Preserve Material templates, readable theme surfaces, accessible
  action names and comfortable control targets.
- Explicit Apply/Cancel/Escape can return focus to Filters; outside dismissal
  must not steal the clicked target's focus. Close the popup on History exit,
  window unload and disposal. Popup editing never captures audio or a destination.

## Build and packaging safety (2026-11-17)

- On this PC, keep the installed client at D:\Git\Local-Dictation\app.
  Use separate run directories under D:\AI\build\Local-Dictation and
  D:\AI\build\Kubo-Note (2026-12-12). Build.ps1 publishes to
  BuildRoot\client-candidate. Deployment is separate. Refuse publication
  into the installed app. Apply the workspace storage limits only to
  optional development output. Never block dictation or user data writes.
- Keep build/publish output outside the checkout, configured-PC data/backend
  locations, and running clients' directories. Reject reparse aliases and stop
  if client identity cannot be checked. Never terminate a client to build.
- The legacy MSI is an obsolete installation pilot, not current distribution.
  Its fixed payload lacks Material Design dependencies. Fixture-based MSI
  contract tests do not certify current publish completeness or installation.
- Preserve the existing API processes, private data and startup registration
  during documentation/build work. Voice and native acceptance remain separate.


## Compact Review resizing (2026-11-17)

- Increasing the compact Review window height increases the usable transcript
  viewport, including whole-text editing. Do not cap the primary reader/editor
  at the former 100/110 DIP limits or cap the Review panel at 480 DIP.
- Keep main Close/Insert actions reachable. In a small window, scroll secondary
  wording/editing controls while preserving a usable text area. Keep original
  transcripts, draft saving, explicit insertion and focus behavior unchanged.
- Validate with detached WPF layouts and synthetic text; this does not certify
  native destination insertion or microphone/recognition quality.

## Dictionary usage follow-up (requested 2026-11-17, not implemented)

Peter requested per-rule usage counts for personal exact replacement pairs,
including preferred name/English spellings, disfluencies and deliberate text or
punctuation replacement/deletion. A replacement counter should report actual
rule applications, not claim that a recognition hint caused model output.

Current exact rules reject empty replacements and both activation switches stay
off pending paired evaluation. Counter persistence, counting unit and private
session behavior need a concrete design before implementation. Do not introduce
a blanket thanks/repetition blacklist: genuinely spoken content remains valid
speech. Any future deletion must be an explicit personal rule with its effect
clear to the user, preserve original recognition, and keep manual edits dominant.


## Review follow-up (2026-11-17)

- Open compact Review slightly larger by default: 620 x 680 DIP. Keep manual
  resizing and small-window controls working.
- Explicit Insert must preserve the selected external caret after Review
  interaction. Apply temporary native no-activation before the Insert mouse
  activation, and restore normal activation outside the available Insert button. Preserve process-integrity checks, original text, clipboard
  restoration and no-duplicate delivery guards. A previous rejected gesture
  interceptor is historical evidence, not an approved fix to reapply.


## Direct History insertion (clarified after af589a0)

- History shows Insert at cursor as the first primary button beneath the
  transcript, before Open Review, Copy text and More. Do not hide or duplicate
  it inside More. The action directly inserts highlighted transcript text, or
  the whole selected transcript when there is no highlight. After returning to
  the chosen window, a missing UIA text range allows a single guarded Ctrl+V.
  History shows an inline warning for a detected problem. A dispatched paste
  may finish without text readback and without a warning or insertion receipt.
  The History action requires one click after the user chooses the destination
  field.
- Return to the last external application and freshly validate its current
  editable field/caret before delivery. Observe only native window/process/class
  metadata in the background. Own windows and taskbar/desktop navigation do not
  replace the remembered application. Never read field contents while tracking.
- Snapshot and reserve the command before destination activation. Subsequent
  physical input, missing/replaced targets, denied activation or invalid field scope stop
  insertion and show an inline History result. Keep original Review/recording
  epoch behavior; History uses its explicit command cancellation and native-window
  guard so expected restored-focus events do not invalidate it.
- Reuse an independent memory-only text copy, including from already-inserted
  History entries. Preserve source text, choices and insertion receipts; do not
  create a saved History or private-review duplicate.
- Preserve late receipt carriers and active native work after caller deadlines.
  Pending acknowledgement blocks replay. Terminal unused attempts expire after
  two minutes; changing text/target retires only completed terminal attempts.
  Maintain clipboard restoration, privilege, field-identity and no-submit guards.
- Validate with synthetic controller/state tests and keep native destination
  acceptance separate. No voice tests or running API changes are included.

## Connections section

- Keep existing app, model, dictation and history destinations. Connections
  hosts the shared on-device speech service for transcription and synthesis.
  Reconnect and Start local API
  are visible on that page. The endpoint field is under Advanced and search
  can open it without applying settings.
- Put network Bridge status or approved HTTPS listeners at the right of the
  Bridge heading in Connections. Keep the last authenticated HTTPS contact
  in the status tooltip. Label an independently started Bridge Standalone
  next to its HTTPS address. Show pairing problems and available error details.
  Keep Start, Restart and Stop in one row at the minimum window width.
  Preserve full accessible names and the opt-in to start with Local Dictation.
  Use the existing tray for Bridge status and restart. Closing Settings
  keeps the managed Bridge running. Tray Exit closes its control pipe.
- Show the current Bridge activity in plain language for USB, Bluetooth,
  Wi-Fi and Google delivery. Keep the track visible when idle and put
  the right-aligned activity status below it. When active, show an indeterminate
  indicator with a glow using the current theme's accent. With Windows
  animations disabled, highlight the track with a static accent outline.
  Omit the glow in high contrast. Keep recording contents out of activity status.
- Use Kubo Note as the hardware card title. Place Enable Kubo Note
  and Open Note settings in one row below the heading, then the
  transcription model. The settings button requires Kubo Note to be enabled.
  Place Bridge controls and status underneath. Open the
  shared web settings from Connections and from the Note's Web Companion.
  Save the Note's display name and language on the device without changing
  its pairing identity. Use the saved name in Web Companion navigation,
  browser titles, question actions, and the shared Note settings.
  Provide an integration switch for Local Dictation-managed transports and
  access to the shared loopback API address.
  Preserve the paired profile's model by default. Let the user follow the
  main Dictation model or choose an installed Slovak-compatible ASR model.
  Apply the selected model to the next Pala transcription.
- Show the remaining Codex account allowance beside the saved Note name on
  Home when Kubo processing is enabled and usage is available. Save the choice
  of a five-hour or weekly window in Note settings. The five-hour setting
  falls back to the weekly window when necessary. Below the percentage, show
  five hour blocks or seven day blocks for the remaining time until reset.
  In the weekly view, elapsed days are low marks on the left and the time
  remaining is shown by tall blocks on the right.
  Right-align the pending recordings indicator before connection and battery
  status. Hide the percentage and blocks only when the full Note name and
  recording count need the header space. Carry both quota windows through
  the paired Home snapshot.
- Keep an SD-based task and event index and a separate durable recording
  queue. Bound task and calendar paging buffers. Preserve existing recordings,
  transcripts, tasks and completion state during index migration or repair.
  Home and recording remain available during routine index recovery.
- Show USB, BT or Wi-Fi while connecting for manual sync. Update the label
  on fallback. A displayed probe alone does not establish a connection.
  During a Bluetooth recording window, offer pending recordings before
  optional Home and weather requests. Keep settings and Home-only windows
  separate. A Google sign-in failure leaves transcripts on the Note and
  shows a sign-in hint with the waiting count.
- Align the Codex and three Google sign-in indicators in one column beside
  their buttons. Use the current theme's success, warning, accent and muted
  colors. Keep the shapes distinct in high contrast. Show a green check
  for verified access and a red cross for missing or denied access.
  Read local Codex CLI sign-in once when Bridge settings load and on
  **Check Codex sign-in**. Run this check independently of Google. A CLI
  timeout or unavailable executable leaves the result unknown.
  Distinguish a saved grant, work in progress and an inconclusive network
  check. Expose status details to screen readers and on hover. Check only
  the newly signed-in service after consent. Keep the explicit check for
  all three services and keep opening Connections local.
- Keep a manual sync request in the current awake session while its queue
  is being recovered. Holding REC during a sync takes priority over the
  active transport. Resume the interrupted item first and then include the
  newly saved recording. A restart clears the manual request and retains
  pending recordings.
- Show current and peak internal RAM and PSRAM under the Companion battery
  indicator and in Note settings. Include battery percentage in Note
  settings. Retain peaks over deep sleep and reset them on a reboot.
- Serve the Recorder settings menu locally through the paired USB or BLE Bridge.
  Report the same firmware, SD usage and pending transcription and delivery counts
  as the Wi-Fi portal. On paired USB, browse current and earlier months, read
  and download full transcripts, and play and download the original WAV from
  the Note. Measure archive latency and transfer rate on the target hardware
  before exposing audio over BLE.
- Provide Restart and Restart and check storage in Note settings. Both
  require confirmation on the Note screen. The upper button (No) cancels
  and the lower button (Yes) restarts. A full check validates index,
  queue, metadata and WAV headers and sizes, reports source defects, and
  can repair derived indexes. Show progress on the display and use previous
  measured runs for an estimate when available. A power cut ends maintenance
  mode and leaves an incomplete result. Recording resumes after a normal
  startup or the completion of a confirmed full check.
- Set **Weather location** in the shared web settings opened from Connections.
  Bridge uses the saved town, with an optional two-letter country code.
  Clearing it disables forecast updates. The automatic source is open.
- Manage Wi-Fi profiles and paired devices through the shared web page.
  Use USB or BLE from the PC, or the existing Wi-Fi Companion from a phone.
  Use the same page asset for all three transports. A phone app is optional.
  The Note centers WEB and keeps the battery on the right in Host mode.
  Check the battery once per minute and refresh when its displayed level
  changes. Volume buttons show a temporary five-bar overlay.
- Use one Note password for Wi-Fi Web Companion and interactive Bluetooth
  settings. Gate note listings, downloads, audio, Trash and settings behind
  an expiring session. Use the same current-password and repeated-new-password
  form on every supported connection. Give both new-password fields a green
  border while their nonempty values match. A paired local USB connection may set
  or reset the password with the two new entries. Machine authentication
  authorizes automatic Bridge transcription.
- Keep up to five independent pairings on the Note and show the list in
  the web page. Remove access through that page. Preserve the existing
  peer when migrating its pairing.
- Support first pairing by USB with physical confirmation on the Note, or
  by Bluetooth Secure Connections Numeric Comparison on both devices.
  The Note labels the upper button for confirmation and the lower button
  for cancellation. A short two-button press opens the Bluetooth window.
- Prefer the last available authenticated Bridge over Wi-Fi, followed by
  configured priority. Use each Bridge's own certificate and credential.
  If no Wi-Fi Bridge has a usable ASR service, try Bluetooth. A verified busy
  service can keep the recording queued. Recheck pending work when USB drops.
  Keep an already submitted organization request linked to its original
  Bridge for safe retries.

## Connected devices

- Develop Kubo Note (Pala Note hardware), its Bridge and Android companion,
  and DeskGadget in this checkout alongside Local Dictation.
- Use the paired Bridge for local transcription. Preserve TLS identity and
  per-device authentication. Keep offline recordings recoverable until
  transcription succeeds.
- Open the ordered set of optional display pages with a short upper press.
  Note settings fixes Home at the bottom and shows the upper-button sequence
  from bottom to top. Tasks, Events, current month, next month, and month after
  next each have a separate enable switch and position. Skip
  disabled pages, preserve paging through Tasks and Events, and return
  Home after the last view or a lower tap.
  Queue at least eight independent clicks during slow rendering and
  execute one action per click in the order pressed, even when alternating
  the buttons or wrapping page navigation through Home. Apply the same
  ordering to volume controls in Web Companion. A new press on the other
  button ends a released tap sequence. Fresh Home gestures on one button
  still use the normal single-, double- and triple-tap rules. Filter contact
  bounce before it takes space in the queue and keep accepted input if it
  fills. Pairing and other explicit confirmations still require new input.
  Holding the upper button on these pages starts a recording.
- Set a persistent idle sleep timeout of 1 to 99 minutes for Home and
  Web Companion. Default restores 1 minute on Home, a 3-minute budget
  with queued work, and 5 minutes in Web Companion. Finish an active stage
  before sleeping and leave unfinished recordings recoverable. After a Bridge
  accepts audio, use the remaining synchronization window for transcription
  and delivery. A handoff alone does not end the scheduled sync.
- On awake Home, one lower tap opens Events when enabled, two lower taps
  play the weekly briefing, and holding the lower button asks Kubo.
  Three lower taps open the aquarium. Three upper taps request recording
  synchronization in every timing mode. Keep upper-button taps made after
  releasing a recording through WAV finalization and the saved-screen and
  Home refreshes. Process the buffered gesture before automatic sync starts.
- Persist the recording sync timing in Note settings. Offer immediately on
  wake, after recording, before sleep, and manual only. Default to before
  sleep. Start the before-sleep attempt when Home reaches its idle timeout,
  allow up to two additional minutes to start stages, and finish an active
  stage safely. Use the same schedule for automatic Wi-Fi, USB and Bluetooth
  recording transfer. Finish classifying gestures before starting background work.
- Calculate month grids offline from the Note's local date. Show ISO week
  numbers and highlight today on the current-month page.
- Move removed memories and their SD-card files to Trash. Offer a separate
  Trash page from Web Companion Home with memory cards, browsing, and
  restore. Exclude Trash items from active notes, search, export, and
  processing. Require explicit confirmation to empty Trash.
- Keep memories in Trash for 90 days by default. Allow changing retention
  in Note settings from 1 to 3650 days. Apply retention from the time the
  memory was moved. Run expiry when the Note is awake and has a valid clock.
- Keep pairing material, credentials, user data, firmware images, and device
  backups outside Git. Track physical acceptance separately from builds and tests.
- A lower-button wake checks the recording queue. Try a paired USB data
  connection first, then the paired Bridge over Wi-Fi, then Bluetooth LE
  when the Wi-Fi Bridge is unreachable. Existing pairing is sufficient
  for the automatic connection. A busy local service keeps recordings queued.
  Both BLE peers contribute fresh connection challenges and authenticate each
  other with the existing pairing token before exchanging recording data.
  Require BLE v2 on both peers.
  Identify connection attempts on the Note as USB, Wi-Fi or BT.
  During Bluetooth discovery, advertise the current Note display name with
  `-Note` appended, for example `Kubo-Note`. Bridge selects and
  authenticates its peer using the existing device identity.
- While Local Dictation is running, transcribe USB and Bluetooth recordings
  through the local service and return each transcript to the same SD note.
  Use authenticated binary notifications to transfer audio when both BLE
  peers support them. Keep the legacy BLE download available for older v2
  peers. Preserve the source WAV and retry an incomplete transfer from the
  recording queue.
  Align the battery icon in the upper right on Home, Web Companion, and
  the recording sync screen. Use an exclamation mark in the empty icon
  at 10% or less.
  Release the COM port between checks so Pala can sleep normally.
- On USB, accept a complete settings frame and finish replies that end on a
  64-byte packet boundary without waiting for another command. Retry an
  expired authenticated challenge once with a new nonce. Do not replay a
  write or delivery to recover a handshake.
- A disconnected Bluetooth session must release waiting transfers and leave
  unclaimed settings requests for the next authenticated session. A short
  USB check may delay a ready Bluetooth transfer by up to one second.
- During manual sync, a failed Wi-Fi Home request must yield to the next
  available transport without waiting for name, holidays or weather.
  Keep Workspace pending when the paired Bridge is unreachable. Use a
  shared 12-second budget for idle Wi-Fi metadata and give REC priority.
- Deliver each plain personal dictation to the configured Google General
  list or document as a separate entry with the complete original text.
  Peter's personal Note sends ordinary dictations, including work-related
  topics, to the Google Tasks list **Kubo notes general**. A dictation
  beginning with "Poznámka" follows General unless it names a destination.
  Bridge settings offer **Kubo processing**. Off permits local transcription
  saved on the Note. On enables organization and configured Google delivery
  using the user's Codex CLI and Google authorizations.
  Keep the approved dedicated Google destinations for explicit commands.
  A calendar command follows the appointment confirmation flow.
- Use short Google Tasks dictations as their own title. For longer
  dictations, select a compact topic title locally and retain the
  complete transcript in the task details.
- Keep the home screen status row at the top. Center the count of
  recordings awaiting transcription and the seven-bar sound-wave mark
  together. Use a static monochrome mark on e-ink. Hide both at zero.
- Use the slot beside the battery for the sleep lock in deep sleep. On wake,
  clear it until paired Bridge communication succeeds. Then show the latest
  verified Wi-Fi, USB or Bluetooth transport for that wake.
- Open the offline aquarium with a quick lower-button triple press from Home.
  Preserve Home's one-press agenda, two-press daily briefing and hold to
  record. Inside the aquarium, use upper once for a flake, lower once for
  current, and upper twice or inactivity for the closing scene and Home.
  A lower double press scrolls to a torch coral with long tipped tentacles.
  A second lower double press travels back to the shorter-tentacled anemone. Feeding, current
  and hiding work at both locations. Classify clicks using their original
  timestamps. Keep up to eight
  recognized commands in order while another animation plays.
  Show the clownfish peeking, swimming calmly between actions, and hiding
  headfirst before its final peek. Bend the anemone polyps in the direction of
  the current and let them straighten as the water settles. Keep the aquarium
  independent of transcription and delivery.
- Label the left Home column Open (Otvorené in Slovak). Show the list icon
  before the number of unfinished items in the Google Tasks list configured
  as the default destination. Show 0 when a read verifies that there are no
  open tasks, including when transcript delivery is paused. Show a dash when
  the count is unavailable. In the right column, show a stopwatch before
  the pending count while dictations await confirmation. When the queue is empty, show a check mark, Delivered
  (Doručené in Slovak), and the last confirmed local delivery time. Show a
  plain Google label and a dash when that information is unavailable.
  After a Bluetooth sync,
  check for confirmation automatically over the paired Bluetooth connection
  while Home still shows a pending delivery.
- Keep Home at the bottom of the display-pages settings and let the user
  choose whether tapping past the top page returns Home or stays there.
- Offer Wi-Fi first or Bluetooth first for wireless recording sync.
  Let the user enable Wi-Fi and Bluetooth independently on the Note. Both
  start enabled on existing devices. Turning off a radio keeps its pairing or
  network profiles and closes any settings connection using it. USB can always
  be used to turn either radio back on.
  Give USB priority in both modes and preserve Wi-Fi for operations that
  require the paired Bridge's HTTPS API.
- Use the Companion idle timeout while Note Settings has an authorized session.
  Renew the timeout when the user opens, edits, or scrolls the active Settings
  page. Allow the same paired Bridge to reconnect over BLE during that timeout.
- In Note settings, place **Wireless connections** first, then
  **Sync connection priority** and **Wi-Fi networks**.
- In Local Dictation, place the Kubo processing model and reasoning effort
  selectors on the same row.
- Between the status row and delivery counters, show weather and Moon
  first, then the calendar heading, then the weekly date strip. Leave
  equal space from the upper divider to the weather and from the date
  strip to the lower divider. Center the heading between the weather
  and the date strip. Highlight today and keep the thin separator
  before Saturday.
- Keep the abbreviated English weekday at a consistent bold size in the
  center of the heading. Keep the month on the left and the ISO week on
  the right. Shorten CW to W when spacing requires it.
- Show the forecast icon and today's low and high for the configured town.
  Use the space above the smaller month label for the forecast icon. Keep
  clear space around the temperatures and date heading.
  Calculate the Moon phase from the device clock. Cache up to seven days
  for the configured town and refresh during paired USB or Bluetooth
  synchronization even when transcription is busy.
- Put **Holiday country** next to Weather location in shared Note settings.
  Default to Slovakia and include Czechia. Use each country's statutory
  non-working holidays and apply year-specific exceptions.
- Sync the holiday dates for the current and next year to Note and persist
  them for offline use. Look up complete dates across month and year
  boundaries. Include the prior year's final days for the New Year week.
  In the monthly calendars and the weekly strip on Home, show the day
  numbers in bold for holidays. Keep the black highlight for today.

## Kubo Note RC19 recovery

- Keep Bluetooth and Wi-Fi from competing for internal memory. On handoff,
  preserve pairing, refuse an active owner and check internal memory and
  contiguous buffer space. Keep the other radio available on a later turn.
- Reuse HTTP handlers between Companion sessions. Clear session access and
  pending confirmations on each entry. Report a storage outage separately
  from a missing archive item. Skip legacy agenda scans on recorder firmware.
- When the Note stops responding, allow a local emergency restart after
  holding both buttons together for at least 15 seconds and releasing both.
  Keep normal Bluetooth and three-second Companion gestures available.
- Monitor progress independently during restart-safe work. Allow a single
  automatic recovery after 90 seconds without progress in a monitored
  operation. Keep manual recovery available after that boot.
- Protect recording, pending audio publication, storage writes and USB card
  ownership. Never treat a reset as evidence of a successful delivery.

## Kubo Note RC20 · USB recovery and delivery reliability

- Complete a USB response when the driver temporarily refuses its final
  delimiter. Bound retries and never resend the response or execute the
  command twice.
- Keep an interrupted Workspace upload separate from the next command.
  Verify the signed generation before restarting the upload. A second
  interruption must leave the next paired connection usable. Never
  acknowledge a partial upload as a successful refresh.
- Give the Windows watcher time to reconnect after closing an
  interrupted manual Workspace upload. Keep the retry window bounded
  to 2,400 ms. Ordinary probes cannot extend it. Preserve REC priority,
  cancellation, sleep deadlines and Bluetooth operation.
- Test normal intake on all three transports, interrupted transfers,
  Bridge restarts and provider outages. Preserve accepted audio and
  ownership. When a remote write has an unknown outcome, keep the
  receipt pending until the original result can be verified.
- Leave the grey production Note on RC19. Use the white development
  Note for RC20 fault injection. Keep simulated delivery tests separate
  from physical recordings and long-duration acceptance.
- Accept both 2.0.0 and 2.0.0-stage3 as final recorder version labels.
  Keep trial and diagnostic profiles separate and reject downgrades.

## Kubo Note RC21 · recording, calendar and offline recovery

- Qualify RC21 first on the white development Note (16A8) with its
  separate pairing. Deploy only the regular RC21 image to the grey
  production Note (B128) after approval. Preserve all recordings,
  deliveries, pairings and settings on both devices.
- When an Ask Kubo answer finishes, keep listening for a new REC press
  through the final buffered audio writes. One press starts recording.
- Check the clock before presenting Calendar alternatives and before
  committing the choice. Ask for explicit confirmation if only one
  future appointment is left. Keep unresolved plans pending.
- Keep a usable paired Calendar and Saved items snapshot when a stale
  update arrives. Indicate offline status without extending its lifetime.
  Denied access still clears the cached view.
- Avoid invented transcripts from long, quiet stationary background noise.
  Keep attenuated speech and pauses between utterances. Limit this change
  to the local Note transcription input. The archive, WAV checksums and
  durable intake receipts continue to use the original audio.
- After a delivery, let the second HELLO for a USB journal read wait up
  to five seconds. Keep the first probe short and never replay a write
  or resubmit a recording in order to read the journal.
- Use only an explicit paired diagnostic USB request on the white Note
  for synthetic capture. Both radios must be off. Restrict the transfer
  to the verified test recording. Keep real provider tests separate.

## Kubo Note RC22 · recovery and transfer reliability

- Use the white development Note (16A8) for RC22. Keep the grey
  production Note (B128) on RC21. Preserve the existing queues, device
  access policy, pairing, recordings and normal sync preferences.
- Return to Home after an idle USB sync ends, including a change from
  After recording to Before sleep. Leave an active transfer, manual
  refresh or REC input in control of the display.
- Report bound HTTPS listeners to Local Dictation before advertising
  them over mDNS. Avoid a reverse lookup on listener startup and retry
  status publication briefly if a Windows reader holds the old file.
- Exercise recovery after loss of a link, Bridge or local transcription.
  Retain received audio and committed transcript parts. Parallel retries
  of the same recording must produce a single confirmed destination item.
- Restrict synthetic long recordings to the same diagnostic device and
  access checks as short test clips. Use the actual five-minute part
  boundary. Keep device results, provider simulations and elapsed-time
  endurance tests distinct.

## Follow-up for the next Kubo Note build

- When the user opens Web Companion with Wi-Fi disabled, show a plain
  status message on the Note that Wi-Fi is off. Point to the Wi-Fi setting
  where guidance is needed, including in the companion settings.
- Place **Enable Wi-Fi** in **Wi-Fi networks** and **Enable Bluetooth**
  next to the Bluetooth pairing controls. Keep each switch accessible when
  its radio is off.
- Use the same theme for the Note sign-in screen and the rest of the Note
  settings and Web Companion pages.
- When the user submits a password in Bluetooth Settings or the Wi-Fi Web
  Companion, replace the sign-in form with a Material progress indicator
  labeled **Signing in…** until the request completes. Use the Note theme
  and respect reduced-motion preferences. Restore the form with the error
  on failure. Open the authenticated view on success.
- Use the Local Dictation waveform as the browser tab icon for Help,
  Note settings, sign-in and the recording archive.
- At an estimated battery level of 10% or less, show an exclamation mark
  inside the empty battery icon to indicate that the Note needs charging.

Retest sign-in over Bluetooth with Wi-Fi disabled and USB disconnected.

## Pala Note recorder-first rework · 2026-11-25

- Resume interrupted recorder delivery per action. The original Bridge can
  send an action it has never attempted. For an unknown provider result,
  retain the transcript and require a verified receipt or explicit adoption
  of the existing task. Confirmed delivery survives cleanup and reboot.
- Wake with the lower button and accept an upper REC hold during startup.
  Capture audio ahead of archive IO, radio and display work.
- Once the microphone has queued its first PCM block, prepare the REC image
  even during a Home refresh or a slow first WAV write. Keep the image being
  sent to the panel stable through its previous-image update. Preserve the
  queued button edges and arm prompt answers after the matching image has
  completed its refresh.
- In Stage 3, show a steady localized recording label, a blinking dot, the
  battery state and an elapsed timer. Use NAHRAVAM for Slovak. Start at 00:00
  and share one periodic refresh for the timer and dot at each multiple of
  five seconds of captured audio. At five seconds, offer LOCK on the lower
  button and confirm a successful lock until capture ends.
  Releasing the starting hold keeps a locked recording running. A fresh
  press of either button stops it. Earlier lower-button presses mark moments.
- Keep one recording ID through five-minute mono WAV parts, including a
  month change. Transfer parts with checksums and preserve one full transcript
  in the archive. Long transcripts can use a short preview for Tasks.
- In Stage 3, acknowledge each recording part once the paired Bridge has
  validated it and durably stored it for transcription. The Note can return
  to Home after transfer, including for an hour-long recording. On the next
  sync it checks the same recording ID, part index and checksum and retrieves
  any completed transcript without resending acknowledged audio. Resume
  pending work across Note or Bridge restarts. Keep the archive audio on the
  Note and commit one full transcript for the recording.
- On Stage 3 Home, count only recordings still awaiting complete audio acceptance
  in the header. Hide the header count when it reaches zero.
- Count a recording as Waiting (Čaká sa) from durable acceptance of its
  complete audio through confirmed filing. Keep this state across sleep,
  interrupted transfers and restarts. Show the last delivery time once the
  recorder has established that the waiting count is zero. Use a dash while
  the SD queue or its evidence cannot establish the count.
- A manual triple tap resumes an accepted recording by ID and checksum.
  A Wi-Fi-first Note can collect results while awake within the ordinary
  Home sleep budget. Refresh the selected list's Open count after delivery.
  Keep a bounded diagnostic journal on the Note for paired USB/Bluetooth
  readback, using recording IDs, phases and reason codes only.
- On release of a normal REC hold, queue a visible Saving state as soon as
  the microphone stops. Use a large centered floppy disk, a localized
  caption underneath and the Home battery indicator at the upper right.
  Storage may still be draining buffered PCM.
  A successful archive can replace a pending Saving image. Display Saved
  only after the recording and its metadata are durably committed.
- Accept a new normal REC hold while the previous WAV is saving. Start its
  own PCM buffer at hold qualification and preserve its release and markers,
  even when the writer can only start draining it after the user lets go.
  Show a small previous-save indicator during the new recording and clear it
  when the preceding save completes. Keep ordinary success feedback from
  interrupting the next recording.
- During an Ask Kubo spoken answer, one REC press stops playback and starts a
  normal recording with that same press. Start the microphone as soon as
  playback releases the codec. Keep the regular release-to-save and hold-to-lock
  controls. Verify that the saved WAV contains the first word spoken after REC.
- Keep time-sensitive peripherals independent of slow consumers. Interrupts
  capture edges, count overruns and wake tasks. Use DMA for sample streams
  and bounded worker queues for blocking peripheral I/O. Size buffers from
  the incoming rate, measured service gaps and available RAM of the required
  type. Preserve ordered PCM, input and storage events across consumer stalls.
  For disposable sensor and display updates, keep the newest valid value.
- Supply a timestamped battery reading to every screen and settings caller.
  While awake, take one calibrated sample about every 50 ms and average up to
  ten valid samples in the preceding half-second. Show an unknown value when
  the window has expired.
- On two-choice Note prompts, use one row per physical side button when
  space permits. Align the upper choice with REC and the lower choice at
  the nearest visible point to the lower button. Calendar choices must show
  the complete start and end of each proposed interval. Group a shared date
  above the options and show both dates when an interval crosses midnight.
- Keep WAV and local transcripts in monthly folders on the Note's SD.
  Synchronize the hardware clock from paired Bridge UTC over USB, BLE or
  Wi-Fi and check the RTC readback. After deep sleep, new recordings use the retained time.
  Use the same recording queue, delivery receipts, retry rules and Workspace
  refresh over all three transports. Three upper-button taps from Home must
  fetch current Saved items and Agenda, including with an empty recording queue.
  Use a durable audio queue and a separate pending-delivery state.
  Another paired Bridge can use a confirmed transcript and its original
  destination. Keep Bridge audio transient.
- Open Web Companion at Settings and show SD utilization alongside battery
  and RAM. Provide a monthly archive with playback, WAV download, logs,
  transcript export and explicit month deletion with pending counts. Open
  each available full transcript in a readable page with a TXT download.
  Stream the text in bounded chunks and keep REC preemption active.
  Offer month browsing, the full transcript, playback and TXT/WAV downloads
  in Local Dictation over paired USB and Bluetooth. Show a short warning
  about transfer speed on Bluetooth. Keep password protection active through
  the archive page, media requests and reconnects.
- Put the Note card first in Settings. Use Note and Bridge as the default
  hardware and service labels. Configure the Bridge display name, forecast
  location, holiday country and delivery in Local Dictation Connections.
  Keep the Note's pairing, Bridge preference order and fallback address in
  Note settings. Show the Bridge display name throughout USB and Bluetooth
  pairing. While the Note connection is busy, show a waiting status and
  retry the read automatically. Reveal the device settings on success.
  Recorder transcript delivery routes saved text to configured Tasks lists.
- On the development recorder, a paired USB maintenance command can hand
  the SD card to the PC as a mass-storage disk. Finish outstanding recordings
  before handoff. Safe ejection returns the Note to recording. A one-shot
  service boot can expose the card after power loss before recorder recovery.
- Preserve the original sleep defaults of one minute on Home, up to three
  minutes with queued work and five minutes in Web Companion.
- On the home LAN, the Recorder advertises Web Companion under its saved
  device name via mDNS and displays the local hostname and fallback IP.
  Renaming takes effect when Companion next opens.
- Require a password by default for Web Companion and Bluetooth settings.
  Allow the owner to turn the requirement off or back on over paired USB.
  Preserve the saved password and wireless Bridge pairing.
- Source Saved items and Calendar from the connected account. Calendar combines
  scheduled Tasks and events from the primary Google calendar. Show a labeled
  offline snapshot for up to 24 hours. Workspace MCP read access requests
  only Tasks read access and Calendar events read access. Ask Kubo can search
  the web and read tasks on request. Account writes use dictation and sync.
- Recognize natural spoken public questions, including Slovak question forms
  such as "Aká", "Aké", "Ktorým" and a leading "Kubo, povedz mi". Send only
  the question to public search. Keep personal task reads separate and never
  fall back to web search for private requests. Speak a short answer without
  Markdown or URLs. A held REC press takes priority during transcription,
  web search and playback. Bound network waits and reject incomplete replies.
- In Windows Connections, allow enrollment and repair of the dedicated read-only
  Workspace grant. Verify online access to the paired Note's selected list and
  primary calendar before replacing the grant. Show its status separately from
  Tasks and Calendar delivery sign-in, even when transcript delivery is off.
  Show confirmed sign-in failures above Advanced in Connections, name each
  affected Google service and link to its sign-in controls. Reading the local
  status must not trigger an online check or treat a saved grant as verified.
- Open the enabled monthly overviews with the upper button on Home, then
  advance to Calendar and Saved items. The lower button opens Saved items
  directly from Home.
- Refresh Home from an available paired Bridge on an upper triple tap.
  This includes Codex allowance, open tasks and weather with an empty queue
  and with transcript delivery or local transcription unavailable.
  Keep the last completed manual check and its local time on Home through
  sleep and wake. Show Refreshed whenever the paired Bridge supplies a
  valid reply, including unchanged values or a reply with only one field.
  Keep the prior value of any omitted field and show Error if communication
  fails. Use a dash when the completion time is unknown. Pending recordings
  temporarily take priority. A new delivery replaces the manual result.
  A background counter refresh preserves it.
- On Home, show a stopwatch before the count of completely transferred
  recordings awaiting transcription or filing. Show the list icon before
  the separate open task count. Show
  the latest verified delivery time when the queue is clear and it is the
  latest Home event.
- Route an explicit, unambiguous future appointment to the configured Google
  Calendar with its requested alert. Preserve a locally saved transcript if
  the start is ambiguous or provider delivery is unconfirmed.
- Use the configured AI model to title long saved notes. Keep the details
  and reuse the title if delivery is retried.
- Keep purchase items free of internal delivery codes. Merge known forms of
  the same spoken product, including “šunka” and “šunku”. An uncertain
  provider write cannot be retried as a second insert.
- Persist the last paired Workspace agenda and Saved items snapshot on the
  Note SD card. Restore it after wake and retain the paired identity and
  update time. Refresh on the upper triple tap or recording synchronization.
  Opening either screen uses the cached snapshot. A failed fetch keeps the
  prior snapshot and displays its offline state. Cached data expires after
  24 hours and is usable only while its Bridge remains paired.
- Start a fresh archive after Peter completes sync on the old device.

The [recorder-first design](superpowers/specs/2026-11-25-pala-note-recorder-design.md)
supersedes the earlier full local archive and agenda-index requirements for
this branch. The [implementation plan](superpowers/plans/2026-11-25-pala-note-recorder-rework.md)
tracks work and qualification.

### Recorder Calendar date choice, 2026-12-03

For an overnight relative date requiring clarification, show the valid concrete
dates on the Note through the existing upper/lower button choice screen. If
only one candidate remains valid, require explicit confirmation of that date.
Carry the question over paired Wi-Fi, USB and Bluetooth. Save the selected
Calendar plan with its original recording before claiming a provider write.
Timeout, interrupted input, transport failure, and an already elapsed date
keep the recording pending. Retry a saved choice without regenerating it.
Record date_choice_required in the Note diagnostic journal.
