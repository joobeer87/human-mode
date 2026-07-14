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
explicit toolbar action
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
local FastAPI live compile route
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
2. The side panel can currently save any HTTP or HTTPS compiler address. The normal pilot should be loopback-only until remote processing has a separate consent and security decision.
3. The controlled demo routes and live read-only route share one FastAPI application. The extension-facing contract should be smaller than the showcase contract.
4. Tested-page evidence is embedded in presentation JavaScript instead of a versioned profile.
5. DOM order is currently used as a step sequence and can be mistaken for a real semantic dependency.
6. Controls without durable source identity can change IDs when nearby markup changes.
7. English keyword inference is useful for a candidate view but is not authoritative transaction meaning.

These are architecture risks, not permission to expand capture or authority.

## Target flow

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

The normal pilot should expose only:

- health and compatible API version;
- read-only capabilities and supported modes;
- supported-site profile metadata;
- strict read-only compilation.

Controlled scenario actions, support previews, receipts, Studio analytics, and fixture manifests belong to the showcase application, not the extension-facing contract.

## Trust states

| State | Meaning | Public wording boundary |
|---|---|---|
| Candidate | Inferred from the current page | Untested draft; check against the website |
| Tested profile | Human Mode tested an exact public page and the profile still matches | Dated Human Mode test; not website approval |
| Manifest-backed | A valid website-authored manifest supports the current page evidence | Website instructions found; still read-only |
| Conflicted | Page and profile or manifest evidence disagree | Stop or show the conflict; never choose silently |

`Tested profile` is not the same as partner approval, accessibility compliance, semantic certainty, or cryptographic verification.

## Data lifecycle

For the production pilot:

1. Capture begins only after a visible user action and exact-origin permission.
2. The extension builds one bounded snapshot in memory.
3. The snapshot goes only to the configured loopback compiler.
4. The compiler returns a read-only result without storing page contents.
5. The side panel keeps only the current result needed for display.
6. Closing or replacing the result removes its in-memory source mapping.
7. Logs and evidence contain counts, status, fixture canaries, and test metadata, not captured page text.

Any remote service, persistence, telemetry, or aggregate reporting needs a new architecture decision, privacy review, public explanation, and tests before implementation.

## Delivery phases

1. Architecture and threat-model foundation (`HM-057`).
2. Adversarial privacy and page-structure proof (`HM-042`).
3. Stable semantic identity and grouped controls (`HM-043`).
4. Isolated extension-facing runtime (`HM-058`).
5. Versioned supported-site profiles (`HM-059`).
6. Extension presentation parity with the demo (`HM-060`).
7. Website-manifest fusion (`HM-045`) after provenance foundations are green.
8. Production runtime topology decision (`HM-061`).

The co-design protocol (`HM-047`) can be drafted independently, but effectiveness, accessibility, and child-readiness claims remain blocked on qualified external review.

## Permanent boundaries

- no automatic disability inference;
- no field-value or credential capture;
- no broad background page access;
- no live website execution in the read-only pilot;
- no hidden remote page delivery;
- no website-approval or accessibility-compliance claim from a tested profile;
- no model authority over semantics, policy, or actions.
