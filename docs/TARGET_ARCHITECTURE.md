# Human Mode Target Architecture

Status: architecture direction for the read-only pilot. Product claims still follow `codex/CURRENT_STATE.json` and `codex/KNOWN_LIMITATIONS.md`.

## Product boundary

Human Mode currently has two related surfaces with different jobs:

| Surface | Purpose | Authority |
|---|---|---|
| Controlled demo | Explain the product vision with synthetic transit and supervised toy scenarios | May simulate local fixture decisions behind deterministic guards; it does not act on a real website |
| Browser extension | Read one user-approved page area and show a clearer, source-linked view | Read-only; it cannot fill, click, submit, navigate, buy, delete, sign, or send anything |

The extension is the canonical production pilot. The demo is the clearest visual reference for how the product should feel. Presentation patterns may move from the demo to the extension, but simulated transaction controls, answer collection, support previews, receipts, and action dialogs must not.

## Current v0.4 flow

```text
open extension side panel
        │
        ▼
loopback health and protocol negotiation
adapter · snapshot · result · read-only authority
        │
        ▼
explicit Make my view action
        │
        ▼
exact-origin permission request
        │
        ▼
content.js selects one labelled task area
        │
        ▼
strict LivePageSnapshot
labels and bounded visible text; no field values
        │
        ▼
isolated loopback extension runtime
        │
        ▼
candidate ActionGraph and read-only steps
        │
        ▼
side-panel rendering
        │
        ▼
optional user-requested source highlight
```

The original website remains the source of truth and the only place where the user can do the real task.

## Current risks to resolve

1. Bounded paragraphs, list items, notices, and legends still create a visible-text privacy surface even though field values are never read.
2. The isolated runtime is still a developer-run Python process. `HM-061` proposes extension-local deterministic compilation as the production target, pending explicit operator architecture and privacy acceptance; the Python-to-extension parity, performance, installed-browser, update, and rollback gates remain unproven.
3. The first versioned public-page profile is migration pending because the retained historical evidence does not attest the richer container, control, and semantic fingerprint.
4. English keyword inference is useful for a candidate view but is not authoritative transaction meaning.

These are architecture risks, not permission to expand capture or authority.

## Proposed production flow

```text
user gesture and exact-origin permission
                  │
                  ▼
          supported-site gate
 tested public profile or explicit experimental candidate
                  │
                  ▼
         versioned capture policy
 task container, semantic anchors, strict limits
                  │
                  ▼
      privacy-minimized page snapshot
 no values · no private URL data · minimum free text
                  │
                  ▼
 bundled extension-local worker
 no compiler network request · no persistent page content
                  │
                  ▼
         evidence provider resolver
 tested profile │ partner manifest │ generic page evidence
                  │
                  ▼
 ActionGraph with separate provenance and trust state
 candidate │ tested-profile │ manifest-backed │ conflicted
                  │
                  ▼
       deterministic semantic verifier
                  │
                  ▼
         ReadOnlyPresentationPlan
 step order · help · narration · source evidence
                  │
                  ▼
        canonical extension renderer
 progress · Back/Next · source highlight · clear limits
                  │
                  ▼
 original website remains the only transaction surface
```

The proposed topology is documented in `docs/RUNTIME_TOPOLOGY.md`. It is pending explicit operator architecture and privacy acceptance and is not current behavior. The present loopback service remains the development oracle and pilot bridge until the proposal is accepted and exact parity and installed-browser gates pass. A packaged companion is contingency-only; hosted page compilation remains prohibited for this pilot.

## Component ownership

### Capture policy

Owns what the extension may read from one approved page area. It must be deterministic, size-bounded, and independent from presentation. A supported-site profile may narrow capture; it may not broaden the privacy contract.

### Live page snapshot

Carries sanitized source structure into the compiler. Strict models reject unknown properties. A `value`, checked-state, file-content, cookie, storage, history, payment, credential, query, or fragment field remains forbidden.

### Evidence providers

Evidence sources stay separate:

- page evidence: visible labels, structure, and exact selectors;
- tested profile evidence: Human Mode's dated expectations for one exact public page;
- partner manifest evidence: website-authored semantics discovered through an explicit declaration.

No provider receives execution authority. Conflicting evidence produces a visible conflict state rather than silent precedence.

### ActionGraph

Represents stable semantic identity, optionality, consequence, disclosure, provenance, and presentation order. Presentation order and semantic dependency must be different fields. DOM order alone cannot create a claimed prerequisite.

