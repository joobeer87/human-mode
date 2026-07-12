# Human Mode / MEAT Mode — Agent Operating Contract

This file is authoritative for every coding agent working in this repository. Read it before editing anything. Nested `AGENTS.md` files add stricter local rules.

## Mission

Build a user-owned adaptive web runtime that **rebuilds the path, not the task**.

Human Mode converts source website structure into a source-linked ActionGraph, renders a user-selected interaction mode, verifies semantic preservation, and keeps consequential authority in deterministic code.

The v0.4 milestone is a **read-only live-page adapter**. Do not turn it into a generic browser agent or accessibility overlay.

## Required start sequence

1. Read `codex/START_HERE.md`.
2. Read `codex/CURRENT_STATE.json` and `codex/KNOWN_LIMITATIONS.md`.
3. Select exactly one task from `codex/TASK_BOARD.json`.
4. Run `.\\.codex\\setup.ps1` on Windows or `bash .codex/setup.sh` on POSIX in a clean worktree.
5. Run `.\\.codex\\validate_fast.ps1` on Windows or `bash .codex/validate_fast.sh` on POSIX before changing code.
6. Make the smallest coherent change that satisfies the selected task.
7. Run task-specific tests and then `bash .codex/validate_fast.sh` again.
8. Update the task state, `codex/CURRENT_STATE.json`, affected docs, and evidence.
9. Return a reviewable diff, commands run, pass/fail results, limitations, and rollback instructions.

## Non-negotiable invariants

### Source and meaning

- The source website remains the transaction source of truth.
- A live graph is a **candidate** unless backed by an authoritative website manifest.
- Required fields remain required; optional fields remain optional.
- Every adapted live step retains an exact source selector and source node.
- GPT output may change presentation wording only. It may not add fields, values, actions, consequences, risk, required state, optional state, or authority.

### Privacy

- Never capture or log form values, checked state, passwords, selected files, cookies, local storage, session storage, browsing history, payment data, account credentials, query parameters, or URL fragments.
- Do not add a `value` property to `LiveElement` or any page-snapshot payload.
- Hidden controls are omitted. Password controls are represented only as `sensitive-omitted`.
- Do not commit secrets, API keys, tokens, personal data, real account data, or real child data.

### Authority

- Every live compiled step must keep `action_id=null` and `metadata.read_only=true`.
- The extension must not click, fill, submit, purchase, pay, delete, sign, navigate, or send communication.
- Source highlighting is the only allowed live-page mutation and requires an explicit user action.
- PicturePath can create a supervised request but can never purchase.
- Fixture actions remain behind deterministic guards and explicit confirmations.

### Dignity and accessibility

- Modes are user-selected. Never infer or diagnose disability.
- Use age-appropriate, non-infantilizing language.
- Do not claim automatic accessibility compliance.
- Preserve the user’s ability to inspect the original source and decline help.
- Supporter access remains explicit, one-node scoped, and time limited.

### Extension permissions

- Keep arbitrary web origins in `optional_host_permissions`.
- Do not add a global `content_scripts` declaration.
- Do not add `tabs`, `history`, `cookies`, `webRequest`, `downloads`, `clipboardRead`, or `nativeMessaging` permissions.
- Any new permission requires a documented architecture decision, privacy review, tests, and operator approval.

## Engineering rules

- Python models use strict Pydantic contracts with `extra="forbid"`.
- Deterministic logic owns semantics, identifiers, policy, and verification.
- Keep functions small, typed, and testable.
- Avoid new dependencies unless the task cannot be completed with the standard library or current stack.
- Never edit generated artifacts without changing the generator.
- All new user-facing release artifacts use timestamped names when placed in an external artifact directory.
- Do not mutate source runtime archives or uploaded source ZIPs.
- Do not store chain-of-thought. Store concise decisions, evidence, tests, and outcomes only.

## Core validation commands

```bash
bash .codex/validate_fast.sh
python scripts/live_adapter_smoke.py
bash scripts/validate.sh
```

Windows-native equivalents are `.\\.codex\\validate_fast.ps1` and `.\\.codex\\validate_full.ps1`.

The full browser journey may be skipped only when the environment proves that a managed policy blocks navigation or unpacked extensions. Record the exact policy and do not report the skipped check as passed.

## Repository boundaries

- `human_mode/`: semantic and policy core. See `human_mode/AGENTS.md`.
- `browser_extension/`: least-privilege live adapter. See `browser_extension/AGENTS.md`.
- `static/`: synthetic UI and source pages. See `static/AGENTS.md`.
- `tests/`: invariant and regression evidence. See `tests/AGENTS.md`.
- `schemas/` and `evidence/samples/`: generated; modify generators first.
- `codex/`: handoff state; update after every accepted task.

## Completion response contract

Return:

- selected task ID;
- files changed;
- behavior added or corrected;
- exact commands run;
- pass/fail counts;
- screenshots or evidence paths;
- unresolved limitations;
- rollback method;
- recommended next task.
