# Copy-ready Codex Prompts

## HM-041 — true extension runtime

> Read AGENTS.md, browser_extension/AGENTS.md, codex/CURRENT_STATE.json, and task HM-041. Work only on HM-041 in a clean worktree. Load the unpacked MV3 extension in an unrestricted Chromium profile, automate the synthetic live-page flow, intercept the redacted request payload, prove privacy canaries are absent, compile and highlight a source, record browser/version/errors/screenshots in evidence/extension_e2e.json, update CURRENT_STATE, and run the required validation. Do not add action authority or broaden permissions.

## HM-042 — adversarial privacy fixtures

> Read AGENTS.md, tests/AGENTS.md, browser_extension/AGENTS.md, and task HM-042. Add bounded hostile-page fixtures for duplicate IDs and ARIA references, unlabeled controls, all visually hidden controls, password values, visible-text canaries, radio groups, open shadow roots, dynamic required state, ambiguous buttons, and hostile console errors. Harden the adapter only where a failing test proves the need. Validation errors and retained evidence must not echo rejected request input or hostile page text. No source value may appear in any snapshot, log, result, panel, or screenshot. Preserve action_id=null and least-privilege permissions. Update generated artifacts through their scripts and return exact pass counts.

## HM-043 — stable semantic graph

> Read AGENTS.md, human_mode/AGENTS.md, and task HM-043. Design deterministic semantic IDs derived from stable source evidence, not capture order. Group fieldset/radio controls into one decision with choices while preserving per-choice source selectors. Add cross-capture and cross-mode identity tests. Do not weaken privacy or live read-only authority. Update architecture decisions if the identity contract changes.

## HM-044 — GPT-5.6 live smoke

> This task is blocked until the operator explicitly authorizes an API call and provides credentials through the environment. After authorization, read AGENTS.md and HM-044. Use the official Responses API path already present. Capture pre-model steps, wording-only plan, post-model steps, semantic diff, verifier outcome, latency, and available token metadata. Prove an adversarial request cannot add authority. Store no key or private field value. Fall back deterministically on every failure.

## HM-057 — architecture and autonomous roadmap

> Read AGENTS.md and the full Codex handoff. Reconcile current code, task contracts, architecture, threat model, roadmap, and documentation sources before product changes. Clearly separate the synthetic controlled demo from the read-only extension pilot. Register future work with dependencies, tests, rollback, and stop conditions. Do not change runtime behavior, delete worktrees, authorize GPT calls, or overstate planned controls as implemented. Add a validator that keeps the Markdown task table synchronized with TASK_BOARD.json.

## HM-058 — isolated read-only runtime

> Start only after HM-043. Give the extension a versioned read-only service boundary and make the normal pilot loopback-only. Negotiate snapshot, result, and adapter versions before origin permission or page capture, and stop mismatches with one fixed public message. Keep controlled demo actions, support previews, receipts, and Studio routes out of the extension-facing contract. Preserve every privacy, CORS, permission, and zero-action test. Remote page processing requires a separate approved architecture decision.

## HM-059 — supported-site profiles

> Start only after HM-058. Move exact-page test evidence out of side-panel presentation code into strict versioned profiles with exact origin/path, public-page requirement, capture anchors, expected semantics, verifier version, checked date, expiry, and fail-closed drift behavior. A profile is Human Mode test evidence, not website approval or manifest authority.

## HM-060 — extension presentation parity

> Start only after HM-043 and HM-058. Bring the controlled demo's one-step hierarchy, progress, complete help and narration, and strong Focus/Trust presentation to the extension. Do not add inputs, answer collection, receipts, simulated completion, or website commands. Preserve source highlighting, keyboard access, reduced motion, narrow-panel reflow, and a 12 pixel meaningful-text floor.

## HM-061 — runtime topology decision

> Compare extension-local deterministic compilation, a packaged local companion, and a hosted service. Evaluate page-data exposure, update and rollback, browser-store constraints, offline use, support, observability, and cost. Reject any option that requires values, broad permissions, background capture, or hidden remote delivery. Produce a decision or bounded evidence plan only; do not implement hosted processing in this task.

## HM-062 — Build Week release-candidate freeze

> Freeze feature work except for evidence-backed submission blockers. Turn the current product and extension into a truthful paste-ready Build Week release candidate: final fields, controlled 90-second primary story, bounded read-only extension proof, current screenshots and recording instructions, public-link status, manual-review checklist, full validation, and a fresh version-2 source-plus-attestation receipt. Do not invent URLs or claim arbitrary-site reliability, accessibility compliance, partner approval, child readiness, or extension-local production cutover. Keep competition_entry_go false while the published rules exclude Quebec; track gallery readiness separately.

## HM-063 — bounded extension-local compiler feasibility

> Start only after explicit operator acceptance of the HM-061 proposal and protection of the HM-062 release anchor, in a separate clean worktree. Build a bundled but unconnected deterministic compiler candidate and compare a bounded canonical corpus with the unchanged Python oracle. Do not reference it from extension entry points, change the manifest, add dependencies or permissions, use network or storage, remove loopback, claim full parity, or claim production cutover. Stop on any unresolved semantic, privacy, authority, or source-evidence mismatch.

## Review prompt

> Review this diff against AGENTS.md. Look specifically for field-value access, broader extension permissions, global content scripts, source-derived innerHTML, action execution, semantic drift, optionality loss, unverifiable claims, generated-file edits without generator changes, and tests that confuse a harness with a true extension runtime. Return blocking findings first with file and line references.
