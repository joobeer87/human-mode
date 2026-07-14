# HM-055 Evidence — Normal-Chrome Reviewer Setup

## Result

Implemented. The main app now distinguishes a ready local demo from an installed browser extension, the About page provides the complete one-time Chrome setup, the side panel checks the local app before asking for website access, and a Windows helper checks readiness without installing or granting anything.

The normal-Chrome installation itself remains a visible reviewer action. This task does not claim that the extension was installed in the user's everyday Chrome profile.

## Behavior added

- Main status says **Demo ready** rather than **Human Mode ready**.
- A compact About-page dialog says that opening the demo does not install the extension and covers Developer mode, Load unpacked, the project extension folder, pinning, the exact Bank of Canada page, and exact-site permission.
- The side panel reports **Checking local app**, **Local app connected**, or **Start local app**.
- An offline local app stops before permission checks, script injection, page capture, or compilation and preserves the last result.
- `scripts/open_extension_review.ps1` checks the manifest, Chrome, extension folder, and local app. Its optional `-Open` switch opens only Chrome's extensions page and the computed extension folder.
- User installation, pinning, and website permission gestures remain intact; extension permissions did not change.

## Commands run

```text
node --check static\app.js
node --check browser_extension\sidepanel.js
.\.venv\Scripts\python.exe scripts\validate_ui.py
.\.venv\Scripts\python.exe scripts\validate_extension.py
.\scripts\open_extension_review.ps1
.\.venv\Scripts\python.exe scripts\live_adapter_smoke.py
.\.venv\Scripts\python.exe scripts\e2e_smoke.py
.\.venv\Scripts\python.exe -m pytest -q
```

## Results

- Static UI and extension contracts: pass.
- Read-only readiness helper: pass with Chrome 150 and the local app connected.
- Live adapter browser harness: pass, including offline stop before permission, capture, or compile.
- Main browser journey: pass with no browser errors.
- Unit and API tests: 114 passed, one upstream deprecation warning.
- Manual everyday-Chrome installation: pending the required reviewer gestures.

## Rollback

Revert the HM-055 setup dialog, demo-status wording, side-panel health gate, helper, harness assertions, documentation, and state/evidence updates together. Do not alter the existing MV3 permission model during rollback.
