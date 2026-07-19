# Human Mode Autonomous Roadmap

Session objective: make durable progress while the operator is away without expanding privacy, authority, permissions, external services, or product claims.

## Operating model

This is a checkpointed coding session, not a 48-hour process left running.

- Work on exactly one task at a time in dependency order.
- Run setup and a clean baseline before the first change.
- Commit each completed task separately.
- Run task-specific tests and the fast gate after each task.
- Run full browser/extension checks only for changes that affect those surfaces.
- Close Playwright browsers and temporary servers after finite checks.
- Do not leave the local app or Chrome running only to keep the session alive.
- Stop on a failed invariant, unclear semantic migration, new permission, secret, external authorization, or user-only review gate.

## Product direction locked for this session

1. The browser extension is the read-only production pilot.
2. The controlled demo is the product-vision and judge-explanation surface.
3. The demo's visual clarity may inform extension presentation.
4. Demo answer collection, simulated actions, support previews, receipts, and transaction controls may not move into the extension.
5. The source website remains the only real transaction surface.
6. The current normal pilot is public-page, no-login, loopback-first, and exact-origin permission only.
7. The proposed production target is bundled extension-local deterministic compilation, pending explicit operator architecture and privacy acceptance; the current loopback service remains the development oracle until cutover evidence passes.
8. Hosted page compilation is rejected for the read-only pilot. A packaged companion is contingency-only and needs a separate decision.
9. Generic page output remains an untested candidate.

## Wave A — architecture and contract foundation

Task: `HM-057`

Deliver:

- current versus target architecture;
- read-only threat model;
- supported-site profile contract;
- extension presentation contract;
- documentation source-of-truth map;
- updated task dependencies, worktree plan, roadmap, and decisions;
- task-board drift validation.

Exit gate:

- handoff validation;
- publication scan;
- fast validation;
- clean commit.

## Wave B — adversarial privacy and hostile structure

Task: `HM-042`

Priority cases:

- malicious values across form controls, hidden content, logs, API output, and screenshots;
- shadow DOM and cross-boundary structures;
- dynamic required/optional state;
- ambiguous buttons and duplicate IDs;
- radio/checkbox structure as privacy evidence before grouping;
- visible personal-text canaries;
- stale selectors and unsupported structures;
- plain fail-closed messages rather than guessed certainty.

Exit gate:

- every canary absent from retained artifacts and results;
- every live step source-linked, `action_id=null`, and `read_only=true`;
- extension validator, live browser harness, unit suite, and fast gate pass;
- schema/sample regeneration only through the generator.

## Wave C — stable identity and grouped controls

Task: `HM-043`

Starts only after `HM-042` completes.

Status: completed in the active integration branch; retain this wave as the regression contract.

Deliver:

- stable node and source identities from exact source evidence, not encounter-order suffixes;
- a graph content/version fingerprint that changes when emitted semantic or presentation order changes;
- separate presentation order from semantic dependency;
- fieldset/radio and related checkbox groups represented as one decision;
- per-choice labels and exact source selectors without values or checked state;
- stable graph and source IDs across unchanged captures and all modes;
- explicit schema migration and regenerated evidence when required.

Stop if grouping requires reading values, if a source selector cannot remain exact, or if existing privacy/authority tests regress.

## Wave D — isolated runtime, profiles, and presentation

Waves A–C and this implementation wave are green:

1. Completed `HM-058`: isolated the extension-facing runtime, negotiated contract versions and zero-action authority, and made the normal compiler address loopback-only.
2. Completed `HM-059`: moved exact-page evidence into strict versioned supported-site profiles. The Bank profile remains migration pending and Untested.
3. Completed `HM-060`: added one-step ClearStep, local Back and Next, complete visible help, local-only narration, distinct Focus and Trust hierarchy, a 12 px meaningful-text floor, narrow-panel reflow, and reduced motion without adding answers or website actions.

Completed `HM-061` recorded a decision-ready topology proposal:

- target extension-local deterministic compilation in a bundled worker owned by the open side panel;
- retain Python loopback as the semantic oracle and bounded pilot bridge during migration;
- stop cutover unless exact semantic/privacy parity, bounded performance, offline/no-network, true-extension, update, and rollback evidence passes;
- keep a packaged companion as a separately approved contingency only;
- reject hosted page compilation and any silent fallback.

The architecture task completed its planning deliverable without changing runtime code, permissions, or deployment. Explicit operator architecture and privacy acceptance remains pending. Completed `HM-062` owns the frozen competition release source, current controlled-demo assets, submission copy, and attestation boundary. Final video, Session ID, normal-Chrome/audio review, and eligibility remain separate pending checks. `HM-063` stays planned until both the architecture decision and release anchor are explicitly cleared. Detailed gates are in `docs/RUNTIME_TOPOLOGY.md`.

`HM-047` can prepare the ClearStep co-design protocol in a separate documentation lane, but completion still needs qualified review.

`HM-045` manifest fusion is stretch work after provenance/profile foundations. Do not start it as a shortcut around candidate uncertainty.

## Blocked work

- `HM-044`: no live GPT call without explicit operator authorization and a key.
- final ethics/accessibility approval for `HM-047`;
- normal-Chrome visual and audible approval;
- worktree deletion before ignored evidence and branch backup are reviewed;
- remote compiler deployment;
- production packaging or extension-local cutover before the HM-061 evidence gates are implemented in a separately scoped task;
- new extension permissions;
- real actions, child-readiness, effectiveness, compliance, or arbitrary-site claims;
- final narrated video, public video URL, primary Codex Session ID, and Quebec eligibility or gallery confirmation.

The normal-Chrome review must reload the current HM-060 source. The earlier operator report that the extension worked does not verify the new presentation, local-voice behavior, or the migration-pending Bank profile.

## Legacy worktree folders

The `human-mode-hm041`, `human-mode-hm046`, `human-mode-hm051`, `human-mode-hm052`, and `human-mode-hm053` folders are registered Git worktrees used for parallel task branches. They are not duplicate installations.

Current audit:

- all five worktrees are clean;
- their task changes are integrated by exact or component patch equivalence in the active branch;
- ignored local screenshots, virtual environments, caches, or logs may still exist;
- the public `origin` is configured for the attested active integration history; legacy task branch names are not separately pushed.

No worktree is deleted during this unattended session. Later cleanup should first preserve any wanted ignored evidence, remove folders with `git worktree remove` without `--force`, retain the branches, and run `git worktree prune`.

## Return review

The operator should receive:

- commits grouped by task;
- exact tests and pass/fail counts;
- current app/extension behavior;
- screenshots or evidence paths;
- manual checks still needed;
- worktrees intentionally retained;
- rollback command per task;
- the recommended next task.
