# Human Mode Documentation Map

Use the narrowest source of truth below. When documents disagree, the higher-authority row wins and the lower document should be corrected.

| Topic | Source of truth | Purpose |
|---|---|---|
| Agent rules and invariants | `AGENTS.md` plus nested `AGENTS.md` files | Mandatory repository behavior |
| Current implemented state | `codex/CURRENT_STATE.json` | Machine-readable claims and validation status |
| Known gaps and claim limits | `codex/KNOWN_LIMITATIONS.md` | Honest unresolved limitations |
| Task status, acceptance, tests, rollback | `codex/TASK_BOARD.json` | Machine-readable work queue |
| Human task summary | `codex/TASK_BOARD.md` | Synchronized readable view; validated against JSON |
| Target product architecture | `docs/TARGET_ARCHITECTURE.md` | Current versus target boundaries and delivery phases |
| Production compiler topology | `docs/RUNTIME_TOPOLOGY.md` | Selected target, option comparison, migration gates, and rejected alternatives |
| Current implementation architecture | `docs/ARCHITECTURE.md` | What the present code does |
| Threats and required controls | `docs/THREAT_MODEL.md` | Security and privacy design input |
| Extension UX boundary | `docs/READ_ONLY_PRESENTATION.md` | What clarity may move from demo to extension |
| Supported-page evidence contract | `docs/SUPPORTED_SITE_PROFILE.md` | Tested-profile schema and trust meaning |
| Product requirements | `docs/PRODUCT_SPEC.md` | Product behavior and non-goals |
| Delivery order | `docs/ROADMAP.md` | Phase order and decision gates |
| Active autonomous session | `codex/AUTONOMOUS_ROADMAP.md` | Checkpoints, stop conditions, and return handoff |
| Architecture decisions | `codex/ARCHITECTURE_DECISIONS.md` | Durable decisions and consequences |
| Worktree ownership | `codex/WORKTREE_PLAN.md` | Parallel-folder purpose and cleanup posture |
| Validation commands | `.codex/validate_fast.*`, `.codex/validate_full.*` | Executable validation contract |
| Release evidence | `docs/PUBLICATION.md` and `evidence/public_build_receipt.json` | Two-commit publication workflow |

## Update rules

- A completed task updates the JSON board, current state, affected documentation, evidence, and the Markdown board in one coherent commit.
- New product claims require executable evidence or an explicit pending label.
- Generated schemas and samples change only through their generator.
- A design document uses `planned`, `target`, or `decision required` for behavior not yet implemented.
- Public wording stays plain; internal architecture vocabulary belongs in technical documents or clearly technical details.
- GPT authorization, qualified research review, normal-Chrome review, and external partner approval cannot be marked complete by unattended automation.