### Semantic verifier

Owns preservation checks and fails closed. It verifies required versus optional state, source links, read-only authority, consequence visibility, privacy markers, and URL sanitization after any wording adaptation.

### Read-only presentation plan

Provides one canonical renderer contract for ClearStep, Focus, Trust, and future modes. It contains titles, prompts, help, narration, progress, source references, and trust labels. It contains no website commands and no user answers.

### Extension-facing API

The normal pilot exports a separate FastAPI application with documentation routes disabled. It exposes only:

- `GET /api/extension/v1/health`;
- `POST /api/extension/v1/capabilities` for exact API, adapter, snapshot, result, and profile-list version negotiation plus read-only authority;
- `GET /api/extension/v1/profiles` for supported-site metadata;
- `POST /api/extension/v1/compile` for strict deterministic read-only compilation.

Controlled scenario actions, support previews, receipts, Studio analytics, and fixture manifests belong to the showcase application, not the extension-facing contract.

The panel accepts only exact HTTP `127.0.0.1` or `localhost` service roots. It negotiates on every **Make my view** action before asking Chrome for website access. The compile envelope omits model wording, passports, answers, and commands; the service constructs a deterministic `LiveCompileRequest` with model use disabled. A response is rendered only when versions match, verification passes, the result is read-only, and every step has no action ID.

This API remains the current development and pilot boundary. The production target ports only its deterministic contracts and behavior into a bundled extension worker. FastAPI, model calls, controlled-demo routes, answers, receipts, and support flows do not move into the extension.

## Trust states

| State | Meaning | Public wording boundary |
|---|---|---|
| Candidate | Inferred from the current page | Untested draft; check against the website |
| Tested profile | Human Mode tested an exact public page and the profile still matches | Dated Human Mode test; not website approval |
| Manifest-backed | A valid website-authored manifest supports the current page evidence | Website instructions found; still read-only |
| Conflicted | Page and profile or manifest evidence disagree | Stop or show the conflict; never choose silently |

`Tested profile` is not the same as partner approval, accessibility compliance, semantic certainty, or cryptographic verification.

## Data lifecycle

For the current loopback pilot:

1. The panel validates the exact loopback service root and negotiates protocol versions and zero-action authority without page content.
2. Capture begins only after a visible user action, a successful fresh negotiation, and exact-origin permission.
3. The extension builds one bounded snapshot in memory.
4. The snapshot goes only to the loopback extension runtime.
5. The deterministic compiler returns a read-only result without storing page contents.
6. The side panel keeps only the current result needed for display.
7. Closing or replacing the result removes its in-memory source mapping.
8. Logs and evidence contain counts, status, fixture canaries, and test metadata, not captured page text.

Any remote service, persistence, telemetry, or aggregate reporting needs a new architecture decision, privacy review, public explanation, and tests before implementation.

For the proposed extension-local production target:

1. Capture still begins only after a visible user action and exact-origin permission.
2. The bounded snapshot moves from the content adapter to an extension-owned compiler worker while the side panel is open.
3. Compilation, profile resolution, verification, and presentation-plan construction make no application network request.
4. The worker returns only a verified read-only result and is discarded with the current view.
5. Page content, source selectors, and results remain out of extension storage, logs, diagnostics, crash reports, and retained evidence.
6. The loopback address setting and fixed localhost host permissions are removed only after the full cutover evidence passes.

## Delivery phases

1. Architecture and threat-model foundation (`HM-057`).
2. Adversarial privacy and page-structure proof (`HM-042`).
3. Stable semantic identity and grouped controls (`HM-043`).
4. Isolated extension-facing runtime (`HM-058`).
5. Versioned supported-site profiles (`HM-059`).
6. Extension presentation parity with the demo (`HM-060`).
7. Website-manifest fusion (`HM-045`) after provenance foundations are green.
8. Production runtime topology proposal (`HM-061`): planning deliverable complete; explicit operator acceptance and migration evidence pending.

The co-design protocol (`HM-047`) can be drafted independently, but effectiveness, accessibility, and child-readiness claims remain blocked on qualified external review.

## Permanent boundaries

- no automatic disability inference;
- no field-value or credential capture;
- no broad background page access;
- no live website execution in the read-only pilot;
- no hidden remote page delivery;
- no silent fallback from extension-local compilation to loopback or hosted processing;
- no website-approval or accessibility-compliance claim from a tested profile;
- no model authority over semantics, policy, or actions.
