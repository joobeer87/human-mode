# Human Mode Live Adapter — Chromium MV3

This extension is the v0.4 read-only bridge between a live website and the Human Mode compiler.

## What it does

1. The user opens the side panel from the browser toolbar.
2. The panel checks the isolated local runtime without sending a page URL, page text, or browsing information.
3. On **Make my view**, it freshly checks service health, negotiates the exact API, adapter, snapshot, result, and supported-profile-list versions plus zero-action authority, and then loads a fresh supported-site profile registry.
4. Only after all three checks pass does the extension request access to the active page's origin.
5. It injects `content.js` into the active tab, checks the `human-mode-content/2` protocol, and independently chooses one clearly labelled safe task area inside the page's main content.
6. When an exact supported-site profile applies, it may narrow that already-safe area. It cannot broaden the area, bypass the ordinary safety gate, or provide page meaning.
7. It captures visible labelled controls from the selected area, reports count-only scope evidence in the side panel, and sends only the redacted snapshot to the local Human Mode runtime.
8. It renders a source-linked, read-only path. Before a dated tested label can appear, it asks the content adapter to repeat the no-value profile check after compilation.
9. On request, it can highlight the exact original element. The same control removes the extension-owned visual highlight; the source task is never used for the user.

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

## Clearer read-only views

ClearStep shows one source-linked page item at a time with visible progress, Back, Next, complete help, and an end message that sends the user back to the original website to continue the real task. Back and Next change only the already-compiled panel view. They do not read the page again, collect an answer, use a website control, or imply that the website task is finished.

Focus keeps every compiled step while placing required or higher-attention items under **Start here** and the remaining items under **More from this page**. Trust keeps every step while bringing important checks and consequences forward in separate plain-language groups. All three modes render the same read-only contract: every step remains source linked, `action_id` stays null, and `metadata.read_only` stays true.

**Read this step** speaks the complete visible instruction only when Chrome exposes a local browser voice. The spoken text is built from the same visible title, prompt, help, choices, and consequence; no hidden speech-only wording is added. It reads short chunks one after another instead of sending one long instruction. A timer stops a stalled chunk while leaving the full text visible. Human Mode does not fall back to a possibly network-backed voice for captured page text. If no local voice is available, all wording remains visible and navigation continues normally. **Stop reading**, a step change, a mode change, or a new compile stops only Human Mode-owned speech.

## Supported-site profiles

A supported-site profile is versioned Human Mode test data for one exact public HTTPS origin and path. It is not a website-authored declaration, a partner manifest, or permission to act. Each profile has a strict capture plan, expected page-derived semantics, verifier version, checked time, expiry, provenance, and explicit false approval, endorsement, and manifest-authority claims.

Profile schema v1 accepts enabled, ungrouped input, select, textarea, and button controls only. It rejects disabled controls, grouped decisions, and links because the v1 tested-step fingerprint cannot yet represent those shapes without ambiguity. It also records exact ordered option labels so a same-count label change or reorder removes eligibility for a dated tested label.

The content adapter always establishes an ordinary safe task candidate first. A profile may retain that candidate or name one safe descendant by a unique literal element ID, then check exact accessible-name anchors. The profile grammar accepts no CSS, XPath, JavaScript, or other raw selector language. A profile cannot include content that the generic gate excluded, increase the origin permission, read hidden or sensitive data, or add website authority. Current page evidence still supplies every label, selector, required state, choice, and compiled meaning; profile data never enters the compile request.

The registry is fail-closed and independently bounded on both sides of the loopback boundary. The service accepts at most 16 profiles, at most 32 KiB per profile file, and at most 256 KiB of source registry data. The panel imposes a separate 320 KiB response ceiling, checks `Content-Length` when present, enforces the ceiling while streaming, parses strict UTF-8 JSON, and validates exact keys and supported versions. It never displays the raw response. An oversized, malformed, duplicate, or unsupported registry is an incompatible-runtime stop before origin permission, injection, capture, or compilation; it is not treated as an empty registry. Health, capability, profile, and compile requests also reject redirects instead of following them to another address.

When there is no exact active profile, or when a profile is expired or drifts, Human Mode uses the generic **Untested page — draft to check** result if the ordinary capture remains safe. An unsafe or ambiguous ordinary capture still stops before anything is sent. A capture-time profile match is checked again after compilation with `HM_VERIFY_PROFILE_V2`; a failed or changed recheck can only remove the tested label.

## Draft and test labels

Every result remains a draft to compare with the source page. A dated **Tested on … — draft to check** label is available only for a `verified`, unexpired profile when the exact origin and path, current page fingerprint, ordered choice labels, count-only scope, source links, read-only compiled steps, and post-compile recheck all match. Any mismatch falls back to **Untested page — draft to check**. Known local and made-up test hosts say **Made-up example — draft to check**.

The checked-in Bank of Canada currency-converter profile is `migration-pending`. It may narrow capture and detect drift, but it must never show a dated tested label. Its earlier count-and-status evidence does not prove the richer profile-aware container, control semantics, source links, and current installed journey. It remains **Untested** until exactly one current passing profile-aware preflight record and one current passing true unpacked-extension record bind to the same semantic contract, exact source revision, page, run window, and profile with zero values, zero website actions, and zero browser errors.

A tested label means only that Human Mode's own read-only checks passed on the shown date and the current page still matches that narrow profile. It never means website approval, endorsement, partnership, manifest authority, accessibility, compliance, or reliability on other pages. Renewal updates reviewed profile and evidence data rather than page-specific renderer code, and requires the exact-page preflight, current installed journey, full validation, and publication attestation.

## Content-script protocol

The current content protocol is `human-mode-content/2`. The side panel uses only `HM_STATUS_V2`, `HM_CAPTURE_PAGE_V2`, `HM_VERIFY_PROFILE_V2`, `HM_HIGHLIGHT_V2`, and `HM_CLEAR_HIGHLIGHT_V2`. Version 1 message names are not accepted, so a stale listener cannot answer a current capture or profile-verification request.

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

The smoke harness executes the production task-area selection, capture, compile, proof, source-highlight, one-step navigation, local narration, mode hierarchy, and side-panel rendering logic without granting real action authority. Its fixtures cover header search, navigation-heavy pages, tied forms, unlabelled controls, oversized areas, non-form groups, privacy canaries, reversible highlighting, reduced motion, and narrow-panel reflow.

`python scripts/extension_e2e.py` launches a fresh headed Playwright Chromium profile, loads this directory as the real unpacked MV3 extension, and maps the synthetic `northstar.test` origin to the local runtime. An operator performs the browser-chrome toolbar, permission, highlight, and removal gestures while the runner verifies the request and result. It is a focused synthetic proof, not an arbitrary-website reliability claim. The retained local screenshots are privacy-safe crops: the highlighted action element and the installed side-panel content only.

`python scripts/approved_live_extension_e2e.py` runs the separate exact-page public journey after repeating the preflight. It requires operator browser-chrome gestures, checks the complete granted-origin set, verifies two forwarded compile responses and two DOM-derived visible renders, proves reversible highlighting of the **To** field, and instruments the source page for zero trusted website actions. Its report retains counts and status only and no public-page screenshot. Run it only against the approved exact page and use `--check-evidence` for a non-interactive evidence check.

Both installed runners use temporary Playwright Chromium profiles and remove those profiles afterward. Their evidence does not mean the extension is installed in the reviewer's normal Chrome profile.
