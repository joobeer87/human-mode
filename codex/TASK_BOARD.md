# Codex Task Board

| ID | Priority | Status | Lane | Outcome |
|---|---:|---|---|---|
| HM-041 | P0 | Ready | Extension runtime | True unpacked MV3 end-to-end proof |
| HM-042 | P0 | Ready | Privacy verification | Adversarial zero-value and ambiguity fixtures |
| HM-043 | P0 | Ready | Graph fidelity | Stable IDs and grouped controls |
| HM-044 | P0 | Authorization blocked | Model integration | Live GPT-5.6 wording proof with semantic diff |
| HM-045 | P1 | Ready | Partner protocol | Manifest-backed provenance and conflict handling |
| HM-046 | P1 | Ready | Product demo | Truthful 30–45 second live-adapter sequence |
| HM-047 | P1 | Ready | Research readiness | ClearStep co-design protocol |
| HM-048 | P0 | Completed | Repository readiness | Windows bootstrap and public/private publication boundary |

The machine-readable source of truth is `TASK_BOARD.json`.

## Recommended parallel wave

- Worktree A: HM-041
- Worktree B: HM-042
- Worktree C: HM-043
- Worktree D: HM-047

Do not start HM-044 without explicit API authorization. Merge privacy and graph changes only after both worktrees rebase and pass the full semantic suite.
