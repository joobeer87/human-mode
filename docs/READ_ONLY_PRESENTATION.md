# Read-Only Extension Presentation Contract

Status: target UX contract for `HM-060`. It documents approved direction; it is not a claim that the current side panel already implements every item.

## Goal

The live extension should feel as clear as the controlled demo while remaining lower-authority. It helps the user understand the page; it does not become another place to complete the page.

## What may be reused from the demo

- one active ClearStep at a time;
- visible progress;
- short title, prompt, help, and complete narration;
- Back and Next within the compiled explanation;
- strong Focus and Trust hierarchy;
- clear source-evidence button;
- readable spacing, keyboard operation, reduced motion, and a 12 px minimum for meaningful secondary text;
- complete captions and a silent fallback.

## What must not move into the extension

- form inputs or answer collection;
- simulated submission, purchase, request, payment, or communication controls;
- support-contact previews;
- transaction acknowledgements or receipts;
- an iframe that pretends to be the real page;
- any control that clicks, fills, selects, submits, or navigates the website;
- claims that reaching the last explanation step completes the website task.

## Canonical presentation model

Every rendered step should contain only data already verified in the live result:

- stable step ID;
- mode;
- position and total;
- title;
- prompt;
- help text;
- optional narration text;
- required or optional state;
- consequence and disclosure when present;
- source node IDs and exact selectors;
- trust state and warnings;
- `read_only=true` and `action_id=null`.

The renderer must not infer missing semantics or rebuild the task from prose.

## ClearStep

- Show one step at a time.
- Keep the step count visible.
- Provide Back and Next for the explanation only.
- At the end say: **You have reviewed this Human Mode view. Continue on the original website.**
- Never say submitted, finished, sent, purchased, or complete unless describing a synthetic demo.

## Focus

- Show the smallest useful group of important page items first.
- Keep optional and supporting material reachable.
- Do not remove required information from the result.
- Explain that Focus changes presentation, not the website task.

## Trust

- Bring costs, sharing, optional information, consequences, and what happens next forward.
- Use common words before internal classifications.
- Keep uncertainty visible.
- Never convert keyword inference into a legal, financial, medical, or eligibility conclusion.

## PicturePath

PicturePath remains a supervised concept and is not part of the normal live-page pilot until co-design establishes an appropriate real use. It cannot purchase, contact, or hand authority to a child.

## Source evidence

**Show on original page** is the only allowed live-page mutation.

- It requires an explicit user action.
- It highlights one exact source node or grouped choice.
- It verifies that the captured target still matches.
- It can be removed from the side panel.
- It removes only extension-owned highlight state.
- It stops with a plain message when the source has changed.

## Narration

- Speak the complete current instruction.
- Use captions that contain the complete text.
- Prefer the closest browser-provided language voice.
- Let the user stop speech.
- Changing step or mode may interrupt owned speech once.
- Missing or failed speech never blocks navigation or hides text.

## Trust labels

Use only these meanings:

- **Untested page — draft to check** for generic candidates;
- **Tested on [date] — draft to check** only while a verified, versioned exact-page profile still matches and has not expired;
- **Website instructions found — draft to check** only after valid manifest fusion;
- **Page and instructions do not match** for conflicts.

A tested label always explains that Human Mode performed the test and the website did not approve it.

A `migration-pending` profile may narrow capture, but it still uses **Untested page — draft to check** until current profile-aware browser evidence passes.

## Review acceptance

Automated checks must cover step reachability, keyboard operation, reduced motion, complete narration lifecycle, source highlighting, narrow side-panel reflow, text size, trust wording, and zero website commands. Final normal-Chrome visual and audible review remains a user step.
