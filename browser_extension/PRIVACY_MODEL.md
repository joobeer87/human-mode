# Live Adapter Privacy and Authority Model

## Capture boundary

Before Chrome asks for website access, the side panel validates an exact HTTP `127.0.0.1` or `localhost` service root, checks health, and negotiates exact API, adapter, snapshot, and result versions plus zero-action authority. This handshake contains no page URL, label, text, selector, value, or browsing information and runs freshly on every **Make my view** action. Offline, malformed, mismatched, remote, and authority-bearing services stop before permission, script injection, capture, or compilation. After permission and injection, a side-effect-free versioned content-status check must also pass before the versioned capture message is sent; stale injected listeners use different message names and cannot answer the current capture request.

Captured on explicit user action from one clearly labelled task area inside the page's main content:

- sanitized page origin and path;
- document title and language;
- visible headings and bounded text blocks;
- interactive element tag, type, accessible label, selector, required/disabled state, and option labels;
- form method and sanitized action path;
- optional declaration of a website-authored `human-mode.json` manifest.

The extension keeps a count-only scope report beside the snapshot: one region checked, candidate/main-area counts, controls checked, and controls left out. The side panel uses those counts, but the report is not sent to the compile API and contains no selectors, labels, or values.

Never captured:

- field values or checked state;
- passwords, selected files, form payloads, cookies, local storage, session storage, browser history, payment data, or account credentials;
- query parameters or URL fragments.

Password controls are represented only as `sensitive-omitted`; hidden controls are counted and omitted.

Navigation, banners, footers, links, inert content, hidden content, and zero-size controls are outside the chosen task area. An input, select, or textarea needs an explicit page label. Option text, technical names and IDs, values, and checked state cannot become fallback labels. Ambiguous tied regions, unlabelled enabled controls, and regions over 40 controls stop before a snapshot is sent.

The toolbar action briefly stores the active tab ID and sanitized `http(s)` origin in the extension's `chrome.storage.session`. The separately versioned local setting stores only the normalized loopback service root; the older broad address key is ignored. After a live result is visibly rendered, the panel also stores a count-only receipt containing the tab ID, selected mode, rendered step count, and a monotonic render count. None of these records stores the page path, query, fragment, labels, field content, or website session storage. They connect the user-opened panel to the active page and let the installed journey verify a visible result without retaining page content.

## Authority boundary

The v0.4 live adapter has zero website action authority. Every compiled step has:

```json
{"read_only": true, "action_id": null}
```

The extension contains no command that clicks, fills, submits, purchases, deletes, navigates, or sends external communication. Source highlighting is the only page mutation. Its style and class are extension-owned, visual only, added after the user presses **Show on original page**, and removed by the same side-panel control.

The extension calls a separately exported four-route loopback service. Its strict compile envelope contains only negotiated versions, the redacted snapshot, the selected mode, and an optional goal. It cannot request model wording, provide a supporter passport, store an answer, or name a website command. The panel renders only a matched-version result whose verifier passed, whose result is read-only, and whose steps all keep `action_id=null` and `metadata.read_only=true`. Service errors are mapped to local fixed messages; rejected content and exception text are never shown.

HM-041's installed-extension evidence uses privacy-safe crops only. The source crop contains the highlighted action element, and the second crop contains only the installed side panel below browser chrome. Raw page values are not retained in screenshot evidence.

HM-046's public-page preflight is read-only and does not perform the installed permission gesture. It reads robots.txt in memory and stops unless the policy allows the exact page. It retains the exact public page, Terms, and robots URLs; their status codes; the boolean robots allow result; the final-origin match; browser version; check time; and count-only task results. It retains no robots body, page HTML, raw labels, field values, query or fragment, or screenshots. The run uses no clicks, field changes, form submissions, or source highlight.

HM-046's separate installed public-page journey retains count-and-status evidence only. It verifies the exact granted-origin set, two forwarded compile responses, two DOM-derived visible-render receipts, one reversible **To** field highlight, 0 field values read, and 0 trusted source-page actions. It retains no public-page screenshot, page content, raw label, selector, or tab ID.

## Website relationship

Human Mode is user-owned. A website may publish a manifest, but cannot access a user's Interaction Passport. Aggregate website improvement is a future consented pathway, not active telemetry in this MVP.

A tested-page label means only that Human Mode's own dated checks passed and the current result still matches the recorded exact step titles and control count. The 2026-07-13 Bank of Canada label expires after 14 days and falls back to **Untested** sooner if that narrow fingerprint changes. It does not mean the website reviewed, approved, partnered with, or endorsed Human Mode.
