# Parallel Worktree Plan

Use one task per worktree. Suggested names:

```text
codex/hm-041-extension-runtime
codex/hm-042-privacy-fixtures
codex/hm-043-graph-fidelity
codex/hm-047-codesign-protocol
```

## Lane A — HM-041

Owns real MV3 runtime proof. Avoid changing semantic models unless a runtime defect requires it. Capture objective evidence before polishing UI.

## Lane B — HM-042

Owns adversarial fixtures and privacy regression. It may harden capture/model validation, but must not change extension permissions.

## Lane C — HM-043

Owns stable IDs and related-control grouping. Rebase after Lane B if both touch `live_adapter.py`; preserve every privacy test.

## Lane D — HM-047

Documentation only. It can proceed independently and should not make product efficacy claims.

## Merge order

1. HM-042 privacy tests and hardening.
2. HM-043 graph fidelity rebased onto HM-042.
3. HM-041 runtime proof rebased only if extension changes were required.
4. HM-047 at any point.

After each merge:

```bash
bash .codex/validate_fast.sh
python scripts/live_adapter_smoke.py
```

Run the true extension E2E after all extension-affecting merges.
