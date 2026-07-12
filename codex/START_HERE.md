# Codex Start Here

## Current objective

Turn the v0.4 read-only adapter into a competition-grade proof that Human Mode can compile a live page without becoming an accessibility overlay or autonomous browser agent.

## First ten minutes

```bash
cat AGENTS.md
cat codex/CURRENT_STATE.json
cat codex/KNOWN_LIMITATIONS.md
bash .codex/setup.sh
bash .codex/validate_fast.sh
```

Windows PowerShell uses `Get-Content` for the reads, then `.\\.codex\\setup.ps1` and `.\\.codex\\validate_fast.ps1`.

Then select one `ready` task from `codex/TASK_BOARD.json`. Do not begin an unlisted refactor.

## Product sentence

> Human Mode is a user-owned browser runtime that converts a website task into a verified interface for a chosen human mode while preserving source meaning and deterministic authority.

## Current strongest demo

1. Open the synthetic recreation-pass page.
2. Open the Human Mode side panel.
3. Press **Compile this page**.
4. Show Map → Link → Lock → Render.
5. Show seven semantic checks, zero field values, and zero actions.
6. Select **Show on original page** to reveal exact source evidence.
7. Switch modes and compile the same source into a different presentation.

## P0 order

1. `HM-041`: true unpacked-extension smoke in unrestricted Chromium.
2. `HM-042`: adversarial privacy and page-structure fixtures.
3. `HM-043`: stable semantic IDs and radio/fieldset grouping.
4. `HM-044`: authorized GPT-5.6 wording smoke and evidence.

Tasks 041 and 042 can begin in parallel. Task 043 may begin in a separate worktree after the baseline tests pass. Task 044 requires an explicitly authorized API key.

## What not to do

- Do not add browser actions.
- Do not capture field values.
- Do not redesign the entire product before the true extension smoke.
- Do not claim efficacy or accessibility compliance.
- Do not use a real child, account, payment method, or application.
- Do not add a generic chat panel.
