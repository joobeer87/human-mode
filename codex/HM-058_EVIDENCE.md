# HM-058 Evidence — Isolated Read-Only Extension Runtime

## Scope

Task `HM-058` only. The controlled showcase remains in `human_mode.api:app`. The browser extension now uses `human_mode.live_service:app`, a separate loopback application with exactly four product routes:

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/extension/v1/health` | Fixed local read-only service identity |
| POST | `/api/extension/v1/capabilities` | Exact API, adapter, snapshot, result, capture, mode, and authority negotiation |
| GET | `/api/extension/v1/profiles` | Empty versioned profile list until `HM-059` |
| POST | `/api/extension/v1/compile` | Strict deterministic read-only compilation |

API documentation, static files, sample pages, demo actions, guard, support, receipt, Studio, and fixture-manifest routes are absent from this application.

## Implemented boundary

- The normal launcher binds the extension service to `127.0.0.1:8001`.
- The side panel accepts only exact HTTP `127.0.0.1` or `localhost` roots with an optional valid port. Remote hosts, alternate numeric forms, HTTPS, credentials, paths, queries, fragments, port zero, and IPv6 are rejected before any request.
- A fresh health and capability check completes before origin permission, injection, capture, or compilation on every **Make my view** action.
- After injection, a side-effect-free content-status check proves the exact content protocol, adapter, and snapshot versions before a versioned capture message. Older retained listeners cannot answer the current capture or highlight message names.
- Exact versions are negotiated for `human-mode-extension-api/1`, `human-mode-live-adapter/0.4`, `human-mode-live-page/0.4`, and `human-mode-live-result/0.4`.
- The compile envelope contains only versions, the strict snapshot, selected mode, and optional goal. It cannot enable model wording, pass a supporter passport, store answers, or name a command.
- The service constructs `LiveCompileRequest` with `prefer_live_ai=false` and rejects output that is not deterministic, request-bound, privacy-safe, verified, read-only, and action-free.
- The panel independently checks the result before rendering or recording its count-only receipt. It never displays service-provided error text.
- Fixed typed errors do not echo rejected fields, version values, page content, schema locations, exception text, or privacy canaries.
- Manifest V3 permissions, optional-site access, no-global-content-script policy, and zero website actions are unchanged.
- The old `humanModeBackend` storage key is ignored; the strict local address uses `humanModeServiceAddressV1`.
- The production `?preview` branch was removed so side-panel code no longer calls showcase live routes.

## Evidence

- `evidence/live_adapter_smoke.json`
  - schema `human-mode-live-adapter-smoke/1.2`;
  - task `HM-058`;
  - Chromium `148.0.7778.96`;
  - 32 retained adversarial scope fixtures and 29 HTML fixture files;
  - zero browser errors;
  - loopback, negotiation ordering, isolated envelopes, mismatch, unsafe-result, old-storage, and raw-error-text gates passed.
- `tests/test_live_service.py`
  - exact route inventory and absence of showcase routes;
  - every version mismatch;
  - deterministic no-model compile input;
  - fixed canary-safe validation, compile, unexpected, Host, route, and method failures;
  - unsafe, stale, wrong-mode, wrong-source, remote-compiler, and privacy-bearing result rejection;
  - extension-only CORS and empty versioned profile list.

## Validation recorded during implementation

- clean pre-change setup and split fast baseline: pass; 139 tests and 24 generated artifacts current;
- focused runtime tests: pass;
- combined showcase API, live adapter, and extension-runtime tests: pass;
- `python scripts/validate_extension.py`: pass;
- `python scripts/live_adapter_smoke.py`: pass; 32 scope fixtures, 29 HTML fixtures, zero browser errors;
- JavaScript syntax and `git diff --check`: pass.
- `.\.codex\validate_fast.ps1`: pass after integration;
  - 167 tests passed;
  - 32 handoff files and 21 task contracts passed;
  - 190 indexed blobs passed the final staged publication scan;
  - 24 generated artifacts were current;
  - 7 schemas, 8 fixture routes, and the showcase live route passed.

The only warning is the existing Starlette TestClient/httpx deprecation notice.

## Evidence boundary

This browser evidence is the finite serverless production-script harness, not a current unpacked-extension run. Earlier HM-041 and HM-046 unpacked evidence predates HM-042, HM-043, and HM-058. Reloading the unpacked extension, starting the isolated service, and repeating the exact-page visual journey remain reviewer checks.

The showcase and extension service are logically separated, but the extension service is still a developer-run Python process. It is not yet a packaged, authenticated, or operating-system-sandboxed companion. `HM-061` owns that topology decision.

## Rollback

Revert the HM-058 commit. This restores the combined showcase live route and the previous service-address handling. Do not selectively retain the new side-panel envelope without the matching service, or vice versa. Privacy, exact-origin permission, and zero-action tests must remain in any rollback.
