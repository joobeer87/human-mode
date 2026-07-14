# Repository Map

## Semantic core

- `human_mode/models.py` — controlled fixture contracts.
- `human_mode/live_models.py` — strict live snapshot and compilation contracts.
- `human_mode/scenarios.py` — deterministic transit and toy graphs.
- `human_mode/compiler.py` — controlled scenario compilers and wording-only adapter application.
- `human_mode/live_adapter.py` — live page candidate graph, steps, and seven-check verifier.
- `human_mode/live_service.py` — isolated four-route loopback API, protocol negotiation, fixed errors, and deterministic extension compilation.
- `human_mode/verifier.py` — controlled fixture semantic checks.
- `human_mode/guard.py` — deterministic action and scoped-support policy.
- `human_mode/openai_adapter.py` — optional GPT-5.6 Responses API wording plan.
- `human_mode/api.py` — controlled showcase API, static product, and synthetic routes; not the extension runtime.

## Browser adapter

- `browser_extension/manifest.json` — MV3 and permission contract.
- `browser_extension/background.js` — side-panel behavior only.
- `browser_extension/content.js` — explicit-action task-area selection, redacted capture, and reversible source highlight.
- `browser_extension/sidepanel.*` — user-owned live compiler interface and count-only page-scope summary.
- `browser_extension/PRIVACY_MODEL.md` — capture and authority contract.

## Product and synthetic sources

- `static/index.html`, `styles.css`, `app.js` — controlled product runtime.
- `static/transit.html`, `toy.html` — controlled source tasks.
- `static/live_application.html` — unknown-page live-adapter fixture with privacy canaries.
- `static/live_scope/` — task-area fixtures for page chrome, ambiguity, labels, size, form ownership, source links, hidden text, and hostile highlight state.

## Contracts and evidence

- `schemas/` — generated JSON Schemas.
- `tests/fixtures/live_page_snapshot.json` — canonical live snapshot.
- `evidence/samples/` — generated examples.
- `evidence/screenshots/09_*`, `10_*` — live source and side-panel evidence.
- `evidence/live_adapter_smoke.json` — browser-harness result.

## Architecture and roadmap

- `docs/ARCHITECTURE.md` — current implementation architecture.
- `docs/TARGET_ARCHITECTURE.md` — target production-pilot boundaries and delivery phases.
- `docs/THREAT_MODEL.md` — hostile-page, privacy, service, evidence, and model threats.
- `docs/READ_ONLY_PRESENTATION.md` — extension UX boundary derived from the controlled demo.
- `docs/SUPPORTED_SITE_PROFILE.md` — versioned tested-page evidence contract.
- `docs/DOCUMENTATION_MAP.md` — source-of-truth routing for product and engineering documents.
- `docs/ROADMAP.md` — dependency-ordered delivery roadmap.
- `codex/AUTONOMOUS_ROADMAP.md` — finite unattended checkpoints and stop conditions.

## Validation

- `scripts/validate_extension.py` — MV3, permission, asset, and forbidden-operation checks.
- `scripts/live_adapter_smoke.py` — production script execution in serverless Chromium.
- `scripts/run_extension_service.*` — fixed-loopback launcher for the isolated extension runtime.
- `scripts/open_extension_review.ps1` — read-only Chrome, package, health, version, and zero-action readiness check.
- `scripts/validate_artifacts.py` — schemas and semantic routes.
- `scripts/e2e_smoke.py` — controlled desktop/mobile journeys.
- `.codex/validate_fast.sh` — agent pre/post contract.
