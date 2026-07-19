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

**Decision:** inferred live graphs are labeled candidates. Only a future validated website-authored manifest could make meaning authoritative; v0.4 does not fetch or verify such a manifest, so every current live graph remains a candidate.

**Reason:** DOM structure can be incomplete, ambiguous, or adversarial. Confidence must not be confused with authority.

## ADR-008 — Synthetic consequential demos

**Decision:** transit submission and toy requests remain synthetic.

**Reason:** Build Week should demonstrate the interaction and safety model without exposing real accounts, payments, children, or public-service records.

## ADR-009 — One labelled live task area

**Decision:** before creating a live snapshot, choose one clearly labelled form or smallest supported group inside visible main content. Stop on tied candidates, enabled page items without clear labels, source links that cannot be exact, or more than 40 selected controls.

**Reason:** page-wide control capture mixes navigation and unrelated tasks, while guessing through ambiguous or unnamed markup can change meaning. Count-only scope evidence stays in the extension so the strict API snapshot does not gain a parallel source of authority.

## ADR-010 — Extension is the production pilot; demo is the vision surface

**Decision:** treat the browser extension as the canonical live product and the controlled synthetic demo as the clearest explanation of the product vision.

**Reason:** the demo has stronger hierarchy and progression but also contains fixture-only decisions, guards, support previews, and receipts. Moving its transaction behavior into a live-page surface would violate the read-only boundary. Only presentation patterns may be shared.

## ADR-011 — Public supported pages before arbitrary-web claims

**Decision:** prioritize exact public, no-login supported pages and keep generic pages explicitly experimental candidates.

**Reason:** visible page text can contain personal information even when field values are excluded. A supported profile can narrow capture and evidence while broader privacy and structure coverage matures.

## ADR-012 — Loopback-first compiler boundary

**Decision:** the normal extension pilot should send snapshots only to a loopback service. A hosted or remote compiler requires a new decision and consent model.

**Reason:** page structure and visible labels can be sensitive. Accepting arbitrary remote service addresses creates an avoidable exfiltration path before authentication, retention, deployment, and user-consent questions are answered.

## ADR-013 — Tested profile is not partner authority

**Decision:** store Human Mode's dated exact-page evidence in versioned supported-site profiles. Keep profiles separate from website-authored manifests.

**Reason:** a Human Mode test can support a dated trust label but cannot establish website approval or authoritative semantics. Partner manifests have different provenance and may still conflict with the current page.

## ADR-014 — Presentation order is not semantic dependency

**Decision:** represent the order used to explain steps separately from source-backed prerequisites.

**Reason:** DOM order is useful for a candidate walkthrough but does not prove that one field depends on the previous field. Treating order as dependency overstates page evidence.

## ADR-015 — Checkpointed unattended work

**Decision:** autonomous work uses finite tasks, tests, commits, and stopped processes rather than keeping a browser, server, or job running for the duration of the operator's absence.

**Reason:** checkpointed work is easier to review and roll back, prevents one failure from contaminating later tasks, and avoids unnecessary heat and resource use.

## ADR-016 — Separate negotiated extension runtime

**Decision:** export the read-only extension API as a separate four-route loopback application. Negotiate exact API, adapter, snapshot, and result versions plus zero-action authority before requesting website access. Keep deterministic compilation only on this surface.

**Reason:** a server being reachable does not prove that it understands the extension contract or preserves the read-only boundary. A narrow service prevents controlled demo actions, support previews, receipts, Studio routes, and optional model processing from becoming part of the live pilot contract. The showcase remains a separate local application.

## ADR-017 — Propose extension-local deterministic compilation as the production target

**Status:** proposal completed by `HM-061`; explicit operator architecture and privacy acceptance, implementation, and cutover evidence remain pending.

**Decision:** package the deterministic live compiler, verifier, supported profiles, and read-only presentation-plan builder with the extension and run compilation in an extension-owned worker while the side panel is open. Keep the Python loopback service as the development oracle and bounded pilot bridge until exact parity, privacy, performance, installed-browser, update, and rollback evidence passes. Do not silently fall back to loopback or remote processing. Treat a packaged local companion as a separately approved contingency and reject hosted page compilation for the read-only pilot.

**Reason:** extension-local compilation keeps bounded page evidence inside the browser, needs no new permission, works offline, removes local-process impersonation, and gives users one install and release channel. A companion preserves the current Python code but creates a second installer, updater, trust boundary, and support surface. A hosted compiler offers central updates but sends potentially personal visible page text off-device and creates permanent privacy, security, availability, incident, and operating-cost obligations. The migration risk is bounded by retaining Python as an oracle and stopping on any failed semantic, privacy, authority, performance, or release gate.
