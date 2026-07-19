# Human Mode Read-Only Threat Model

Status: design and test input for the v0.4 pilot. This document does not claim that every listed threat is already mitigated.

## Assets to protect

- user-entered values and checked state;
- passwords, files, credentials, account and payment data;
- private page text and identity-bearing content;
- browsing history, query parameters, fragments, cookies, and storage;
- the meaning of required and optional website fields;
- exact source evidence and user control over page access;
- the read-only authority boundary;
- honest trust and test-status labels.

## Trust boundaries

```text
loopback protocol and zero-action negotiation
              │ no page content
              ▼
 explicit user action and exact-origin permission
              │
              ▼
hostile or ambiguous website DOM
              │ bounded snapshot
              ▼
       extension content adapter
              │ strict snapshot
              ▼
       loopback compiler service
              │ verified read-only result
              ▼
          extension side panel
              │ explicit highlight request
              ▼
         original website DOM
```

Future supported-site profiles and partner manifests add evidence boundaries. They never remove the website, extension, compiler, or verifier boundaries.

`HM-061` proposes a bundled extension-local compiler as the production target, pending explicit operator architecture and privacy acceptance. The diagram above remains the current pilot boundary until the proposal is accepted and parity and cutover evidence passes. The target would remove the loopback process boundary; it would not loosen capture, permission, retention, or authority controls.

## Threats and required controls

### T1 — Field-value capture

Threat: page code or capture logic exposes text entered by the user, selected choices, passwords, files, or hidden form data.

Required controls:

- no `.value`, `.checked`, `FormData`, file contents, or credential APIs;
- password controls represented only as `sensitive-omitted`;
- hidden controls counted, not serialized;
- malicious canary values stored in excluded form-value, checked-state, hidden-control, and hostile-console sources are tested through capture, API, result, logs, and retained evidence;
- strict Pydantic models reject unknown capture properties.

### T2 — Visible personal-text capture

Threat: headings, paragraphs, list items, alerts, or labels on an account or logged-in page contain names, balances, case details, addresses, or other personal information even when form values are excluded.

Required controls:

- normal pilot limited to public, no-login supported pages;
- capture only the minimum text needed to explain one selected task;
- supported profiles narrow approved containers and anchors;
- generic experimental mode keeps a clear warning and bounded text limits;
- no raw captured text in logs, receipts, telemetry, or retained evidence;
- future work evaluates whether free text can be reduced to local-only derived evidence.

Current status: partially mitigated by one-area selection and bounds. A website can still copy a typed value into visible text, a label, or an alert; generic capture cannot reliably distinguish that reflection from ordinary page instructions. Public-page gating and text minimization remain roadmap work.

### T3 — Private URL disclosure

Threat: credentials, query parameters, fragments, account identifiers, or sensitive path segments leave the page.

Required controls:

- credentials, query, and fragment removed before persistence or compilation;
- exact origin stored separately from sanitized path;
- supported profiles avoid pages with identity-bearing paths;
- adversarial tests cover encoded and malformed URLs;
- remote processing remains disabled in the normal pilot.

Current status: credentials, query, and fragment are removed. Sensitive path policy needs supported-profile work.

### T4 — Ambiguous or deceptive structure

Threat: duplicate IDs, hidden labels, nested forms, fake buttons, ambiguous controls, shadow DOM, cross-origin frames, or dynamically changing requirements cause invented meaning or a wrong source link.

Required controls:

- exactly one labelled task area;
- unique, inspectable source selectors;
- explicit stop or warning for unsupported structures;
- required state rechecked at capture time;
- no fallback to values, checked state, technical identifiers, or hidden text;
- stale source mappings invalidated after relevant DOM change;
- adversarial fixtures for every supported and unsupported class.

Current status: duplicate ARIA references, duplicate enabled action names, open-shadow controls inside the selected task, hidden styles, and changing native or ARIA required state have browser regressions. Closed shadow roots, cross-origin frames, clipped or deliberately off-screen controls, and wider SPA mutation patterns remain unsupported or unproven.

### T5 — Stale source highlight

Threat: a selector points at a different node after the page changes, or Human Mode removes a highlight owned by the website.

Required controls:

- highlight only after an explicit user action;
- verify the target still matches the captured node evidence;
- use extension-owned attributes/classes and remove only extension-owned state;
- clear mappings when the result is replaced or the page navigates;
- stop when an exact target cannot be resolved.

### T6 — Permission expansion

Threat: implementation convenience adds broad host access, global scripts, tabs, history, cookies, network interception, downloads, clipboard, or native messaging.

Required controls:

- arbitrary origins remain optional;
- no global content script;
- exact active-origin request only after the user presses Make my view;
- manifest validator rejects forbidden permissions;
- any permission change requires an architecture decision, privacy review, tests, and operator approval.

### T7 — Remote compiler exfiltration

Threat: a changed service address sends page structure or text to an untrusted remote server.

Required controls:

- loopback-only addresses in the normal pilot;
- visible connection status and failure before capture;
- no remote exception hidden behind a convenience setting;
- a future hosted service requires informed consent, authentication, encryption, retention rules, abuse controls, and a new threat model.

