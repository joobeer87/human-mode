# Human Mode Production Runtime Topology

Status: `HM-061` decision proposal completed on 2026-07-19. Explicit operator architecture and privacy acceptance remains pending, and the migration is not implemented.

## Proposed decision

Human Mode should target **extension-local deterministic compilation** for the read-only production product.

The bounded page snapshot, deterministic compiler, verifier, supported-site profiles, and read-only presentation-plan builder will be packaged with the browser extension. Compilation will run in an extension-owned worker while the side panel is open. It will not depend on long-lived Manifest V3 service-worker memory, a local server, or a remote compiler.

The current Python loopback service remains a **development oracle and pilot bridge** until an extension-local implementation proves exact semantic, privacy, authority, and performance parity. It is not the proposed consumer production runtime.

A signed packaged companion is the contingency if the extension-local evidence gates fail. It requires a separate architecture and permission review before production work begins.

A hosted compiler that receives page snapshots is **rejected for the read-only pilot**. It must never be a silent fallback.

## Permanent rejection rules

No topology is acceptable if it needs or introduces:

- field values, checked state, files, passwords, cookies, storage, history, payment data, credentials, query parameters, or URL fragments;
- broad browser permissions, a global content script, or background browsing;
- hidden delivery of page content to a remote system;
- raw page content in logs, telemetry, crash reports, diagnostics, or retained evidence;
- website actions or model authority over meaning, requirements, consequences, or policy.

These rules take priority over convenience, operating cost, and migration speed.

## Options considered

| Topic | Extension-local compiler | Packaged local companion | Hosted compiler |
|---|---|---|---|
| Page-data exposure | Snapshot stays in browser-managed extension contexts. It may cross extension execution contexts, but not a separately installed local-service or application-network boundary. | Snapshot crosses loopback into a second local process. It stays on the device but adds caller and service-identity risk. | Snapshot leaves the device. Visible labels and instructions can contain personal information even when form values are excluded. |
| Browser permissions | Needs no new permission. After cutover, the two fixed loopback host permissions and service-address setting can be removed. | Current HTTP design can retain fixed loopback hosts but needs authenticated pairing. Native messaging would add a permission that the current repository forbids. | Would replace loopback hosts with a fixed HTTPS service origin and create a new disclosure and consent boundary. |
| Browser-store fit | All executable code is bundled and reviewable. One extension package owns compiler and UI versions. | Store extension plus an independently installed, signed operating-system package. Version skew and installation failures become product concerns. | Extension stays small, but remote processing must be fully disclosed and still cannot deliver executable code to the extension. |
| Update and rollback | One reviewed store update. Compiler, verifier, profiles, and UI roll forward or back together. Stored data must remain backward compatible. | Two signed update channels must be coordinated, with last-known-good rollback and safe version mismatch handling. | Server can change quickly, but client/server compatibility and server rollback become separate release planes. |
| Observability | Lowest by design. Local diagnostics may contain only versions, fixed phase/error codes, and counts. | Local process can expose health data, but request, response, proxy, updater, and crash logs create more leak surfaces. | Central monitoring is easiest, but also creates the largest privacy and breach radius. Raw payload logging remains prohibited. |
| Offline use | Yes, after installation. | Yes, if the process is installed, healthy, and starts correctly. | No. Network or service failure blocks the product. |
| Support burden | One install and one runtime. Main burden is the initial parity migration and store release discipline. | Highest routine burden: installer, code signing, startup, port conflicts, antivirus, firewall, updates, uninstallation, and browser/OS variations. | No local installer, but permanent service availability, authentication, privacy, abuse, incident, and billing support. |
| Operating cost | Qualitative estimate: high one-time engineering effort; low recurring infrastructure burden. | Qualitative estimate: moderate initial migration effort and no cloud compute, but high ongoing packaging and support burden. | Qualitative estimate: ongoing hosting, monitoring, security, privacy, incident-response, and abuse-control burden. |
| Decision | **Proposed production target.** | **Contingency only.** | **Rejected for this pilot.** |

## Why extension-local wins

1. It best matches the user-owned product boundary: page evidence stays in browser-managed contexts owned by the packaged extension the user invoked.
2. It removes the unauthenticated loopback process boundary and the risk that another local process occupies the expected port.
3. It gives users one installation, one update channel, one rollback unit, and normal offline use.
4. It needs no new Chrome permission and can remove loopback host access after cutover.
5. Its main disadvantage—the Python-to-packaged-JavaScript migration—is bounded and testable before the current compiler is retired.

The decision does not authorize a quick rewrite. The existing Python/Pydantic implementation remains the semantic oracle until the evidence below passes.

The operating-cost comparison is qualitative. It is based on the number of install/update channels, required runtime services, operating-system packaging, offline behavior, security boundaries, and incident duties. No cloud quote, signing quote, staffing plan, support volume, or measured migration estimate was available. Before implementation is scheduled, a follow-up task must estimate the porting effort and bundle size; before any companion or hosted reconsideration, it must also estimate supported operating systems, signing/updater work, expected traffic, service reliability, monitoring, incident response, and privacy/compliance work.

## Browser and store constraints

- Manifest V3 extension service workers may stop after inactivity and lose global state. Compiler state therefore belongs in a short-lived extension worker owned by the open side panel, with each request self-contained and cancellable.
- All executable JavaScript and WebAssembly used by the extension must be packaged with it. No compiler code may be fetched or executed remotely.
- The first migration should use bundled JavaScript or TypeScript and preserve the current self-only content-security policy. A Python-in-WebAssembly runtime is not the default because it increases package size and would require a separate content-security review.
- Chrome Web Store compiler changes require a new extension package and review. Early releases cannot assume percentage rollout, which is currently available only to items with more than 10,000 seven-day active users.
- Store rollback can republish the previous package, but backward-compatible local storage and a tested rollback drill are still required.
- Profiles remain packaged for the first production cutover. Any later remote data-only profile update path needs signed content, strict validation, rollback, and a separate decision because profile data can affect trust labels and capture scope.

