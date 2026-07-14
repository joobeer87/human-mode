# Definition of Done

A Codex task is done only when all applicable conditions hold.

## Behavior

- The task's acceptance criteria are demonstrated, not merely described.
- Existing product and safety behavior remains intact.
- New uncertainty is surfaced explicitly.

## Tests

- Task-specific tests pass.
- `bash .codex/validate_fast.sh` passes.
- Browser or extension tests state whether they ran in a true extension context or a harness.
- Critical skipped tests have a machine-readable reason.

## Privacy and authority

- No new value, credential, storage, history, or query data enters a snapshot.
- No live action authority is added.
- Extension permissions remain least privilege.
- Model output remains wording-only and is semantically re-verified.

## Documentation and evidence

- Affected docs and schemas are updated through their generators.
- `codex/CURRENT_STATE.json` and the selected task status are updated.
- `codex/TASK_BOARD.md` mirrors the machine-readable task board and the drift validator passes.
- Evidence includes commands, versions, screenshots/logs, and pass/fail.
- Synthetic and live-model evidence are clearly distinguished.

## Reviewability

- The diff is task-scoped.
- Dependencies and generated files are explained.
- Rollback is one clear operation.
- The completion report follows the response contract in `AGENTS.md`.
