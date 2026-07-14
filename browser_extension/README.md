# Human Mode Live Adapter — Chromium MV3

This extension is the v0.4 read-only bridge between a live website and the Human Mode compiler.

## What it does

1. The user opens the side panel from the browser toolbar.
2. The panel checks the isolated local runtime without sending page content.
3. On **Make my view**, it freshly negotiates exact API, adapter, snapshot, and result versions plus zero-action authority.
4. Only after that check passes does the extension request access to that page's origin.
5. It injects `content.js` into the active tab and chooses one clearly labelled task area inside the page's main content.
6. It captures visible labelled controls from that area, reports count-only scope evidence in the side panel, and sends only the existing redacted snapshot to the local Human Mode runtime.
7. It renders a source-linked, read-only path and can highlight the exact original element on request.
8. The same control removes the extension-owned visual highlight; the source task is never used for the user.

## What it never does

- Read or transmit form-field values.
- Read cookies, local storage, browsing history, files, or passwords.
- Click, fill, submit, purchase, delete, sign in, or message.
- Infer or disclose a disability.
- Claim that the source website is accessible or compliant.
- Send captured page structure to a remote service or optional wording model through the extension runtime.

## Task-area safety gate

Human Mode reads visible text and labels from one task area at a time. It leaves out page navigation, banners, footers, links, inert content, hidden content, and zero-size controls. Data-entry controls need a real page label; technical IDs, names, option text, values, and checked state are never used as replacement labels.

The read stops before compilation when two task areas tie, an enabled page item has no clear label, or the chosen area has more than 40 controls. The public side panel says that one part of the page was checked, how many page items were included, and how many were left out. Selectors and candidate details remain outside that public summary, and scope evidence is not added to the API payload.

## Draft and test labels

Every result remains a draft to compare with the source page. The exact `https://www.bankofcanada.ca/rates/exchange/currency-converter/` page can show **Tested on July 13, 2026 — draft to check**, followed by **Human Mode tested this exact page on July 13, 2026. Not approved by this website.** The label appears only while the 14-day test window is open and the result still has the six exact step titles and all five scope counts recorded by the test. A changed title, changed inside or outside count, failed check, different path, or expired test falls back to **Untested page — draft to check**. Known local and made-up test hosts say **Made-up example — draft to check**.

The tested label means only that Human Mode's read-only checks passed on the shown date and the current page still matches that narrow result fingerprint. It is not website approval, a partnership, an accessibility result, or a claim that other pages work. Re-run `python scripts/approved_live_demo_preflight.py` and the installed journey before recording. Renewing an expired label requires a reviewed code update with new dated evidence and the new deterministic fingerprint.

## Install locally

Opening the Human Mode demo does not install this extension. Chrome keeps installation and website access under the reviewer's control.

1. Run the isolated read-only service: `.\scripts\run_extension_service.ps1` on Windows or `bash scripts/run_extension_service.sh` elsewhere.
2. Open `chrome://extensions` in Google Chrome.
3. Enable **Developer mode**.
4. Select **Load unpacked** and choose this `browser_extension/` directory.
5. Open Chrome's Extensions menu and pin **Human Mode**.
6. Open an `http` or `https` page and select the Human Mode toolbar action.
7. Press **Make my view**. The browser requests access only to that page's origin; access is absent until the user allows it.

On Windows, run `.\scripts\open_extension_review.ps1` from the repository root for read-only readiness checks. Use `-Open` only when you want the helper to open `chrome://extensions` and the extension folder. It does not load the extension, modify a Chrome profile, grant website access, or press browser controls.

The local service defaults to `http://127.0.0.1:8001`. The setting accepts only exact HTTP `127.0.0.1` or `localhost` roots with an optional port. Remote hosts, credentials, paths, queries, fragments, HTTPS, and alternate loopback spellings are rejected before any request.

## Developer checks

```bash
python scripts/validate_extension.py
python scripts/live_adapter_smoke.py
python scripts/approved_live_demo_preflight.py
python scripts/approved_live_extension_e2e.py --check-evidence
python scripts/extension_e2e.py --check-evidence
```

The smoke harness executes the production task-area selection, capture, compile, proof, source-highlight, and side-panel rendering logic without granting real action authority. Its fixtures cover header search, navigation-heavy pages, tied forms, unlabelled controls, oversized areas, non-form groups, privacy canaries, and reversible highlighting.

`python scripts/extension_e2e.py` launches a fresh headed Playwright Chromium profile, loads this directory as the real unpacked MV3 extension, and maps the synthetic `northstar.test` origin to the local runtime. An operator performs the browser-chrome toolbar, permission, highlight, and removal gestures while the runner verifies the request and result. It is a focused synthetic proof, not an arbitrary-website reliability claim. The retained local screenshots are privacy-safe crops: the highlighted action element and the installed side-panel content only.

`python scripts/approved_live_extension_e2e.py` runs the separate exact-page public journey after repeating the preflight. It requires operator browser-chrome gestures, checks the complete granted-origin set, verifies two forwarded compile responses and two DOM-derived visible renders, proves reversible highlighting of the **To** field, and instruments the source page for zero trusted website actions. Its report retains counts and status only and no public-page screenshot. Run it only against the approved exact page and use `--check-evidence` for a non-interactive evidence check.

Both installed runners use temporary Playwright Chromium profiles and remove those profiles afterward. Their evidence does not mean the extension is installed in the reviewer's normal Chrome profile.