Official Chrome references reviewed for this decision:

- [Extension service-worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle)
- [Manifest V3 remote-hosted-code rules](https://developer.chrome.com/docs/extensions/develop/migrate/remote-hosted-code)
- [Chrome Web Store updates](https://developer.chrome.com/docs/webstore/update/)
- [Chrome Web Store rollback](https://developer.chrome.com/docs/webstore/rollback)
- [Chrome Web Store user-data guidance](https://developer.chrome.com/docs/webstore/program-policies/user-data-faq)
- [Native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)

## Migration plan and evidence gates

No user-facing cutover occurs until every gate passes.

### Gate 1 — narrow implementation scope

- Port only the deterministic live snapshot contracts, compiler, supported-profile resolver, verifier, and read-only presentation-plan builder.
- Exclude FastAPI, model calls, controlled-demo actions, answers, receipts, supporter flows, Studio, and static showcase routes.
- Bundle all executable logic and production profile data. Add no permission, remote code, `eval`, or runtime code download.

### Gate 2 — exact semantic and privacy parity

- Compare canonical extension-local output with the Python oracle across every current unit/API fixture and all 33 live browser-harness cases.
- Require exact parity for stable IDs, order, optionality, required state, choices, source references, consequences, warnings, trust state, and fail-closed errors. Only explicitly nondeterministic envelope fields may be excluded from comparison.
- Require every live step to retain an exact source node, `action_id=null`, `metadata.read_only=true`, and a passing deterministic verification result.
- Prove that unknown properties, ambiguous structure, stale source identity, unsupported controls, and malformed profiles still fail closed.

### Gate 3 — runtime, offline, and leak proof

- Compile the maximum supported 40-control snapshot without blocking side-panel interaction. Initial acceptance target: 50 consecutive runs with p95 compilation below 500 ms on the supported Windows pilot machine.
- Fail closed on worker cancellation, termination, timeout, extension reload, profile corruption, or version mismatch. Never render a stale result.
- Run with the loopback companion stopped and outbound network blocked. Prove zero application network requests during capture, compilation, verification, and rendering.
- Prove that page URL paths, labels, selectors, instructions, snapshots, and results enter neither extension storage nor console, telemetry, diagnostics, crash evidence, or retained artifacts.

### Gate 4 — installed-browser and release proof

- Pass the existing privacy, authority, profile, presentation, source-highlight, redirect, size, and mismatch suites.
- Pass a true unpacked-extension journey for every mode, then a current normal-Chrome visual, keyboard, narration, offline, update, and rollback review.
- Add a privacy-safe local support export limited to extension/compiler/profile versions, fixed phase and error code, bounded counts, and timestamps. It must contain no origin, URL, page text, labels, selectors, user goal, or raw exception.
- Remove loopback settings and localhost host permissions only after the extension-local journey passes. There is no production fallback to loopback or hosted processing.

### Stop rule

Any semantic, privacy, authority, performance, store-policy, or rollback failure stops the cutover. The Python loopback oracle remains available for development comparison. A packaged companion spike may then be proposed, but it cannot inherit production approval from this decision.

## Packaged-companion contingency gates

If extension-local compilation fails its bounded spike, a new decision must cover at least:

- signed, reproducible, least-privilege installation and uninstallation on each supported operating system;
- authenticated, replay-resistant pairing between the exact production extension and the expected local process;
- defense against raw local HTTP callers and a fake process occupying the expected port;
- fixed loopback-only binding, no inbound firewall rule, and no configurable LAN or remote address;
- coordinated compatibility, signed updates, downgrade refusal, atomic last-known-good rollback, and offline startup;
- request, response, proxy, updater, crash, and diagnostic logging that cannot retain captured page content;
- explicit browser-permission review. `nativeMessaging` remains forbidden unless a new approved ADR changes that rule.

CORS, Host checks, and version negotiation are useful controls, but they do not authenticate a local process.

## Hosted-service rejection and reopening boundary

Hosted page compilation remains prohibited. Central updates and monitoring do not outweigh sending potentially personal page text off-device.

Reconsideration requires a new operator-approved architecture decision, privacy impact review, threat model, and public consent design. At minimum it must prove visible informed opt-in before capture, a fixed HTTPS destination, authenticated encrypted transport, no automatic remote fallback, public/no-login scope, explicit retention and deletion, raw-body exclusion across proxies/WAF/APM/logs/crash reports/backups, abuse controls, incident response, cost limits, and unchanged zero-value/zero-action verification.

Field-value capture, broad permissions, background browsing, hidden remote delivery, raw page logging, website action authority, and model authority are permanent rejection conditions rather than reopenable trade-offs.

## Decision consequences

- The current loopback service remains supported only for development, automated comparison, and the bounded pilot while migration evidence is built.
- No packaging work, native-messaging permission, cloud service, or remote compiler is authorized by `HM-061`.
- Explicit operator architecture and privacy acceptance is required before `HM-063` can move from planned to ready. The registered detached spike does not authorize integration or cutover.
- Any implementation and later cutover task must preserve the Python compiler as the oracle and make the extension-local work reversible.
- The first public production claim remains blocked until extension-local parity, installed-browser, release, and operator review evidence exists.
