# HM-061 Evidence — Production Runtime Topology

## Scope

Task `HM-061` only. This architecture spike compares extension-local deterministic compilation, a packaged local companion, and a hosted compiler. It records a production target and bounded migration gates without changing runtime code, extension permissions, page capture, deployment, or website authority.

## Proposed decision

- **Proposed target:** bundled extension-local deterministic compilation in an extension-owned worker while the side panel is open.
- **Current bridge:** keep `human_mode.live_service:app` as the Python semantic oracle and bounded loopback pilot until all cutover evidence passes.
- **Contingency:** consider a signed packaged companion only through a new architecture and permission review if the extension-local spike fails.
- **Rejected for this pilot:** hosted page-snapshot compilation and every silent remote fallback.

The full comparison, consequences, gates, and stop rules are in `docs/RUNTIME_TOPOLOGY.md`. ADR-017 records the completed proposal and its pending explicit operator-review status.

## Evidence reviewed

Repository evidence:

- `AGENTS.md` and `browser_extension/AGENTS.md` for privacy, authority, and permission invariants;
- `browser_extension/manifest.json` for current Manifest V3 permissions, loopback hosts, optional page origins, service worker, side panel, and self-only content-security policy;
- `human_mode/live_service.py`, `human_mode/live_models.py`, `human_mode/live_adapter.py`, `human_mode/supported_profiles.py`, and `human_mode/verifier.py` for the current deterministic boundary and porting surface;
- `scripts/validate_extension.py` for forbidden permissions, remote addresses, and package constraints;
- `docs/TARGET_ARCHITECTURE.md`, `docs/THREAT_MODEL.md`, and `codex/KNOWN_LIMITATIONS.md` for visible-text exposure, loopback impersonation, version skew, logging, and current claim limits;
- current tests and browser evidence for the 40-control ceiling, 33 scoped/adversarial browser cases, zero field values, zero website actions, exact source evidence, and fail-closed behavior.

The operating-cost evidence is intentionally qualitative. It compares the required components and release channels, local installers, supported operating systems, runtime services, offline behavior, security boundaries, support surfaces, and incident duties. No provider quote, signing quote, staffing plan, support volume, traffic forecast, or measured porting estimate was available; those measurements are required before implementation scheduling or reconsideration of a companion or hosted service.

Current official Chrome evidence:

