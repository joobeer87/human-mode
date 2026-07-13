# Live Adapter Privacy and Authority Model

## Capture boundary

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

The toolbar action briefly stores only the active tab ID and sanitized `http(s)` origin in the extension's `chrome.storage.session`. It does not store the page path, query, fragment, field content, or website session storage. The record is used only to connect the user-opened side panel to the active page before permission is granted.

## Authority boundary

The v0.4 live adapter has zero website action authority. Every compiled step has:

```json
{"read_only": true, "action_id": null}
```

The extension contains no command that clicks, fills, submits, purchases, deletes, navigates, or sends external communication. Source highlighting is the only page mutation. Its style and class are extension-owned, visual only, added after the user presses **Show on original page**, and removed by the same side-panel control.

HM-041's installed-extension evidence uses privacy-safe crops only. The source crop contains the highlighted action element, and the second crop contains only the installed side panel below browser chrome. Raw page values are not retained in screenshot evidence.

## Website relationship

Human Mode is user-owned. A website may publish a manifest, but cannot access a user's Interaction Passport. Aggregate website improvement is a future consented pathway, not active telemetry in this MVP.
