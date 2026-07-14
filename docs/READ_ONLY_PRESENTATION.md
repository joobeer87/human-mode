# Read-Only Extension Presentation Contract

Status: implemented UX contract for `HM-060`. Automated browser evidence covers the presentation lifecycle; normal-Chrome visual and audible approval remains an operator review.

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
- Moving Back or Next changes only local presentation state. It never sends another compile request or uses the website.
- Leaving a highlighted step removes the extension-owned highlight before hiding that card.

## Focus

- Show the smallest useful group of important page items first.
- Keep optional and supporting material reachable.
- Do not remove required information from the result.
- Explain that Focus changes presentation, not the website task.
- Use **Start here** for required or higher-attention items and **More from this page** for the remaining verified steps.

## Trust

- Bring costs, sharing, optional information, consequences, and what happens next forward.
- Use common words before internal classifications.
- Keep uncertainty visible.
- Never convert keyword inference into a legal, financial, medical, or eligibility conclusion.
- Use plain groups such as **Check first**, **What could happen**, and **Other page items**. Every item still comes from the same verified read-only result.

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
- Build speech from the same visible title, prompt, help, choices, and non-duplicate consequence. Do not create speech-only wording.
- Split long instructions into bounded chunks, wait for each chunk to finish before speaking the next one, and stop a stalled owned chunk without hiding any text.
- Use only a browser voice that explicitly reports `localService=true`; never silently fall back to a possibly network-backed voice for captured page text.
- Let the user stop speech.
- Changing step or mode may interrupt owned speech once.
- Missing, unavailable, or failed local speech never blocks navigation or hides text. The panel says that spoken instructions are unavailable and keeps the complete wording visible.

## Local presentation state

The active step index, review-end state, Focus/Trust grouping, and owned speech state exist only inside the side panel. Back, Next, Read, and Stop do not enter the compile request and do not add website authority. The count-only installed-run receipt keeps the total compiled step count even when ClearStep shows one active card, and moving between already-rendered steps does not create a new render receipt.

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
