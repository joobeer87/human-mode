# Architecture Decisions

## ADR-001 — Human Mode is user-owned

**Decision:** launch from the browser or operating environment, not from a website-controlled disability bubble.

**Reason:** user preferences and supporter permissions should travel with the user and should not be disclosed to each website.

## ADR-002 — Compile tasks, not visual settings

**Decision:** the core artifact is an ActionGraph representing goal, information, decisions, disclosures, evidence, and actions.

**Reason:** text size, contrast, and spacing are already served by browsers, operating systems, and assistive technologies. Human Mode’s differentiation is goal-level task reconstruction and verification.

## ADR-003 — Live adapter is read-only

**Decision:** all live steps have `action_id=null`; source highlighting is the only page mutation.

**Reason:** arbitrary execution would create unacceptable semantic, privacy, and safety risk before partner manifests, user research, and adversarial validation.

## ADR-004 — No field-value capture

**Decision:** capture structure and labels only. Ordinary values are `not-inspected`; passwords are `sensitive-omitted`.

**Reason:** task mapping does not require user-entered content, and data minimization is a foundational product promise.

## ADR-005 — Optional origins, no global content script

**Decision:** inject on explicit action and request access for the active origin only.

**Reason:** an always-on overlay contradicts user ownership and increases privacy exposure.

## ADR-006 — GPT-5.6 is a constrained compiler stage

**Decision:** the model may propose presentation wording. Deterministic code preserves identity, optionality, consequences, risk, and authority and re-verifies the result.

**Reason:** the model should materially improve human presentation without becoming the source of transaction truth.

## ADR-007 — Candidate versus authoritative graphs

**Decision:** inferred live graphs are labeled candidate unless backed by a validated website manifest.

**Reason:** DOM structure can be incomplete, ambiguous, or adversarial. Confidence must not be confused with authority.

## ADR-008 — Synthetic consequential demos

**Decision:** transit submission and toy requests remain synthetic.

**Reason:** Build Week should demonstrate the interaction and safety model without exposing real accounts, payments, children, or public-service records.

## ADR-009 — One labelled live task area

**Decision:** before creating a live snapshot, choose one clearly labelled form or smallest supported group inside visible main content. Stop on tied candidates, enabled page items without clear labels, source links that cannot be exact, or more than 40 selected controls.

**Reason:** page-wide control capture mixes navigation and unrelated tasks, while guessing through ambiguous or unnamed markup can change meaning. Count-only scope evidence stays in the extension so the strict API snapshot does not gain a parallel source of authority.
