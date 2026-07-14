# HM-056 Evidence — Compact desktop pages without smaller text

## Outcome

Completed on 2026-07-14. The desktop-only layout now uses laptop-height space more efficiently without changing accepted wording, removing content, or reducing the public type scale.

- At 1366x768, Easier view has 0 px document-level horizontal or vertical overflow and keeps the primary **Show clearer view** action in the viewport.
- At 1920x1080, Easier view also has 0 px document-level horizontal or vertical overflow.
- About retains its hero, three principles, comparison, and eight-item roadmap. It measures 1117 px at 1366x768 (maximum 1344 px) and 1125 px at 1920x1080 (maximum 1404 px).
- The three principles finish inside the first viewport at both sizes: 757.09 px at 1366x768 and 765.41 px at 1920x1080.
- The minimum measured meaningful public text remains 12 px.
- The 125% and 200% checks keep 0 px horizontal overflow on Easier view, Task details, and About, and the complete roadmap remains reachable.

## Files changed

- `static/styles.css`
- `scripts/e2e_smoke.py`
- `scripts/validate_ui.py`
- `codex/TASK_BOARD.json`
- `codex/CURRENT_STATE.json`
- `codex/KNOWN_LIMITATIONS.md`
- `codex/HM-056_EVIDENCE.md`

## Checks

- `python scripts/validate_ui.py` — pass
- `python scripts/e2e_smoke.py` — pass; 0 browser errors
- In-app Browser visual review at 1366x768 and 1920x1080 — pass; no clipping, horizontal overflow, or reduced small text observed
- `.\\.venv\\Scripts\\python.exe -m pytest -q` — pass; 114 tests, 1 dependency deprecation warning
- `.\\.codex\\validate_fast.ps1` — pass; UI, MV3 extension, 16 handoff contracts, 160-indexed-blob publication scan, 24 generated artifacts, 7 schemas, 8 fixture routes, 1 live route, and 114 tests

The first unsuffixed `pytest -q` attempt used the machine-wide Python 3.14 environment and stopped during collection because that environment does not contain the project's FastAPI and HTTPX dependencies. The supported `.venv` command above passed; this was an interpreter-selection issue, not a product regression.

Local visual artifacts are written to ignored paths:

- `evidence/e2e_result.json`
- `evidence/screenshots/11_desktop_1366x768_about.png`
- `evidence/screenshots/12_desktop_1920x1080_about.png`

## Limitation

The two target viewport sizes and existing zoom/reflow cases are automated. A normal-Chrome visual check with the reviewer's own browser chrome and operating-system scaling remains pending.

## Rollback

Revert the HM-056 commit. This removes the desktop-only density rules and their viewport assertions while retaining the existing readable type scale and reflow safeguards.
