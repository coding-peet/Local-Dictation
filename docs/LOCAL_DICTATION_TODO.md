# Local Dictation backlog

These are proposals for the Windows app. Prioritize reliable everyday dictation
and the personal dictionary before expanding profiles or onboarding.

## 1. Verify insertion reliability and completion time

- [ ] Run fresh microphone sessions in Outlook, Codex and WhatsApp. Include
  destination changes, speech pauses, repeated dictation and unconfirmed
  insertion. Verify that the transcript remains accessible and the status
  explains what the user can safely do next.
- [ ] Measure time from Finish to confirmed text in the same destination, with
  cold and warm models. Record the model, delivery mode and failure cases.
- [ ] Use the same recordings and destination apps for any TypeWhisper
  comparison. Measure accuracy and latency before drawing conclusions.

## 2. Qualify the personal dictionary

- [ ] Qualify recognition hints and exact corrections on paired recordings
  before enabling them. Include Slovak dictation with project names,
  components, people and English technical terms.
- [ ] Consider adding explicitly confirmed corrections from Review and showing
  how often a rule was actually applied.
- [ ] Include quiet speech, pauses and background noise in the paired evaluation
  to detect missing words and false text.

## 3. Explore application profiles

- [ ] Prototype overrides for language, model and delivery mode per application,
  with the active profile shown in the recording banner. Start with Outlook,
  Codex and one chat app.
- [ ] Consider web-domain rules or post-processing after validating that the
  basic app profiles help in daily use.

## 4. Improve setup for new users

- [ ] Qualify a supported Windows installer and a recoverable update path.
  Verify upgrade, rollback and preservation of existing settings and History.
- [ ] Add a first-run checklist from microphone selection and model readiness
  to the user's first confirmed insertion.
