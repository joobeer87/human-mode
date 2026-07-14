# HM-060 Evidence — Clearer Read-Only Extension Views

## Scope

Task `HM-060` only. The extension side panel now uses the controlled demo's clearer presentation patterns without importing answers, simulated transactions, or website actions. The source website remains the task surface and the only place where a user can continue or complete the task.

## Implemented presentation

- ClearStep shows exactly one source-linked step at a time, with progress, complete visible help, Back, Next, and a safe review end.
- Back and Next change only local panel state. They do not click, fill, submit, navigate, or contact the source page or compiler. If a Human Mode highlight is active, the panel removes it before hiding that step.
- Focus keeps every read-only step once in a quieter hierarchy led by **Start here**, followed by **More from this page** when supporting items exist.
- Trust keeps every read-only step once under plain headings for items to check first, possible consequences, and other page items.
- Source highlighting remains an explicit user action and stays tied to the exact captured source node.
- **Read this step** speaks the complete visible instruction for the current ClearStep card only when the browser provides a local voice, preferring English when available. It uses bounded, completion-aware chunks plus a stall watchdog instead of one long utterance. There is no network or remote speech fallback. The full text stays visible when local speech is unavailable, and **Stop reading** ends Human Mode's current utterance and its remaining local queue.
- Meaningful panel text has a 12 px minimum. The panel reflows without horizontal overflow at 320, 350, and 430 px widths, preserves 44 px controls, shows keyboard focus, and removes presentation motion when reduced motion is requested.
- The review end says that the Human Mode view was reviewed, directs the user back to the original website, and says that Human Mode changed nothing.

## Automated evidence

`evidence/live_adapter_smoke.json` records:

- schema `human-mode-live-adapter-smoke/1.4`;
- task `HM-060` and status `pass`;
- exactly one visible ClearStep card with its stable compiled number, progress, Back and Next, safe end state, visible help, and bounded completion-aware local-only narration;
- distinct Focus and Trust hierarchy while retaining every read-only step exactly once;
- 12 px meaningful-text checks, 320/350/430 px reflow, keyboard navigation, reduced motion, and reversible source highlighting;
- the existing 33 scoped, privacy, identity, grouping, runtime, and profile cases;
- zero browser errors, zero captured field values, and zero website actions.

`evidence/e2e_result.json` records status `pass` for the controlled product demo, including complete step speech, narrated demo controls, mobile and zoom reflow, the 12 px text floor, and desktop density checks. This controlled-demo evidence supports presentation consistency; it is not installed-extension evidence.

Static UI and extension validators cover the required controls, readable text, mode-specific hierarchy, safe review-end wording, focus visibility, narrow-panel reflow, and reduced-motion rules.

Review-only browser screenshots were written to `evidence/screenshots/09_live_adapter_source_highlight.png` and `evidence/screenshots/10_live_adapter_panel.png`. They are local ignored artifacts, not release evidence or public-page screenshots.

## Commands run

- `.\.venv\Scripts\python.exe scripts\validate_ui.py` — pass.
- `.\.venv\Scripts\python.exe scripts\validate_extension.py` — pass.
- `.\.venv\Scripts\python.exe scripts\live_adapter_smoke.py` — pass, 33 scoped/adversarial fixtures and 0 browser errors.
- `.\.venv\Scripts\python.exe scripts\e2e_smoke.py` — pass, 12 controlled-demo screenshots and 0 browser errors.
- `.\.codex\validate_fast.ps1` — pass, including 234 tests, 8 schemas, and 26 current generated artifacts.
- `.\.venv\Scripts\python.exe scripts\validate_publication.py` against the staged HM-060 index — pass, 198 indexed blobs.

## Evidence boundary

HM-060 did not rerun the current source as an unpacked extension in the reviewer's normal Chrome profile. Visual approval, keyboard review in normal Chrome, local-voice availability, and audible narration quality remain explicit operator checks.

The checked-in Bank of Canada currency-converter profile remains `migration-pending` and must display **Untested page — draft to check**. HM-060 does not verify that profile, replace its required profile-aware preflight and true unpacked-extension records, or establish support for arbitrary websites.

## Rollback

Revert the HM-060 presentation commit. This removes the one-step panel navigation, presentation hierarchy, local narration controls, and their tests while preserving HM-042 privacy, HM-043 identity and grouping, HM-058 runtime isolation, HM-059 profile gates, read-only compilation, and exact source evidence.
