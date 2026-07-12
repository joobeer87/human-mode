# Test Rules

- Tests must assert product invariants, not only implementation details.
- Privacy tests must include canary values and prove they do not enter snapshots or results.
- Every new action-like control needs an authority assertion.
- Every schema change requires generated-schema and sample validation.
- Browser tests must record whether they ran in a true extension context or a harness; never conflate the two.
- A skipped critical test requires a machine-readable reason in `codex/CURRENT_STATE.json`.
