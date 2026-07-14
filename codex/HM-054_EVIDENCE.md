# HM-054 Evidence — Complete Spoken Instructions

## Result

Implemented. Automated evidence proves complete queued text, selected-voice fallback, delayed voice-list handling, user-controlled interruption, and all twelve guided-demo scenes completing without an automatic cancellation.

Audible voice quality remains pending for the operator's normal-Chrome review because an automated browser harness cannot hear the speakers.

## Behavior corrected

- Nearby short sentences are packed into one spoken segment instead of being repeatedly restarted.
- Human Mode cancels the browser voice only when Human Mode has active speech to stop.
- The requested language is matched first, then the same language family, then the browser default.
- Guided-demo advancement waits for both the minimum scene time and narration completion.
- Missing, failed, or stalled speech leaves the full caption visible and cannot freeze the tour.
- The public duration label now says **About 90 seconds** rather than cutting speech to preserve an exact claim.

## Commands run

```text
.\.codex\setup.ps1
.\.codex\validate_fast.ps1
node --check static\app.js
.\.venv\Scripts\python.exe scripts\validate_ui.py
.\.venv\Scripts\python.exe scripts\e2e_smoke.py
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

- Baseline setup: pass.
- Baseline fast gate: pass.
- Unit and API tests: 114 passed, one upstream deprecation warning.
- UI contract: pass.
- Browser journey: pass with no browser errors.
- Guided demo: 12 scenes completed; 0 automatic narration cancellations.
- Default-zoom, mobile, 125%, and 200% checks: pass.

## Evidence

- Machine-readable local browser result: `evidence/e2e_result.json`.
- Guided-demo screenshot: `evidence/screenshots/07_demo_director.png`.

## Rollback

Revert the HM-054 changes to `static/app.js`, `static/index.html`, `scripts/e2e_smoke.py`, `scripts/validate_ui.py`, and the HM-054 state/evidence files together. Captions and manual tour controls remain available in the previous implementation.
