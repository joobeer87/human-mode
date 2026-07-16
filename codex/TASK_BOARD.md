# Codex Task Board

This table is a readable mirror of `TASK_BOARD.json`. `scripts/validate_handoff.py` checks ID, priority, status, and lane so the two views cannot silently drift.

| ID | Priority | Status | Lane | Outcome |
|---|---:|---|---|---|
| HM-041 | P0 | Completed | extension-runtime | Run a true unpacked-extension end-to-end smoke |
| HM-042 | P0 | Completed | privacy-verification | Add adversarial privacy and structure fixtures |
| HM-043 | P0 | Completed | graph-fidelity | Stabilize semantic IDs and group related controls |
| HM-044 | P0 | Authorization blocked | model-integration | Smoke-test GPT-5.6 wording adaptation with semantic diff evidence |
| HM-045 | P1 | Ready | partner-protocol | Implement authoritative website-manifest fusion |
| HM-046 | P1 | Completed | product-demo | Create the competition live-adapter demo sequence |
| HM-047 | P1 | Ready | research-readiness | Prepare a co-design protocol for ClearStep |
| HM-048 | P0 | Completed | repository-readiness | Bootstrap the Windows Codex repository and publication boundary |
| HM-049 | P0 | Completed | public-experience | Harden public language and candidate trust |
| HM-050 | P0 | Completed | publication-safety | Make publication evidence reproducible and index-bound |
| HM-051 | P0 | Completed | public-experience | Apply operator review corrections to the public experience |
| HM-052 | P1 | Completed | picturepath-concept | Redesign PicturePath as a supervised concept |
| HM-053 | P0 | Completed | live-capture-scope | Select one clearly labelled live-page task region |
| HM-054 | P0 | Completed | public-experience | Make spoken instructions complete in real Chrome |
| HM-055 | P0 | Completed | extension-delivery | Make normal-Chrome extension setup explicit and reviewable |
| HM-056 | P1 | Completed | public-experience | Compact desktop pages without reducing text size |
| HM-057 | P0 | Completed | architecture-foundation | Lock the long-term architecture and autonomous roadmap |
| HM-058 | P0 | Completed | runtime-boundary | Isolate the extension-facing read-only runtime |
| HM-059 | P1 | Completed | supported-site-profiles | Create a versioned supported-site profile registry |
| HM-060 | P1 | Completed | extension-presentation | Bring demo clarity to the read-only extension |
| HM-061 | P1 | In progress | architecture-spike | Decide the production runtime topology |

## Current dependency order

1. Use completed HM-042 privacy hardening and HM-043 stable identity/grouping as the regression floor.
2. Keep completed HM-058 runtime isolation and version negotiation as the service regression floor.
3. Keep completed HM-060 extension presentation on top of HM-059's trust-label and capture-narrowing floor.
4. Review HM-061's proposed extension-local production target and bounded migration gates. Runtime code, localhost permissions, and the Python pilot remain unchanged until the proposal is accepted and a separately scoped cutover task passes every gate.
5. Keep HM-047 available as a separate documentation lane that still needs qualified external review.
6. Start HM-045 manifest fusion only while privacy, identity, and provenance foundations remain green.
7. Keep HM-044 blocked until explicit API authorization.

Every public release uses HM-050's source commit, full validation, receipt-only commit, and receipt verification workflow.
