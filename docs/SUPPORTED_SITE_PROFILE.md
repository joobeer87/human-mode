# Supported-Site Profile Contract

Status: implementation contract for `HM-059`. No profile is authoritative website approval.

## Purpose

A supported-site profile records what Human Mode itself tested on one exact public page. It replaces hardcoded tested-page evidence in the renderer and narrows capture to known task structure.

It is different from a partner manifest:

- profile: Human Mode-authored, dated test evidence;
- manifest: website-authored task semantics discovered through an explicit declaration.

Both remain read-only.

## Required profile fields

- schema version and profile ID;
- verification status: `verified` or `migration-pending`;
- exact HTTPS origin and path;
- public/no-login requirement;
- profile version and verifier version;
- task-area container anchors;
- minimum semantic anchors and accessible labels;
- exact enabled-control structure, required/optional state, and ordered choice labels;
- allowed bounded text kinds;
- expected inside/outside counts or ranges where stable;
- supported modes;
- checked timestamp and expiry timestamp;
- fixture or fingerprint reference;
- plain fallback reason;
- evidence provenance.

Profiles must not contain:

- form values or checked state;
- credentials, query parameters, or fragments;
- personal account paths or user identifiers;
- page actions or execution authority;
- a claim of website approval, endorsement, or compliance;
- arbitrary JavaScript or executable selectors.

## Matching

A profile matches only when:

1. the final HTTPS origin and path match exactly, including path case and trailing slash;
2. the page is public and does not require a user account;
3. the profile is unexpired;
4. the expected task container resolves once;
5. required anchors, control labels, control kinds, and required state match exactly;
6. every ordered choice label still matches, not only the number of choices;
7. task-area counts remain within declared bounds;
8. every source selector and compiled source link remains exact;
9. the current verifier supports the profile version.

Any failure falls back to **Untested page — draft to check** or stops when safe generic capture is not possible.

A `migration-pending` profile can narrow capture and detect drift, but it cannot produce a dated tested label. Only `verified` profiles with profile-aware preflight and true unpacked-extension evidence are eligible for that label.

Query parameters and fragments are removed from the captured page URL, but profile paths are never normalized into a different path. A profile for `/task/` does not match `/task`. Encoded separators, dot segments, credentials, non-HTTPS origins, private hosts, duplicate targets, and ambiguous profile matches are rejected.

Profile schema v1 intentionally supports enabled, ungrouped controls only. A profile containing a disabled control, grouped radio or checkbox decision, link control, explicit origin port, or non-ASCII origin/path is rejected. Group-aware profile semantics require a future schema version that fingerprints compiler bindings rather than pretending each raw member becomes a separate step. The generic live adapter still handles the safe native groups already covered by HM-043; they simply cannot earn a profile-backed dated label under v1.

## Capture policy

A profile may reduce the capture surface by naming a tested container and minimal anchors. It cannot authorize additional origins, broader text capture, hidden content, values, credentials, or website actions.

The capture plan uses a small declarative grammar such as a unique element ID, exact accessible names, element kinds, and required state. It never contains CSS, XPath, JavaScript, or another executable selector language. The browser adapter first establishes its ordinary safe task candidate. A profile may keep that candidate or a safe descendant; it may not select an ancestor, an unrelated region, or page content that the generic safety gate excluded.

The current page supplies all captured text, semantics, required state, grouping, and source selectors. Profile data only checks that evidence. It never overwrites page meaning and never enters the compile request.

Before showing a dated tested label, the extension checks the profile at capture time and again after compilation. Changes to the page, container, controls, choices, required state, scope counts, source links, or expected read-only steps downgrade the result to **Untested**. An unsafe or ambiguous generic capture stops before anything is sent.

## Storage and delivery

Profiles are versioned data validated at build time, service load time, and in the extension. The profile-list version is part of extension/service negotiation. Presentation code consumes normalized status and formats a fixed explanation; it does not embed page-specific URLs, dates, titles, counts, approval claims, or endorsement text.

Files and responses are byte-bounded. Nested fields reject unknown keys and type coercion. Duplicate JSON keys, profile IDs, exact targets, anchors, and unsupported schema or verifier versions fail closed. A malformed registry is a runtime compatibility failure, not an empty registry.

A `verified` profile requires exactly two separate passing records:

- `human-mode-supported-profile-preflight/1` for the exact-page profile-aware preflight;
- `human-mode-supported-profile-extension-e2e/1` for the true unpacked-extension journey.

Both records must name the exact profile ID and version, verifier version, fingerprint ID, origin, path, checked timestamp, and actual run timestamp. `checked_at` means verification completed: each run must finish during the preceding 24 hours and no later than that timestamp. This prevents the panel from showing a tested label before a future-dated proof supposedly occurred. Both records must report `profile_aware: true`, `profile_match: true`, `field_values_read: 0`, `website_actions_used: 0`, and `browser_errors: 0`.

The preflight record must separately prove that robots policy allowed the exact page, the final page still matched the profile, the page was public without login, the expected control count matched, and no sensitive controls were found. The extension record must separately prove a true unpacked MV3 context, the current content protocol, the exact-origin permission, the required toolbar-to-highlight-removal sequence, at least one visible render receipt, the post-compile profile recheck, and reversible source highlighting. Renaming two otherwise identical files is not enough.

Both records carry two digests. `semantic_contract_sha256` is the canonical SHA-256 digest of the complete semantic profile contract: target, capture plan, expected controls and ordered choices, mode fingerprints, dates, fallback, and claim boundaries. Verification status, evidence paths, and provenance metadata are excluded so evidence gathered while the profile is pending can authorize promotion without a circular or self-invalidating hash. `source_revision_sha256` is recomputed over a fixed sorted allowlist of the extension, read-only runtime, and evidence-runner source files. It prevents old proof from being attached to changed product code. A missing, extra, failed, duplicate, stale, differently bound, or malformed record makes the profile ineligible for `verified` status.

The published JSON Schema includes the high-value `verified` versus `migration-pending` provenance conditions and requires fixed discriminator fields. The strict Pydantic loader remains authoritative for cross-field semantic rules that ordinary JSON Schema cannot express, such as exact control-to-step binding.

Expiry is applied while matching, not while building. An expired historical profile remains valid repository data so old commits stay reproducible, but it can no longer produce a tested label.

Profile renewal requires:

- rerunning the exact-page preflight and true extension journey;
- confirming zero values and zero actions;
- updating dated evidence;
- full validation and publication attestation.

Migrating older count-only evidence does not verify a richer profile. If retained evidence does not attest the declared container, complete control semantics, exact ordered choice labels, and current extension journey, the profile remains `migration-pending` until the renewal sequence passes.

## Conflict behavior

When a valid partner manifest disagrees with a tested profile or current page evidence:

- preserve all evidence separately;
- label the result conflicted;
- do not silently choose a source;
- do not show a tested or manifest-backed trust label;
- keep action authority at zero.
