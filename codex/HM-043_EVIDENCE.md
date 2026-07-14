# HM-043 Evidence — Stable identity and grouped controls

## Outcome

HM-043 is complete on the active integration branch.

- An unchanged page keeps the same page, node, source, choice, and step IDs across repeat captures and every presentation mode.
- Goal, group, and element source references use separate readable namespaces plus a digest of exact source evidence.
- The graph semantic ID changes when emitted meaning or source order changes, but not when only deterministic versus wording-only compiler provenance changes.
- A clear native radio or checkbox fieldset becomes one read-only decision with exact per-choice source evidence.
- Required groups expose `minimum_selections`; required radio meaning never makes every radio choice individually required.
- Disclosure words in a legend or member label preserve medium risk and a plain consequence.
- Ambiguous identities, duplicate selectors, incomplete radio cohorts, multiple radio questions, form overrides, mixed controls, and composite fieldsets fail before compilation.
- Choice IDs use 128-bit source-identity digests, and both local and graph-wide uniqueness checks fail closed.
- Source highlighting is explicit and reversible. It succeeds only for the unique, visible, still-connected node retained from the latest successful capture.
- Live DOM order remains neutral source/presentation metadata. It does not create graph edges or claimed prerequisites.

## Main files

- capture and highlighting: `browser_extension/content.js`
- grouped-choice rendering: `browser_extension/sidepanel.js`, `browser_extension/sidepanel.css`
- strict contracts and compiler: `human_mode/live_models.py`, `human_mode/live_adapter.py`
- generated contract and samples: `schemas/live_page_snapshot.schema.json`, `evidence/samples/live_page_snapshot.json`, `evidence/samples/live_clearstep_compilation.json`
- browser fixtures and harness: `static/live_scope/`, `scripts/live_adapter_smoke.py`, `scripts/validate_extension.py`
- model/API regressions: `tests/test_live_adapter.py`, `tests/fixtures/live_page_snapshot.json`
- architecture and handoff: `docs/ARCHITECTURE.md`, `codex/`

## Evidence

- `evidence/live_adapter_smoke.json`
  - schema `human-mode-live-adapter-smoke/1.1`;
  - task `HM-043`;
  - 32 scoped/adversarial browser cases from 29 HTML fixtures;
  - Chromium 148.0.7778.96;
  - zero recorded browser errors;
  - zero field values or checked state retained;
  - exact grouped-choice sources and source-drift refusal;
  - unpacked MV3 journey explicitly marked not run.
- `evidence/samples/live_clearstep_compilation.json`
  - one grouped program decision with two choices;
  - one minimum selection;
  - exact fieldset and member source references;
  - seven passing semantic checks;
  - no inferred graph edges or dependencies.
- Local screenshots `09_live_adapter_source_highlight.png` and `10_live_adapter_panel.png` were checked for canaries but remain ignored local evidence, not portable tracked proof.

## Commands and results

- pre-change `.\.codex\setup.ps1` — pass; 116 baseline tests and 24 generated artifacts current
- pre-change `.\.codex\validate_fast.ps1` — pass; 116 baseline tests
- `.\.venv\Scripts\python.exe -m pytest -q tests\test_live_adapter.py` — pass; 34 tests
- `.\.venv\Scripts\python.exe -m pytest -q` — pass; 139 tests
- `.\.venv\Scripts\python.exe scripts\generate_artifacts.py` — pass; 24 artifacts generated and the changed live sample refreshed
- `.\.venv\Scripts\python.exe scripts\generate_artifacts.py --check` — pass; 24 artifacts current
- `.\.venv\Scripts\python.exe scripts\validate_artifacts.py` — pass; 7 schemas, 8 controlled routes, and 1 read-only live route
- `node --check browser_extension\content.js` — pass
- `node --check browser_extension\sidepanel.js` — pass
- `.\.venv\Scripts\python.exe scripts\validate_extension.py` — pass
- `.\.venv\Scripts\python.exe scripts\live_adapter_smoke.py` — pass in 19.2 seconds; 32 cases and zero browser errors
- `git diff --check` — pass

The only test warning is the existing Starlette/httpx deprecation warning from `fastapi.testclient`.

## Schema migration

`LivePageSnapshot.control_groups` is an optional additive field under the strict `human-mode-live-page/0.4` contract. The current backend accepts older snapshots without the field. An older strict backend rejects snapshots from the current extension, so extension and backend versions must remain matched until HM-058 adds capability negotiation before permission or capture.

## Remaining limits

- Grouping covers explicit visible unnested native fieldsets only; custom ARIA groups and nested structures remain unsupported or element-level candidates.
- A same-node in-place label or meaning change is not detected; broader SPA mutation requires making a new view.
- Current production capture was not rerun through the operator-gesture unpacked-extension journey. HM-041 and HM-046 remain prior-source evidence.
- Candidate live meaning can still be wrong without an authoritative partner manifest.

## Rollback

Revert the HM-043 commit, then run `scripts/generate_artifacts.py` and the fast validation gate. This restores the prior element-level live contract and capture behavior without changing the permanent zero-value and zero-action boundaries.

## Recommended next task

`HM-058` — isolate the loopback-first extension-facing read-only runtime and negotiate adapter, snapshot, and result versions before origin permission or page capture.
