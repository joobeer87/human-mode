# HM-057 Evidence — Long-term architecture and autonomous roadmap

## Outcome

Completed on 2026-07-14. This task changed planning, contracts, validation, and documentation only; it did not change runtime behavior, extension permissions, schemas, or website authority.

The architecture now distinguishes:

- the controlled synthetic demo as the product-vision surface;
- the browser extension as the canonical read-only live pilot;
- a current DOM-only, bounded capture flow from future supported-profile and manifest evidence;
- Human Mode-tested profiles from website-authored manifests;
- presentation order from real semantic dependency;
- the current configurable service address from the loopback-only pilot target.

The dependency-ordered roadmap is HM-042 privacy proof, HM-043 stable identity/grouping, then runtime isolation, supported profiles, and extension presentation parity. GPT evidence remains authorization-blocked.

## Worktree finding

The extra `human-mode-hm041`, `human-mode-hm046`, `human-mode-hm051`, `human-mode-hm052`, and `human-mode-hm053` folders are clean registered Git worktrees created for parallel task branches. They are not duplicate products. Their task behavior is integrated through exact or component patch equivalence, but ignored evidence and lack of a configured remote make deletion an operator-reviewed maintenance step. No worktree or branch was removed.

## Files changed

- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/PRODUCT_SPEC.md`
- `docs/ROADMAP.md`
- `docs/TARGET_ARCHITECTURE.md`
- `docs/THREAT_MODEL.md`
- `docs/READ_ONLY_PRESENTATION.md`
- `docs/SUPPORTED_SITE_PROFILE.md`
- `docs/DOCUMENTATION_MAP.md`
- `codex/AUTONOMOUS_ROADMAP.md`
- `codex/ARCHITECTURE_DECISIONS.md`
- `codex/CURRENT_STATE.json`
- `codex/DEFINITION_OF_DONE.md`
- `codex/HANDOFF_MANIFEST.json`
- `codex/KNOWN_LIMITATIONS.md`
- `codex/PR_CHECKLIST.md`
- `codex/PROMPT_PACK.md`
- `codex/REPO_MAP.md`
- `codex/START_HERE.md`
- `codex/TASK_BOARD.json`
- `codex/TASK_BOARD.md`
- `codex/VALIDATION_MATRIX.json`
- `codex/WORKTREE_PLAN.md`
- `scripts/validate_handoff.py`
- `codex/HM-057_EVIDENCE.md`

## Validation

- `.\\.codex\\setup.ps1` — pass; 24 generated artifacts unchanged and 114 tests passed
- baseline `.\\.codex\\validate_fast.ps1` — pass; 31-file update not yet applied at baseline
- `.\\.venv\\Scripts\\python.exe scripts/validate_handoff.py` — pass; 31 required handoff files and 21 task contracts
- JSON parsing for task board, current state, handoff manifest, and validation matrix — pass
- `git diff --check` — pass
- staged publication scan — pass; 168 indexed blobs contain no secret or private-path patterns
- post-change `.\\.codex\\validate_fast.ps1` — pass; 31 handoff files, 21 task contracts, 168 indexed blobs, 24 current generated artifacts, 7 schemas, 8 fixture routes, 1 read-only live route, and 114 tests

The suite reports one existing Starlette/HTTPX deprecation warning. It does not affect the pass result and is not a reason to change dependencies during this documentation task.

## Unresolved limitations

- Visible non-field page text can still contain personal information; the pilot remains appropriate for public no-login pages.
- The current service-address control accepts HTTP or HTTPS; loopback-only enforcement is planned in HM-058.
- The current FastAPI application still serves controlled and live routes together.
- Tested-page evidence remains embedded in side-panel JavaScript until HM-059.
- Normal-Chrome extension operation is operator-reported; exact-page visual and audible review remains manual.
- Legacy worktrees remain on disk intentionally.

## Rollback

Revert the HM-057 commit. No runtime, permission, or schema migration is required.
