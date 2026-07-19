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
| HM-061 | P1 | Completed | architecture-spike | Decide the production runtime topology |
| HM-062 | P0 | Completed | competition-release | Prepare and attest the Build Week release candidate |
| HM-063 | P1 | Planned | runtime-feasibility-spike | Measure bounded extension-local compiler feasibility |

## Current dependency order

1. Use completed HM-042 privacy hardening and HM-043 stable identity/grouping as the regression floor.
2. Keep completed HM-058 runtime isolation and version negotiation as the service regression floor.
3. Keep completed HM-060 extension presentation on top of HM-059's trust-label and capture-narrowing floor.
4. Keep completed HM-061's extension-local target as a proposal pending explicit operator architecture and privacy acceptance; runtime code, localhost permissions, and the Python pilot remain unchanged.
5. Keep completed HM-062 as the frozen Build Week source, asset, and two-commit attestation boundary. Final video, Session ID, Chrome/audio review, and eligibility are separate operator or organizer checks. Competition entry remains no-go while the published rules exclude Quebec.
6. Keep HM-063 planned until the topology is explicitly accepted and the attested competition release branch is protected; it measures bounded feasibility, not full parity or production cutover.
7. Keep HM-047 available as a separate documentation lane that still needs qualified external review.
8. HM-045 is the next selectable engineering task; start manifest fusion only while privacy, identity, and provenance foundations remain green.
9. Keep HM-044 blocked until explicit API authorization.

Every public release uses HM-050's source commit, full validation, receipt-only commit, and receipt verification workflow.
