# Copy-ready Codex Prompts

## HM-041 — true extension runtime

> Read AGENTS.md, browser_extension/AGENTS.md, codex/CURRENT_STATE.json, and task HM-041. Work only on HM-041 in a clean worktree. Load the unpacked MV3 extension in an unrestricted Chromium profile, automate the synthetic live-page flow, intercept the redacted request payload, prove privacy canaries are absent, compile and highlight a source, record browser/version/errors/screenshots in evidence/extension_e2e.json, update CURRENT_STATE, and run the required validation. Do not add action authority or broaden permissions.

## HM-042 — adversarial privacy fixtures

> Read AGENTS.md, tests/AGENTS.md, browser_extension/AGENTS.md, and task HM-042. Add bounded hostile-page fixtures for duplicate IDs, unlabeled controls, hidden/password values, canary strings, radio groups, shadow DOM, and ambiguous actions. Harden the adapter only where a failing test proves the need. No source value may appear in any snapshot, log, result, or screenshot. Preserve action_id=null and least-privilege permissions. Update generated artifacts through their scripts and return exact pass counts.

## HM-043 — stable semantic graph

> Read AGENTS.md, human_mode/AGENTS.md, and task HM-043. Design deterministic semantic IDs derived from stable source evidence, not capture order. Group fieldset/radio controls into one decision with choices while preserving per-choice source selectors. Add cross-capture and cross-mode identity tests. Do not weaken privacy or live read-only authority. Update architecture decisions if the identity contract changes.

## HM-044 — GPT-5.6 live smoke

> This task is blocked until the operator explicitly authorizes an API call and provides credentials through the environment. After authorization, read AGENTS.md and HM-044. Use the official Responses API path already present. Capture pre-model steps, wording-only plan, post-model steps, semantic diff, verifier outcome, latency, and available token metadata. Prove an adversarial request cannot add authority. Store no key or private field value. Fall back deterministically on every failure.

## Review prompt

> Review this diff against AGENTS.md. Look specifically for field-value access, broader extension permissions, global content scripts, source-derived innerHTML, action execution, semantic drift, optionality loss, unverifiable claims, generated-file edits without generator changes, and tests that confuse a harness with a true extension runtime. Return blocking findings first with file and line references.
