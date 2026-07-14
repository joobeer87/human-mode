# Supported-Site Profile Contract

Status: design contract for `HM-059`. No profile is authoritative website approval.

## Purpose

A supported-site profile records what Human Mode itself tested on one exact public page. It replaces hardcoded tested-page evidence in the renderer and narrows capture to known task structure.

It is different from a partner manifest:

- profile: Human Mode-authored, dated test evidence;
- manifest: website-authored task semantics discovered through an explicit declaration.

Both remain read-only.

## Required profile fields

- schema version and profile ID;
- exact HTTPS origin and path;
- public/no-login requirement;
- profile version and verifier version;
- task-area container anchors;
- minimum semantic anchors and accessible labels;
- expected grouped decisions and required/optional state;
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

1. origin and sanitized path match exactly;
2. the page is public and does not require a user account;
3. the profile is unexpired;
4. the expected task container resolves once;
5. required anchors and labels match;
6. task-area counts remain within declared bounds;
7. every source selector remains exact;
8. the current verifier supports the profile version.

Any failure falls back to **Untested page — draft to check** or stops when safe generic capture is not possible.

## Capture policy

A profile may reduce the capture surface by naming a tested container and minimal anchors. It cannot authorize additional origins, broader text capture, hidden content, values, credentials, or website actions.

## Storage and delivery

Profiles are versioned data validated at build time and runtime. Presentation code consumes normalized status and explanation; it does not embed page-specific dates, titles, or counts.

Profile renewal requires:

- rerunning the exact-page preflight and true extension journey;
- confirming zero values and zero actions;
- updating dated evidence;
- full validation and publication attestation.

## Conflict behavior

When a valid partner manifest disagrees with a tested profile or current page evidence:

- preserve all evidence separately;
- label the result conflicted;
- do not silently choose a source;
- do not show a tested or manifest-backed trust label;
- keep action authority at zero.