- [service-worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle): extension service workers are ephemeral, so compiler state cannot depend on their globals;
- [remote-hosted-code rules](https://developer.chrome.com/docs/extensions/develop/migrate/remote-hosted-code): browser-executed JavaScript and WebAssembly must be packaged with the extension;
- [Web Store update guidance](https://developer.chrome.com/docs/webstore/update/): package changes require a versioned submission and review; percentage rollout is limited to items over 10,000 seven-day active users;
- [Web Store rollback](https://developer.chrome.com/docs/webstore/rollback): the previous published package can be restored, while backward-compatible stored data remains the extension's responsibility;
- [user-data guidance](https://developer.chrome.com/docs/webstore/program-policies/user-data-faq): captured website content is user data even when handled locally;
- [native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging): a native companion would require the `nativeMessaging` manifest permission, which this repository currently forbids.

## Independent architecture and privacy review

Three read-only reviews independently scored the options against page-data exposure, browser constraints, update and rollback, observability, offline use, support, cost, and migration risk.

- Two reviews selected extension-local compilation as the long-term production target because it gives the strongest data locality, one install/update plane, offline use, no new permission, and the lowest recurring support burden.
- One review selected a signed companion as the shortest conditional v1 path because it preserves the current Python/Pydantic compiler, while agreeing that extension-local becomes preferable if exact parity is proven.
- All three rejected hosted page compilation for this pilot and required a separate explicit consent and threat-model decision before reconsideration.

The proposed decision prioritizes long-term product privacy and support while addressing the dissent through a fail-closed migration: Python remains the oracle, there is no production cutover until parity passes, and a companion remains a separately reviewed contingency.

## Closeout status

On 2026-07-19, the operator asked Codex to continue building after the HM-061 planning wave. That authorizes the next deadline-safe release work, but it is not recorded as explicit architecture and privacy acceptance. HM-061 is complete as a planning deliverable; its extension-local target remains proposed. `HM-062` owns the competition release candidate, while `HM-063` remains planned and unauthorized until the operator explicitly accepts the topology and protects the submitted release anchor.

## Acceptance review

| Requirement | Result |
|---|---|
| Compare all three topologies | Covered — `docs/RUNTIME_TOPOLOGY.md` contains one decision matrix. |
| Document page exposure, update/rollback, browser-store constraints, observability, offline use, support, and cost | Covered — every topic is recorded for every option; cost evidence is explicitly qualitative. |
| Reject values, broad permissions, background browsing, and hidden remote capture | Covered — permanent rejection rules apply to every topology. |
| Record a decision and migration consequences or bounded evidence plan | Covered — extension-local proposed; four cutover gates and a stop rule recorded. |
| Do not implement hosted topology | Covered — documentation, handoff state, and its validator only; no runtime or permission changes. |

The proposal passed three independent read-only architecture/privacy critiques. `HM-061` is complete because its comparison, decision proposal, consequences, and bounded evidence plan are recorded. Explicit operator architecture and privacy acceptance remains pending, so completion does not authorize the compiler migration or production cutover.

## Validation

Pre-change clean baseline:

- `.\.codex\setup.ps1` — pass; 26 generated artifacts unchanged, extension validation passed, and 234 tests passed with one existing Starlette/httpx deprecation warning.
- `.\.codex\validate_fast.ps1` — pass; UI and extension contracts, 34 handoff files, 21 task contracts, 198 indexed blobs, 26 generated artifacts, 8 schemas, 8 controlled routes, 1 live route, and 234 tests passed.

Proposal validation on 2026-07-15:

- three independent read-only architecture/privacy reviews — complete; two recommended extension-local as the long-term target, one recommended companion-first, and all rejected hosted page compilation;
- independent working-diff audit — initial changes requested for task-state honesty, browser process wording, and qualitative cost evidence; all three findings corrected before final validation;
- `git diff --check` — pass;
- `.\.venv\Scripts\python.exe scripts\validate_handoff.py` — pass; 34 handoff files, 21 task contracts, validation matrix, and no secret patterns;
- `.\.venv\Scripts\python.exe scripts\validate_publication.py` — pass; 200 staged Git-index blobs contained no secret patterns, private paths, or private habitat metadata;
- `.\.codex\validate_fast.ps1` — pass; UI and extension contracts, 34 handoff files, 21 task contracts, 200 indexed blobs, 26 current generated artifacts, 8 schemas, 8 controlled routes, 1 live route, supported profiles, and 234 tests passed. The only warning was the existing Starlette/httpx deprecation warning.

Planning closeout validation on 2026-07-19:

- three independent read-only closeout reviews — complete; unsupported operator-acceptance wording, competition-eligibility fail-closed handling, release-scope breadth, attestation commands, parity overclaim, and future task-state dead ends were corrected before final validation;
- `.\.codex\setup.ps1` — pass; 26 generated artifacts unchanged, extension validation passed, and 234 tests passed;
- `git diff --cached --check` — pass;
- `.\.venv\Scripts\python.exe scripts\validate_handoff.py` — pass; 34 handoff files, 23 task contracts, validation matrix, and no secret patterns;
- `.\.venv\Scripts\python.exe scripts\validate_publication.py` — pass; 200 staged Git-index blobs contained no secret patterns, private paths, or private habitat metadata;
- `.\.codex\validate_fast.ps1` — pass; UI and extension contracts, 34 handoff files, 23 task contracts, 200 indexed blobs, 26 current generated artifacts, 8 schemas, 8 controlled routes, 1 live route, supported profiles, and 234 tests passed. The only warning was the existing Starlette/httpx deprecation warning.

## Evidence boundary

This task does not prove that a JavaScript/TypeScript compiler exists, matches Python, meets the proposed latency target, makes zero network requests, works offline, survives extension lifecycle events, or rolls back safely. It also does not package a companion, authenticate a local process, create a hosted service, change permissions, or update the installed extension.

`HM-063` registers a separately scoped, detached feasibility spike after the competition release. It remains planned until explicit operator acceptance and submission-anchor protection. A later explicit integration and cutover task is still required before any production runtime change.

## Rollback

Revert the HM-061 planning closeout and the earlier topology documentation commit. This returns the topology to an explicit decision-required state and leaves the current Python loopback pilot unchanged. No runtime rollback is needed because HM-061 changes no runtime file.
