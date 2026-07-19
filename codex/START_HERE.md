# Codex Start Here

## Current objective

Protect and review the v0.4 Build Week release candidate without turning the read-only live-page pilot into an accessibility overlay or autonomous browser agent.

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

1. Use the controlled local demo for the polished product story. For the live read-only pilot, start the isolated extension service with `.\scripts\run_extension_service.ps1` and open the exact Bank of Canada currency-converter page in the reviewer's normal Chrome profile. Use `/demo/live` if the public page stops or drifts.
2. Open the real unpacked Human Mode side panel from the toolbar.
3. Press **Make my view** and grant only the active origin.
4. Show **Untested page — draft to check**. The versioned Bank of Canada profile is migration pending until a current profile-aware preflight and true unpacked-extension journey pass. Do not substitute the earlier dated badge.
5. Show that one part of the page was checked, including how many page items were included and left out.
6. Show Find → Match → Check → Show.
7. Show seven page checks, **0 field values read**, and **0 website actions used**.
8. On the **To** field card, select **Show on original page** to reveal the matching page item.
9. In ClearStep, show one complete source-linked instruction at a time. Back and Next change only the panel view; they do not navigate or act on the website.
10. Switch to Focus or Trust and show the same read-only steps in a different information hierarchy.
11. If a local browser voice is available, use **Read this step**. Keep the full instruction visible and explain that there is no network speech fallback.

For the competition package, begin with `docs/CHALLENGE_SUBMISSION.md`, `docs/DEMO_SCRIPT.md`, and `codex/HM-062_EVIDENCE.md`. The controlled 90-second demo is the primary story. Final video, audible review, Codex Session ID, and Quebec eligibility remain separate operator or organizer checks.

## P0 order

1. Completed foundation: `HM-057` architecture, `HM-042` adversarial privacy, and `HM-043` stable identity and grouped controls.
2. Completed runtime boundary: `HM-058` isolates the loopback-only extension service and negotiates versions plus zero-action authority before page access.
3. Completed profile boundary: `HM-059` moves page checks into strict versioned data, narrows only an independently safe task area, and requires exact ordered choice labels. The Bank profile remains migration pending and **Untested**.
4. Completed presentation wave: `HM-060` brings one-step ClearStep, distinct Focus and Trust hierarchy, local-only narration, readable narrow-panel reflow, and a safe review end to the extension without importing simulated task actions.
5. Completed architecture planning: `HM-061` proposes bundled extension-local deterministic compilation as the production target. Explicit operator architecture and privacy acceptance plus every implementation and cutover gate remain pending. The current Python loopback service remains the development oracle and pilot bridge. Hosted page compilation is prohibited for this pilot.
6. Completed release task: `HM-062` freezes the Build Week release candidate, refreshes current-source evidence and assets, reconciles the public repository, and uses a fresh two-commit attestation before the July 21 deadline.
7. Next selectable engineering task: `HM-045` manifest fusion, while keeping privacy, identity, and provenance foundations green.
8. Keep `HM-063` planned until the architecture proposal is explicitly accepted and the submitted release anchor is protected; it is a detached feasibility spike, not a cutover.
9. Keep `HM-044` live GPT-5.6 evidence authorization-blocked.

HM-041, HM-046, and HM-053 prove an earlier unpacked-extension build, one labelled page area, and one dated exact public page. They do not attest the richer HM-059 profile fingerprint, establish arbitrary-site reliability, or verify the current HM-060 extension source. The HM-060 finite browser report proves the presentation contract against controlled fixtures, not installed normal-Chrome behavior or audible voice quality. The historical evidence remains unchanged; the migrated profile remains **Untested** until a current operator journey passes. HM-050 provides index-bound scans, stable generated files, and a two-commit receipt workflow. HM-044 requires an explicitly authorized API key.

## What not to do

- Do not add browser actions.
- Do not capture field values.
- Do not redesign the entire product before the true extension smoke.
- Do not claim efficacy or accessibility compliance.
- Do not use a real child, account, payment method, or application.
- Do not add a generic chat panel.
- Do not implement a companion or hosted compiler as a shortcut around the extension-local evidence gates.
