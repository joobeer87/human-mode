# Build and Validation Log

## Implemented product system

- Typed ActionGraph and Interaction Passport contracts.
- Deterministic compilers for 2 scenarios × 4 modes.
- Optional GPT-5.6 strict structured-output wording adapter.
- Semantic-preservation verifier.
- Deterministic action and authority guard.
- Exactly-one-node supporter sharing with consent and expiry.
- SHA-256 action/disclosure receipts.
- Synthetic source websites and source PDF.
- Responsive browser-stage UI, Action Map, Studio, and partner manifests.
- Visible compiler, progressive source evidence, and state-preserving mode transitions.
- Built-in 12-scene Demo Director with 90 seconds of minimum scene time and completion-aware narration.
- Automated current preview, contact-sheet, and silent storyboard capture; final narrated video remains operator-reviewed.
- JSON Schemas, fixtures, API tests, and Playwright journeys.

## Validation-driven patches

### Generic dashboard appearance

The v0.1 interface visually resembled an internal AI dashboard. v0.2 replaced it with a unified browser stage: the original website stays visible on the left and the verified adaptive interface appears on the right. ClearStep, PicturePath, Action Map, and Studio now have product-specific information architecture.

### Static showcase

The v0.2 interface demonstrated the product but did not make compilation legible. v0.3 added a four-stage compile theatre, evidence ribbon, source highlighting, mode crossfades, and a guided 90-second product sequence. The animation layer consumes real application state rather than fake rendered screenshots.

### Mode-state continuity

Changing interaction mode originally risked restarting the user’s work. Mode compilation now preserves compatible values and task position using semantic node identity. Scenario changes still reset incompatible state by design.

### Demo truth boundary

The guided demo was explicitly isolated as a presentation controller. It invokes ordinary controls and routes, scales timing only, and cannot modify canonical meaning or bypass consequence policy. Automated tests assert 12 scenes and exactly 90 seconds of nominal minimum scene time. Spoken playback may take longer so complete sentences are not cut off.

### Video-capture dependency

The inherited v0.3 recorder could encode deterministic browser frames with system FFmpeg and validate an MP4 with `ffprobe`. HM-062 found that neither tool is available in the current environment and does not relabel a silent draft as final. The v0.4 release capture now produces current stills and a 12-scene captioned storyboard; final narration, export, duration check, and public upload remain operator tasks.

### Artifact validator path

The original validator assumed the caller’s working directory. It now resolves the repository root from `__file__`, so validation works from any shell location.

### Mobile horizontal overflow

The browser toolbar widened the page by 27 pixels on a 390-pixel viewport. The grid and Passport control were constrained with `minmax(0, 1fr)`, fixed control width, and text ellipsis. E2E now asserts an overflow delta of at most one pixel.

### Mobile task priority

The source site initially appeared before the adapted task on narrow screens. The adaptive panel now sorts first so the user’s active task is not buried below an iframe.

### Scenario/graph mismatch

After switching from transit to toy, graph lanes updated but the inspector retained an old transit node. Scenario changes now reset graph selection, and browser tests assert that the toy inspector cannot contain transit content.

### Durable workspace recovery

An earlier temporary execution directory was cleared during a sandbox reset. Releases are now built and validated in timestamped durable artifact directories; no temporary tree is used as the final artifact.

## Remaining unverified capability

The optional live GPT-5.6 adapter is implemented but not live-smoke-tested because validation used no external API key. Deterministic compiler, verifier, action, API, desktop, mobile, evidence, cinematic, and capture paths are covered.

## HM-058 — isolated read-only extension runtime

- Exported a separate FastAPI application with four versioned read-only routes and no showcase, action, support, receipt, Studio, static, or documentation route.
- Restricted saved service roots to exact HTTP `127.0.0.1` or `localhost` and moved the default isolated service to port 8001.
- Added fresh health, version, capture, mode, and zero-action negotiation before origin permission, script injection, or capture.
- Removed model wording, passport, answer, and command fields from the extension compile envelope and forced deterministic local compilation.
- Added fixed typed error responses without rejected input, page content, or raw exception text.
- Added service-side and panel-side gates for request-bound, privacy-safe, verified, read-only, action-free results.
- Removed the production side-panel preview branch that depended on showcase routes.
- Added fixed-loopback launchers, a stronger Windows readiness helper, 28 focused service tests, and serverless browser evidence for negotiation ordering and unsafe-result refusal.

## HM-052 — supervised PicturePath concept

- Replaced the former five-step child transaction-style flow with three short steps: choose, understand **Ask only**, and ask a grown-up.
- Added adult setup for a generic trusted-grown-up role and simple rules before the child preview begins.
- Added two-or-three filtered large choices, inline complete product narration, and a persistent no-buy rule.
- Separated the child preview from the original site, navigation, Task details, website analytics, wording controls, and adult review content.
- Added a same-device adult review with no real request or purchase.
- Removed PicturePath from the 90-second primary Demo Director sequence and documented it as an optional concept review.
- Preserved the deterministic blocked-purchase guard and added browser and contract regression coverage.

## HM-053 — one clearly labelled live task area

- Replaced page-wide interactive capture with deterministic selection of one labelled main-content form or smallest supported group.
- Excluded navigation, banners, footers, links, inert or hidden content, and zero-size controls before task scoring.
- Required explicit page labels for data-entry controls; option text, technical IDs/names, values, and checked state cannot become fallback labels.
- Added fail-closed stops for tied regions, enabled unlabelled controls, and regions over 40 controls.
- Added a count-only extension-side scope summary without changing `LivePageSnapshot` or generated schemas.
- Added browser fixtures for navigation/header search noise, privacy canaries, tied forms, missing labels, oversized regions, smallest groups, labelled form roles, native form ownership, duplicate IDs, deep paths, hidden descendant text, heading bounds, hostile page-owned highlight state, stale-result cleanup, malformed scope, read-only compilation, and exact reversible source highlighting.

## v0.4 — live-page adapter and Codex handoff

- Added strict redacted live snapshot models.
- Added deterministic live candidate-graph compiler and seven semantic checks.
- Added user-owned Chromium MV3 side-panel extension with optional active-origin permission.
- Added zero-value capture, password omission, URL redaction, and source highlighting.
- Added optional GPT-5.6 wording-only pass with deterministic re-verification.
- Added 7 schemas total and 33 tests total.
- Added serverless production-script browser harness because managed Chromium blocks URL navigation and unpacked extensions in this environment.
- Added root/scoped AGENTS.md, Codex setup and validation scripts, task board, worktree plan, prompt pack, current state, and definition of done.
