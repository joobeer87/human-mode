# HM-046 Evidence — Public-page demo sequence

## Selected task

`HM-046` — Create the competition live-adapter demo sequence.

## Public preflight result

The exact Bank of Canada currency-converter page passed the read-only Chromium preflight. The machine-readable report is `evidence/approved_live_demo_preflight.json`.

- final origin and exact normalized page matched;
- page, Terms, and robots requests returned successful statuses;
- robots.txt allowed the exact converter path;
- one main task area was selected;
- 6 controls were checked and all 6 kept an exact source link;
- all 4 expected public labels were present by exact case-insensitive match;
- 0 sensitive controls and 0 personal or consequential labels were found;
- 0 field values were read or transmitted;
- 0 website actions were used;
- no raw page HTML, raw labels, robots body, field values, query, fragment, or screenshot was retained.

The preflight itself did not perform an installed-extension permission gesture. The separate installed journey below supplied that evidence against the exact public page.

## Installed public-page journey

The installed journey passed in a fresh unpacked MV3 Playwright Chromium 148 profile. The count-and-status-only report is `evidence/approved_live_extension_e2e.json`; it retained no public-page screenshot, raw DOM, raw label, or field value.

- the operator opened Human Mode from the toolbar and granted only the exact `https://www.bankofcanada.ca/*` optional public origin;
- ClearStep and Trust each captured 6 controls, found all 4 expected labels, compiled 6 read-only steps, and passed all 7 page checks;
- the dated badge, its no-approval note, and all five recorded scope counts were observed on both rendered views;
- both compile responses were forwarded and both results produced a DOM-derived visible-render receipt with matching step counts;
- Trust reused the existing origin permission without another permission gesture or grant event;
- the **To** field match received a visible extension-owned highlight and the operator removed it;
- source-page instrumentation observed 0 trusted clicks, inputs, changes, submissions, or main-frame navigations;
- 0 field values were read or transmitted and 0 website actions were used;
- the evidence checker passed with no browser, extension-worker, privacy, authority, or claim-boundary error.

## Product and demo result

- The exact tested page says **Tested on July 13, 2026 — draft to check** and **Human Mode tested this exact page on July 13, 2026. Not approved by this website.**
- That label requires the exact page, the recorded six step titles, and the complete recorded scope counts: one checked region, one main area, one candidate region, six included items, and four items left out. A changed count, changed title, failed check, different page, or expired test falls back to **Untested page — draft to check**.
- Other real pages, including other paths on the same origin, remain **Untested page — draft to check**.
- Known demo hosts say **Made-up example — draft to check**.
- The side panel visibly says **0 field values read** and **0 website actions used**.
- The 42-second script uses the converter's **To** field for reversible highlighting and never highlights or presses **Convert**.
- The same source page is read again after the user changes from ClearStep to Trust.
- `/demo/live` remains the deterministic fallback. The Library of Congress catalog is not an automated fallback because its robots posture was not suitable for this run.

## Validation

- `python scripts/approved_live_demo_preflight.py` — pass.
- `python scripts/approved_live_extension_e2e.py` — pass in the installed exact-page operator journey.
- `python scripts/approved_live_extension_e2e.py --check-evidence` — pass.
- `python scripts/validate_extension.py` — pass.
- `python scripts/live_adapter_smoke.py` — pass, including dated exact-page status, title and outside-scope drift negatives, same-origin negative status, made-up status, tested note, and 360 px reflow.
- `python scripts/validate_handoff.py` — pass.
- `.\.codex\validate_fast.ps1` — pass: 114 tests, 7 schemas, 8 controlled routes, 1 live route, and 24 generated files current.
- `python scripts/validate_publication.py` with the complete staged change — pass: 157 indexed blobs safe.
- Manual review of the generated made-up side panel at 430 × 980 — pass; no public-page screenshot was retained.

## Remaining limits

This is one dated, read-only public-page preflight plus one installed journey on that exact page. It is not website approval, endorsement, an accessibility result, an exchange-rate check, or proof of arbitrary-page reliability. Page structure and policy can change, so re-run the preflight and installed evidence before recording.

## Rollback

Revert the HM-046 commit. This removes the demo-only trust mapping, preflight, evidence, and choreography without changing compiler semantics or live authority.
