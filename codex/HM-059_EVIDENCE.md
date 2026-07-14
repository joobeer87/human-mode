# HM-059 Evidence — Versioned Supported-Site Profiles

## Scope

Task `HM-059` only. Supported-site data moved out of presentation code into a strict versioned registry. A profile can narrow an independently safe generic capture and check page-derived evidence; it cannot grant a browser origin, add text or semantics, enter the compile request, or add website authority.

The checked-in Bank of Canada currency-converter profile is `migration-pending`. Historical HM-046 count-and-status evidence remains unchanged, but it does not attest the richer container, complete controls, exact ordered choices, or current unpacked-extension journey. The current profile therefore displays **Untested page — draft to check**.

## Implemented contract

- `human_mode/supported_profiles.py` provides strict frozen Pydantic contracts with unknown-field and coercion rejection.
- `static/profiles/bank-of-canada-currency-converter.json` declares one exact public HTTPS origin/path, literal container ID, exact accessible-name anchors, enabled controls, required state, ordered option labels, expected mode semantics, verifier version, checked time, expiry, provenance, and explicit false website-authority claims.
- Profile schema v1 intentionally rejects disabled controls, grouped decisions, links, executable selectors, explicit origin ports, and ambiguous or non-canonical targets.
- The registry limits each file to 32 KiB, the source registry to 256 KiB, and the count to 16. The panel independently limits the response to 320 KiB and counts streamed bytes.
- The isolated runtime negotiates `human-mode-supported-profiles/1` and serves the freshly loaded registry from its existing four-route product surface.
- The side panel completes health → capability/version/authority → bounded profile validation before requesting website permission. All four loopback fetches reject redirects.
- `human-mode-content/2` establishes the ordinary safe task area first. A profile can keep it or select one safe descendant by literal element ID; it cannot select an ancestor, unrelated region, or excluded control.
- Capture and post-compile recheck compare exact control order, names, kinds, required state, ordered option labels, scope counts, source selectors, source-reference locators/labels, read-only steps, and profile status.
- A profile can become `verified` only when exactly one `human-mode-supported-profile-preflight/1` record and one `human-mode-supported-profile-extension-e2e/1` record pass. Both records must bind the exact profile, page, valid run window, fingerprint, stable semantic contract, and loader-recomputed source revision, with zero field values read, zero website actions, and zero browser errors. The preflight record separately proves robots/final-page/public/control checks; the extension record separately proves the true unpacked context, exact-origin permission, complete required sequence, visible render, post-compile recheck, and reversible highlight.
- Verification status is excluded from the semantic digest, so reviewed evidence gathered while pending remains valid when—and only when—the bound profile is promoted. The generated JSON Schema also enforces the high-value pending/verified provenance split and fixed discriminator fields; the strict runtime loader owns the remaining cross-field rules.
- Only a `verified`, unexpired, exact match can show a dated **Tested** label. Missing, expired, drifted, and `migration-pending` profiles stay **Untested**; an unsafe generic capture still stops before transmission.

## Browser evidence

`evidence/live_adapter_smoke.json` records:

- schema `human-mode-live-adapter-smoke/1.3` and task `HM-059`;
- Chromium `148.0.7778.96`;
- 33 scoped/adversarial cases across 30 HTML fixtures;
- a routed HTTPS outer-form fixture narrowed to one descendant profile section;
- exact same-count option-label change and reorder drift;
- migration-pending suppression and verified synthetic positive/downgrade gates;
- bounded registry, version, provenance, duplicate, redirect, stale-state, compile-envelope, source-link, privacy, and authority checks;
- zero browser errors, zero captured field values, and zero website actions.

The positive `verified` case is synthetic contract evidence with a fixed time. It does not mark the Bank profile verified and does not replace a true unpacked-extension journey.

## Validation recorded during implementation

- required clean setup and pre-change fast baseline: pass; 167 tests, 7 schemas, and 24 generated artifacts;
- focused supported-profile, service, and generated-artifact tests: pass; 55 tests before final v1 hardening;
- focused core tests after ordered-choice and safe-v1 hardening: pass; 56 tests;
- `node --check browser_extension/content.js`: pass;
- `node --check browser_extension/sidepanel.js`: pass;
- `.\.venv\Scripts\python.exe -m py_compile scripts\live_adapter_smoke.py scripts\validate_extension.py`: pass;
- `.\.venv\Scripts\python.exe scripts\validate_extension.py`: pass;
- `.\.venv\Scripts\python.exe scripts\validate_artifacts.py`: pass; 8 schemas and current profile data;
- `.\.venv\Scripts\python.exe scripts\live_adapter_smoke.py`: pass; 33 cases, 30 HTML fixtures, and zero browser errors;
- `.\.venv\Scripts\python.exe -m pytest -q tests\test_supported_profiles.py tests\test_live_service.py`: pass; 81 tests after typed evidence hardening;
- `.\.codex\validate_fast.ps1`: pass after final evidence hardening; UI, extension, handoff, publication, 26 generated artifacts, 8 schemas, and 234 tests;
- `git diff --check`: pass.

An initial `python scripts\generate_artifacts.py` used the system Python and stopped before generation because `httpx` was unavailable. It changed nothing. The repository environment command `.\.venv\Scripts\python.exe scripts\generate_artifacts.py` then passed and generated 26 current artifacts.

The exact HM-059 index passed the publication scan with 197 indexed blobs and no secret patterns, private paths, or private habitat metadata.

The only test warning is the existing Starlette TestClient/httpx deprecation notice.

## Evidence boundary

The finite browser smoke executes production scripts against local and routed synthetic pages, then closes Chromium. It is not a current normal-Chrome unpacked-extension review and does not verify the public Bank page profile. Reloading the unpacked extension, starting the isolated service, and visually checking the exact public page remain operator steps.

The current option labels were transcribed from a read-only inspection of the public converter on 2026-07-14. Because that inspection was not a profile-aware preflight plus installed journey, it remains migration input rather than verification evidence.

## Rollback

Revert the HM-059 commit. This removes the profile registry and returns every live public result to the generic **Untested** label. Do not restore the earlier hardcoded dated badge or reinterpret historical HM-046 evidence as current profile verification. Keep HM-042 privacy, HM-043 identity/grouping, and HM-058 isolated-runtime gates.
