# Live Adapter Privacy and Authority Model

## Capture boundary

Captured on explicit user action:

- sanitized page origin and path;
- document title and language;
- visible headings and bounded text blocks;
- interactive element tag, type, accessible label, selector, required/disabled state, and option labels;
- form method and sanitized action path;
- optional declaration of a website-authored `human-mode.json` manifest.

Never captured:

- field values or checked state;
- passwords, selected files, form payloads, cookies, local storage, session storage, browser history, payment data, or account credentials;
- query parameters or URL fragments.

Password controls are represented only as `sensitive-omitted`; hidden controls are counted and omitted.

## Authority boundary

The v0.4 live adapter has zero website action authority. Every compiled step has:

```json
{"read_only": true, "action_id": null}
```

The extension contains no command that clicks, fills, submits, purchases, deletes, navigates, or sends external communication. Source highlighting is the only page mutation, and it changes presentation only after a user presses **Show on original page**.

## Website relationship

Human Mode is user-owned. A website may publish a manifest, but cannot access a user's Interaction Passport. Aggregate website improvement is a future consented pathway, not active telemetry in this MVP.
