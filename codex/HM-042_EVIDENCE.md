# HM-042 Evidence — Adversarial privacy and structure fixtures

## Outcome

Completed on 2026-07-14. Human Mode now stops before compilation when the selected task has duplicate ARIA label references, an open shadow-root control, or duplicate enabled action names. Successful captures prove that hidden form values and checked state never enter the snapshot, API result, side panel, browser-error evidence, or retained synthetic screenshots.

The browser harness now covers 22 task-scope cases with zero browser errors. It also proves:

- five differently hidden controls are counted but not serialized;
- changing native `required` and `aria-required` state is read again on each capture;
- radio values and checked state remain absent while the current element-level limitation is explicit;
- an unrelated shadow-root widget outside the selected task does not block a safe task;
- every successful compiled step remains read-only and source-linked;
- live API validation returns fixed messages and safe locations without rejected input;
- duplicate API `element_id` values are rejected before compilation;
- browser failures are retained only as safe category/count evidence.

## Files changed

- `browser_extension/content.js`
- `browser_extension/sidepanel.js`
- `human_mode/api.py`
- `human_mode/live_adapter.py`
- `human_mode/live_models.py`
- `tests/test_live_adapter.py`
- `scripts/live_adapter_smoke.py`
- `scripts/extension_e2e.py`
- `scripts/validate_extension.py`
- `scripts/validate_handoff.py`
- `static/live_scope/duplicate_aria_ids.html`
- `static/live_scope/duplicate_buttons.html`
- `static/live_scope/dynamic_required.html`
- `static/live_scope/hidden_styles.html`
- `static/live_scope/open_shadow_control.html`
- `static/live_scope/radio_group.html`
- `static/live_scope/unrelated_shadow_control.html`
- `evidence/live_adapter_smoke.json`
- `evidence/samples/live_clearstep_compilation.json`
- `docs/THREAT_MODEL.md`
- `codex/CURRENT_STATE.json`
- `codex/HANDOFF_MANIFEST.json`
- `codex/KNOWN_LIMITATIONS.md`
- `codex/TASK_BOARD.json`
- `codex/TASK_BOARD.md`
- `codex/VALIDATION_MATRIX.json`
- `codex/HM-042_EVIDENCE.md`

## Validation

- `.\.codex\setup.ps1` — pass before task changes
- baseline `.\.codex\validate_fast.ps1` — pass before task changes
- `.\.venv\Scripts\python.exe -m pytest -q tests/test_live_adapter.py tests/test_api.py` — pass; 16 tests
- `node --check browser_extension/content.js` — pass
- `node --check browser_extension/sidepanel.js` — pass
- `.\.venv\Scripts\python.exe scripts/validate_extension.py` — pass
- `.\.venv\Scripts\python.exe scripts/live_adapter_smoke.py` — pass; 22 scope fixtures and 0 browser errors
- `.\.venv\Scripts\python.exe scripts/generate_artifacts.py --check` — pass; 24 files current
- `.\.venv\Scripts\python.exe scripts/validate_handoff.py` — pass; 31 handoff files and 21 task contracts
- `.\.venv\Scripts\python.exe scripts/validate_publication.py` — pass; 176 staged blobs contain no secret, private-path, or private-habitat patterns
- post-change `.\.codex\validate_fast.ps1` — pass; 7 schemas, 8 controlled fixture routes, 1 read-only live route, and 116 tests
- `git diff --check` — pass

The suite reports one existing Starlette/HTTPX deprecation warning. It does not affect the pass result.

## Unresolved limitations

- Closed shadow roots cannot be detected through normal DOM APIs.
- A website can copy a typed value into visible instructions, labels, or alerts; generic capture cannot distinguish that reflection from normal page text. The pilot remains public/no-login only.
- Clipped, filter-transparent, or deliberately off-screen controls need more hostile-style coverage.
- Radio choices remain separate elements until HM-043 groups them into one decision.
- The current HM-042 source passed the production-script browser harness but was not rerun through the operator-gesture unpacked-extension journey. Its ignored local 11/12 screenshots are absent.

## Rollback

Revert the HM-042 commit, regenerate artifacts, and rerun `.\.codex\validate_fast.ps1`. No permission or data migration is required.
