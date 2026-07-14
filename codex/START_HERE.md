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

1. Start the isolated extension service with `.\scripts\run_extension_service.ps1`, then re-run `python scripts/approved_live_demo_preflight.py` and open the tested Bank of Canada currency-converter page in a fresh Chromium profile. Use `/demo/live` if the public preflight stops.
2. Open the real unpacked Human Mode side panel from the toolbar.
3. Press **Make my view** and grant only the active origin.
4. Show **Tested on July 13, 2026 — draft to check** and explain that the badge expires on July 27, 2026 or sooner if the page changes.
5. Show that one part of the page was checked, including how many page items were included and left out.
6. Show Find → Match → Check → Show.
7. Show seven page checks, **0 field values read**, and **0 website actions used**.
8. On the **To** field card, select **Show on original page** to reveal the matching page item.
9. Switch views and show the same task in a different way.

## P0 order

1. Completed foundation: `HM-057` architecture, `HM-042` adversarial privacy, and `HM-043` stable identity and grouped controls.
2. Completed runtime boundary: `HM-058` isolates the loopback-only extension service and negotiates versions plus zero-action authority before page access.
3. Next: `HM-059` moves tested-page evidence into versioned supported-site profiles; `HM-060` follows with clearer extension presentation.
4. Start `HM-045` manifest fusion only after privacy, identity, and provenance foundations stay green.
5. Keep `HM-044` live GPT-5.6 evidence authorization-blocked.

HM-041, HM-046, and HM-053 prove an earlier unpacked-extension build, one labelled page area, and one dated exact public page. They do not establish arbitrary-site reliability, and the unpacked journey has not been rerun on the current HM-058 source. HM-050 provides index-bound scans, stable generated files, and a two-commit receipt workflow. HM-044 requires an explicitly authorized API key.

## What not to do

- Do not add browser actions.
- Do not capture field values.
- Do not redesign the entire product before the true extension smoke.
- Do not claim efficacy or accessibility compliance.
- Do not use a real child, account, payment method, or application.
- Do not add a generic chat panel.
