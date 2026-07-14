# Human Mode v0.4.0 — Live Page Adapter and Codex Handoff

## Delivered

- Unpacked Chromium Manifest V3 extension with explicit normal-Chrome setup instructions; opening the demo does not install it.
- Explicit per-origin permission request on user action; no global content script.
- Redacted `LivePageSnapshot` contract.
- Deterministic live-page-to-ActionGraph compiler.
- Seven page checks for every live compilation.
- Source-linked ClearStep, Focus, Trust, and PicturePath renderings.
- Exact source highlighting on user request.
- Optional GPT-5.6 wording pass with deterministic semantic re-verification.
- Synthetic unknown-page fixture and visual browser evidence.
- True unpacked-MV3 proof in a fresh Windows Playwright Chromium profile against a mapped synthetic non-local origin.
- Dated exact-page proof on the Bank of Canada currency converter: toolbar launch, exact-origin permission, ClearStep and Trust renders, complete scope fingerprint, reversible **To** highlighting, 0 field values read, and 0 website actions used.
- Exact active-origin permission evidence, seven absent privacy canaries, seven passing checks, and thirteen read-only steps with `action_id=null`.
- Extension-owned source highlighting that is visible on request and removable from the same side-panel control.
- One clearly labelled main-content task area per live read, with navigation, banners, footers, links, inert content, hidden content, and zero-size controls left out.
- Fail-closed handling for tied task areas, enabled controls without clear labels, and selected areas over 40 controls.
- A plain count-only side-panel summary saying one part of the page was checked, with page items included and left out, without changing the API snapshot schema.
- Two additional JSON Schemas.
- Plain-language regression checks for the adult UI and a separate short PicturePath vocabulary.
- A deterministic guard that rejects technical, overlong, or false-action model wording.
- Index-bound publication scanning, byte-stable generated artifacts, and a version-2 source/attestation receipt workflow.
- Operator-reviewed public UI with a 12 px minimum for meaningful secondary text, tested 125% and 200% reflow, and no horizontal page overflow.
- View selection limited to Easier view, while the selected view persists when inspecting Task details, For websites, or About.
- Complete chunked step reading with a Stop control, plus user-started guided-demo narration with captions, mute, pause, previous, next, and silent fallback.
- Made-up website-team totals clearly say that no activity was collected or sent; primary AI and built-in-wording implementation controls are absent from the public UI without changing the protected backend option.
- One hundred fourteen tests across the product, public language, privacy, generated artifacts, and publication boundary.
- Codex operating contract, setup scripts, parallel task board, prompts, state, and definition of done.

## Security and privacy delta

The extension does not request history, tabs, cookies, webRequest, downloads, clipboard, or native-messaging permissions. Arbitrary origins are optional; local compiler origins are the only fixed hosts.

Field values are never inspected or serialized. Hidden controls are omitted. Password controls are represented only as `sensitive-omitted`. Query strings and fragments are removed before compilation.

HM-053 adds a deterministic pre-snapshot scope gate. Data-entry controls need an explicit label and cannot fall back to option text, technical identifiers, values, checked state, or hidden descendant text. Browser fixtures cover a navigation-heavy page with header search and canaries, tied forms, an unlabelled control, an oversized region, the smallest supported group, a labelled `role=form` region, native form ownership, duplicate IDs, deep exact source links, aria-label-only goals, schema bounds, hostile highlight ownership, stale-result cleanup, and malformed scope rejection.

## Honest limitations

The real toolbar-to-side-panel unpacked-extension journey passed on Windows with operator browser-chrome gestures and automated privacy, permission, authority, highlight, and cleanup assertions. These runs used temporary Playwright Chromium profiles that were removed afterward; they did not install Human Mode in the reviewer's everyday Chrome profile. The mapped synthetic origin does not establish arbitrary public-site reliability, cross-browser support, or a fully unattended browser-chrome test. Screenshot evidence retains only privacy-safe crops; the visible outline and its removal are also asserted independently from the page state.

The task-area gate is deterministic protection against page noise, not proof that inferred meaning is correct. HM-046 now proves one dated exact public page only, and every live result remains a draft to check against the original page. Its tested badge expires on July 27, 2026 or sooner if the recorded page structure drifts.

The optional GPT-5.6 wording path remains authorization-blocked for live smoke evidence. Public releases require the two-commit process in `docs/PUBLICATION.md`; any source change after attestation requires a new source commit, full validation, and receipt.

PicturePath is now labeled as a concept preview because it has not been child-tested. Browser narration uses the voice supplied by the operating system and browser; complete captions remain visible when speech is muted or unavailable.

PicturePath now uses a separate supervised flow: adult setup, two or three large child-facing choices with inline **Hear it**, one short **Ask your grown-up** confirmation, and a same-device adult review. The child preview never shows Task details, website analytics, wording controls, or the adult transaction checklist. It does not contact anyone, send anything, or buy anything, and the concept remains outside the primary guided demo.
