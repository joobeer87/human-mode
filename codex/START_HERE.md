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

> Human Mode is a user-owned browser tool that shows a website task in a user-chosen view. Live-page results stay read-only and clearly marked as drafts to check against the original page.

## Current strongest demo

1. Re-run `python scripts/approved_live_demo_preflight.py`, then open the tested Bank of Canada currency-converter page in a fresh Chromium profile. Use `/demo/live` if the public preflight stops.
2. Open the real unpacked Human Mode side panel from the toolbar.
3. Press **Make my view** and grant only the active origin.
4. Show **Tested on July 13, 2026 — draft to check** and explain that the badge expires on July 27, 2026 or sooner if the page changes.
5. Show that one part of the page was checked, including how many page items were included and left out.
6. Show Find → Match → Check → Show.
7. Show seven page checks, **0 field values read**, and **0 website actions used**.
8. On the **To** field card, select **Show on original page** to reveal the matching page item.
9. Switch views and show the same task in a different way.

## P0 order

1. `HM-041`: completed true unpacked-extension smoke in unrestricted Chromium.
2. `HM-053`: completed one clear, labelled page task area with fail-closed browser fixtures.
3. `HM-046`: completed the dated exact-page preflight and installed toolbar, permission, highlight, and same-page mode journey.
4. `HM-042`: next adversarial privacy and page-structure fixtures.
5. `HM-043`: stable semantic IDs and radio/fieldset grouping.
6. `HM-044`: authorized GPT-5.6 wording smoke and evidence.

HM-050 now provides index-bound scans, stable generated files, and a two-commit receipt workflow. HM-041 passed against a mapped synthetic non-local origin; it does not establish arbitrary-site reliability. Task 043 may begin in a separate worktree after the baseline tests pass. Task 044 requires an explicitly authorized API key.

## What not to do

- Do not add browser actions.
- Do not capture field values.
- Do not redesign the entire product before the true extension smoke.
- Do not claim efficacy or accessibility compliance.
- Do not use a real child, account, payment method, or application.
- Do not add a generic chat panel.
