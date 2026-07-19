# Worktree Plan

## Why the extra folders exist

The folders named `human-mode-hm041`, `human-mode-hm046`, `human-mode-hm051`, `human-mode-hm052`, and `human-mode-hm053` are Git worktrees. They share one Git object database but give each task branch its own working folder. They were created so earlier agents could work in parallel without overwriting each other.

They are not separate products or separate installations.

## Current audit

- The active integration branch contains the task behavior through exact or component patch equivalence.
- All five legacy worktrees are clean.
- Their folders may still contain ignored virtual environments, caches, screenshots, results, or logs.
- The public `origin` is configured to the operator-approved Human Mode repository. HM-062 publishes the attested active integration history there; legacy task branch names are not separately pushed.

No worktree is removed during the unattended roadmap session. Cleanup is a separate operator-reviewed maintenance task.

## Safe later cleanup

1. Confirm the active branch is backed up or pushed.
2. Review ignored files in each legacy folder and copy any evidence worth keeping.
3. Recheck `git status --short` in every worktree.
4. Remove each worktree with `git worktree remove` and no `--force`.
5. Retain the task branches until one final integration audit.
6. Run `git worktree prune` and confirm the remaining list.

## New work posture

The completed foundation sequence was intentionally sequential:

1. `HM-057` architecture and documentation.
2. `HM-042` adversarial privacy and structure.
3. `HM-043` stable identity and grouped controls.

HM-042 and HM-043 both touched capture and semantic contracts, so they were integrated one after the other. HM-058 isolated the live runtime, HM-059 added supported-site profiles, HM-060 brought the demo hierarchy into the side panel, HM-061 completed the production-topology proposal, and HM-062 froze the deadline-bound release candidate. HM-045 is the next selectable engineering task. HM-063 stays planned and must use a separate clean worktree only after explicit topology acceptance and release-anchor protection. HM-047 research planning may use a separate documentation worktree later, but its qualified external review cannot be automated.

## Validation after each task

```powershell
.\.codex\validate_fast.ps1
```

Also run `python scripts/live_adapter_smoke.py` and `python scripts/validate_extension.py` after extension or live-capture changes. Run the true unpacked-extension journey after the final extension-affecting merge, not continuously in the background.
