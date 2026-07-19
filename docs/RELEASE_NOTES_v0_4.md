# Human Mode v0.4.0 — Build Week release candidate

Human Mode v0.4 keeps the controlled demo as the clearest product review and adds a bounded, read-only Chromium extension pilot. The extension is not a general browser agent and is not proof that Human Mode works on arbitrary websites.

## Release status

```text
release_candidate_ready: true
public_build_attested: true
public_gallery_ready: false
competition_entry_go: false
```

These values describe the final public two-commit release branch. The first two remain true only while `python scripts/validate_publication.py --verify-receipt` passes at public HEAD. Gallery readiness and competition eligibility remain false because media, Session ID, manual review, and the Quebec response are separate checks.

## Ready to review

- A controlled 12-scene guided demo whose minimum scene times total 90 seconds; spoken playback can take longer so sentences finish.
- ClearStep, Focus, and Trust views for the made-up transit task.
- Source-linked steps, required and optional information, local help preview, final review preview, Task details, and a clearly made-up website report.
- Complete visible captions, user-started browser narration, mute, pause, previous, next, and stop controls.
- A PicturePath concept preview kept outside the primary judge tour and clearly marked as not child-tested.
- A Chromium Manifest V3 extension with user-started exact-origin permission and no global content script.
- Read-only page capture that omits field values, checked state, hidden controls, query strings, and URL fragments.
- Temporary source highlighting only after an explicit user request, with a matching remove control.
- Stable source links and IDs, bounded native choice groups, and fail-closed checks for unclear or oversized task areas.
- Versioned supported-site profiles that can narrow a safe capture but cannot add meaning, permissions, values, or actions.
- An isolated loopback service for development and the bounded pilot, with exact local-address and protocol-version checks.
- A clearer extension side panel with one-step ClearStep, Focus, and Trust views, local narration, narrow-panel reflow, and reduced-motion support.
- A documented production-topology proposal that prefers an extension-local deterministic compiler; the proposal is not yet accepted or implemented.
- A two-commit public release process in which a clean source commit is followed by a receipt-only attestation commit.
- **234 automated tests** and **8 generated schemas**.

## Codex and GPT-5.6

Codex helped implement, test, review, and document the typed core, controlled demo, extension boundaries, privacy gates, source links, responsive UI, narration lifecycle, and release checks.

The optional GPT-5.6 integration is a wording-only showcase path. Deterministic code owns fields, meaning, required and optional state, authority, source links, and verification. Model output cannot create website actions or change what the task means. No external API key was authorized for a current live smoke test, so the public demo runs with deterministic wording and without credentials.

## Privacy and authority boundaries

- Live compiled steps keep `action_id=null` and `metadata.read_only=true`.
- The extension cannot click, fill, submit, purchase, pay, delete, sign, navigate, or send communication.
- It does not request history, tabs, cookies, web requests, downloads, clipboard access, or native messaging.
- Arbitrary website access remains optional and is requested for the exact origin after the user chooses **Make my view**.
- The only allowed page change is a reversible source highlight requested by the user.
- The controlled demo does not contact a supporter, submit an application, send information, or buy anything.

## Important limitations

1. **Every current live map is a candidate.** The extension may notice a website task-guide link, but it does not fetch or verify that file yet. Inferred steps may be wrong and must be checked against the original page.
2. **No arbitrary-web claim.** The scope gates cover many known failure shapes, not every website, browser, iframe, shadow tree, or changing app.
3. **The latest extension source still needs a true unpacked-extension rerun.** Earlier synthetic and public-page evidence predates later hardening.
4. **The Bank profile is Untested.** It must display **Untested page — draft to check** until a current profile-aware preflight and current unpacked-extension journey pass.
5. **The GPT-5.6 path lacks current live API evidence.** It remains optional and off by default.
6. **PicturePath is a concept.** It still needs co-design and observed testing with children and caregivers.
7. **The normal-Chrome review is pending.** Voice quality, keyboard use, panel layout, and the latest unpacked source still need an operator check in the recording profile.
8. **Visible page text can contain personal information.** The pilot must remain on public, no-login pages even though form values and checked state are never read.
9. **The loopback service is not the accepted consumer architecture.** The proposed extension-local replacement still needs explicit architecture and privacy approval plus parity, performance, no-network, update, and rollback evidence.
10. **No effectiveness or compliance claim.** ClearStep still needs co-design and validation with intended users, and Human Mode does not claim automatic accessibility compliance.

## Submission blockers

- Final clean full validation and source/attestation receipt.
- Public repository content and working review instructions.
- Final public video, complete audible review, current thumbnail, and URL.
- Primary Codex Session ID from `/feedback`.
- Written eligibility or permitted-public-gallery confirmation for a Quebec resident.

## Rollback

Revert the release-candidate source commit. If an attestation receipt has already been created, revert its following receipt-only commit as well. Any later source change requires a new clean source commit, full validation, and new receipt; never edit the receipt by hand.