Current status: the panel accepts only exact HTTP `127.0.0.1` or `localhost` service roots, and validates stored settings before any request. HTTPS, credentials, paths, queries, fragments, other loopback spellings, LAN addresses, and remote hosts fail closed. IPv6 loopback is deferred because the unchanged extension host permissions do not include it. The proposed production target would compile inside the packaged extension and remove loopback host permissions after verified cutover. Hosted page compilation remains prohibited without a new operator-approved architecture decision, privacy impact review, threat model, and consent design.

### T7A — Local compiler impersonation during migration

Threat: another local process occupies the configured loopback port or calls the current service. Host checks, CORS, and version negotiation do not prove process or caller identity.

Required controls:

- treat the current loopback service as a development oracle and bounded pilot bridge, not the proposed consumer production runtime;
- negotiate and fail before page permission or capture, as the current pilot already does;
- never package the HTTP companion for production without a new decision covering authenticated, replay-resistant pairing and port-impersonation tests;
- keep snapshots and results memory-only and exclude request/response bodies from all logs;
- do not add `nativeMessaging` without the existing permission-change review and operator approval.

Current status: unresolved for a packaged production companion. Extension-local compilation removes this boundary after the full cutover gates pass.

### T7B — Extension-local compiler drift or stale state

Threat: a port of the Python contracts changes required/optional meaning, stable identity, source evidence, warnings, trust state, or read-only authority; extension suspension or worker failure leaves a stale result.

Required controls:

- keep the Python implementation as the semantic oracle during migration;
- compare canonical results across every current fixture and browser-harness case;
- package all executable compiler code and profiles with the extension;
- run each compile as a self-contained, bounded worker request while the side panel is open;
- fail closed on cancellation, timeout, worker termination, extension reload, corrupt assets, or version mismatch;
- prove zero compiler network requests and zero page content in storage, logs, telemetry, diagnostics, crash reports, and retained evidence;
- remove loopback settings and permissions only after true-extension, offline, update, rollback, and normal-Chrome evidence passes.

Current status: target controls recorded in `docs/RUNTIME_TOPOLOGY.md`; implementation and proof are pending.

### T8 — Model semantic or authority injection

Threat: model wording adds a field, action, consequence, certainty, requirement, or instruction to operate the website.

Required controls:

- model output restricted to presentation wording;
- strict schema and exact source-node joins;
- deterministic semantic verification after the model;
- adversarial requests for added authority must fail;
- deterministic fallback on every error;
- no live model call without explicit authorization.

### T9 — Malicious profile or manifest

Threat: an oversized, redirected, cross-origin, stale, or deceptive profile/manifest changes meaning or grants authority.

Required controls:

- explicit declaration only;
- strict non-coercing schema, byte and interval limits, duplicate-key rejection, and local evidence provenance;
- same-origin rules where applicable;
- exact HTTPS origin and path matching without trailing-slash or case aliases;
- a non-executable anchor grammar that can only narrow the ordinary safe task candidate;
- page and manifest evidence kept separate;
- conflicts shown instead of silently resolved;
- no action authority fields accepted for the live adapter.

### T10 — Stale or overstated tested-page evidence

Threat: a page changes while the side panel still displays a tested label, or a Human Mode test is mistaken for website approval.

Required controls:

- exact origin/path, anchors, counts, semantics, verifier version, check date, and expiry in a versioned profile;
- capture-time and pre-render checks of page-derived controls, required state, exact ordered choice labels, scope, source links, and read-only steps;
- automatic fallback to untested when any safe fingerprint changes, and a hard stop when generic capture is unsafe or ambiguous;
- wording always says draft to check and not approved by the website;
- evidence renewal outside presentation code.

### T11 — Controlled-demo authority leaking into the extension

Threat: fixture answer collection, support preview, receipts, or simulated action controls are copied into the live product.

Required controls:

- separate service and presentation contracts;
- extension renderer accepts a read-only presentation plan only;
- tests assert no answer storage and no website command;
- port visual hierarchy, help, narration, progress, and evidence—not simulated transaction behavior.

Current status: the extension uses a separately exported four-route service with API documentation disabled. The strict compile envelope has no model switch, passport, answer, receipt, support, or command field. Controlled showcase routes remain in the demo application only.

### T12 — Evidence or logs leaking source data

Threat: screenshots, exception text, snapshots, or CI artifacts retain private page content.

Required controls:

- synthetic fixtures for retained screenshots;
- public-page evidence stores counts/status or privacy-safe crops only;
- browser and validation errors retain only safe categories, counts, schema locations, and fixed messages—not rejected input, console text, captured labels, or page text;
- publication scan rejects secrets and private paths;
- local ignored artifacts are reviewed before sharing or worktree cleanup.

## Misuse boundaries

Human Mode must not be presented as:

- an autonomous browser agent;
- a way to complete, submit, pay, sign, or send from a live page;
- an accessibility-compliance certificate;
- a diagnosis or disability inference system;
- a guarantee that inferred page meaning is correct;
- a child-ready purchasing tool;
- a website-approved integration without real partner evidence.

## Validation strategy

- unit tests for strict contracts, sanitization, semantic preservation, and authority;
- serverless browser fixtures for hostile page structures and privacy canaries;
- true unpacked-extension tests for permission, capture, rendering, and reversible highlighting;
- dated exact-page checks for supported public profiles;
- publication checks for retained artifacts and documentation;
- manual normal-Chrome visual and audible review where automation cannot establish quality.

Critical skipped checks require a machine-readable reason. Unsupported page structures should stop with a plain message, not degrade into guessed meaning.
