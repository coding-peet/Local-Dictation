# Bridge discovery and display name implementation plan

**Goal** — Let the owner edit the existing shared Bridge display name in Local Dictation and identify its automatic address and authenticated contact state.

**Architecture** — Reuse the paired mDNS identity and TLS trust, the existing listener reconciliation and shared note-bridge-preferences.json. Keep the display name independent of the legacy PalaBridgeName property, which currently names the Note. A bounded local Python command performs the name-only update through the existing preference writer.

**Tech stack** — Existing WPF client, .NET 10, Python Bridge, zeroconf and firmware TLS client.

**Spec** — Scheduled user instructions for automation autodetekcia-a-n-zov-pala-bridge on 2 December 2026.

## Constraints

- Canonical checkout only, preserve unrelated dirty files and running applications.
- Preserve hostname, certificates, pairing, credentials, weather and holiday preferences when renaming.
- Keep existing network and firewall configuration. Hardware IP switching requires a later physical trial.
- Build a candidate and run targeted tests. Firmware deployment, commit and push are outside this run.

## Tasks

- [ ] Reproduce approved-address reconciliation and TLS trust across endpoint changes using existing local tests. Extend with display-name/two-Bridge compatibility cases.
- [ ] Add a name-only local command using the existing shared preferences. Serialize preference updates across processes.
- [ ] Add an editable Bridge name, read-only technical address and visible authenticated-contact status to Connections. Keep user drafts during refresh, bound save work and report save failures.
- [ ] Verify name updates preserve pairing and other preferences, older installations, malformed values and concurrent writers.
- [ ] Build/test the candidate client and render targeted WPF checks without opening the installed app.
- [ ] Record the result and physical-test limit. Retire this one-time automation after delivery.
