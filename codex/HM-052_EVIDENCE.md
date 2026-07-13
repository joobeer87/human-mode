# HM-052 Evidence — Supervised PicturePath Concept

## Scope

PicturePath is a supervised concept that still needs testing with children. It is outside the primary 90-second guided demo. No real child data, request, purchase, payment, account, address, or external action is used.

The task-board scope was expanded with operator authorization to include `evidence/samples/**`. Checked-in samples were regenerated only through `scripts/generate_artifacts.py`; the generator was not changed.

## Implemented contract

- Adult setup chooses a generic trusted-grown-up role and one simple rule before the child preview starts.
- The rule produces either two science choices or three science-and-space choices.
- Each large image choice has an inline **Hear it** control with complete queued narration.
- **Ask only — this cannot buy.** remains visible throughout the child preview.
- The child uses one short confirmation and does not see the original site, navigation, Task details, website analytics, wording controls, source links, or the adult transaction checklist.
- The adult reviews the choice on the same device. Nothing is sent or bought.
- `action.purchase_item` remains blocked for PicturePath and every other mode.

## Validation evidence

Baseline before edits:

- `.\.codex\setup.ps1` — pass; 24 generated artifacts current; extension validation pass; 96 tests pass.
- `.\.codex\validate_fast.ps1` — pass; UI, extension, handoff, publication, generated artifacts, semantic routes, and 96 tests pass.

Task validation:

- `.\.venv\Scripts\python.exe -m pytest -q tests/test_core.py tests/test_guard_scenarios_language.py` — 47 passed.
- `.\.venv\Scripts\python.exe scripts/validate_ui.py` — pass.
- `.\.venv\Scripts\python.exe scripts/e2e_smoke.py` — pass; desktop PicturePath, 2/3 choices, complete product narration, separate child layout, same-device adult review, 90-second primary demo, mobile, and 125%/200% reflow all pass with no browser errors.
- `.\.venv\Scripts\python.exe scripts/generate_artifacts.py --check` — pass; 24 files current.
- `.\.codex\validate_fast.ps1` — pass; final result recorded after implementation.

Local browser evidence is written to ignored paths under `evidence/screenshots/` and `evidence/e2e_result.json`.

## Remaining limitation

This is implementation evidence, not evidence that PicturePath works for children. Co-design and observed usability testing with children and caregivers are still required before any readiness claim.

## Rollback

Revert the HM-052 commit. The change is isolated to the task-board-authorized PicturePath scenario, public static UI, tests, generated samples, and handoff documentation.
