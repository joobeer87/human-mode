# Human Mode MVP — Product Specification v0.4

## 1. Product thesis

**Responsive design taught websites to adapt to screens. Human Mode teaches websites to adapt to people.**

Human Mode is a user-owned interaction runtime. It does not merely restyle, summarize, or chat about a page. It:

1. identifies a user-selected goal;
2. converts the source transaction into an explicit ActionGraph;
3. renders a mode-specific path through that graph;
4. preserves required, optional, disclosure, authority, and consequence semantics;
5. deterministically guards consequential actions;
6. returns source evidence, a receipt, and consented friction signals.

Internal code name: **MEAT Mode — Meaning, Evidence, Actions, Trust**.

The v0.4 product has two deliberately different surfaces. The controlled synthetic demo explains the richer product vision. The browser extension is the live production pilot and remains strictly read-only. Visual clarity may move from the demo to the extension; simulated transaction controls, answer collection, support previews, receipts, and action dialogs may not.

## 2. Launch wedge and expansion

### ClearStep

Initial audience: adults with intellectual and developmental disabilities completing unfamiliar digital tasks.

Design principles:

- one understandable decision at a time;
- age-appropriate language;
- optional audio and symbols;
- visible progress;
- exact source evidence;
- mistake prevention and recovery;
- narrow, consented supporter help;
- no hidden action.

### PicturePath

Supervised concept for picture-led and spoken interaction. It is not child-tested and makes no child-readiness claim.

An adult first chooses a generic trusted-grown-up role and simple rules. The child preview then shows two or three large toy choices with an inline **Hear it** control and a persistent **Ask only — this cannot buy** rule. One short confirmation returns the device to a separate adult review. No real request, purchase, account, payment, address, or child data is used.

### Focus

Groups the same task into fewer stages and removes unrelated decisions while retaining the original ActionGraph.

### Trust

Surfaces optional fields, sponsorship, costs, data disclosure, authority, and consequences.

### Planned modes

- **Read:** literacy, dyslexia, and second-language support.
- **Access:** motor and alternative-control adaptation.
- **Guide:** unfamiliar navigation conventions.
- **QuickPath:** shortest source-linked route for experienced users, once its semantics are supported by evidence.

## 3. Product hierarchy

```text
Human Mode platform
├── ClearStep                 launch accessibility wedge
├── PicturePath               supervised concept; child testing still needed
├── Focus                     attention and fatigue
├── Trust                     transaction transparency
├── Interaction Passport      user-owned preferences, never diagnosis
├── ActionGraph runtime       canonical task meaning
├── Semantic verifier         preservation checks
├── Deterministic guard       consequence and authority policy
├── Human Mode Studio         website improvement loop
└── human-mode.json           partner task protocol
```

## 4. Product experience

### Before adaptation

The original website remains visible and is marked as the transaction source of truth. Human Mode asks how the page should meet the user and never infers a disability.

### Compilation

The visible compiler performs four inspectable stages:

1. **Map:** goal, decisions, dependencies, and actions.
2. **Link:** connect every adapted control to source evidence.
3. **Lock:** preserve optionality, authority, disclosure, and consequences.
4. **Render:** create the selected interaction mode.

The compiler’s promise is explicit: **rebuild the path, not the task**.

### Adapted task

The source website and adapted experience remain synchronized. Each step presents an evidence ribbon and highlights the exact source field, instruction, document, or product behind it.

### Consequence boundary

A model may explain or rewrite presentation text. Deterministic code controls submission, purchase, payment, disclosure, and supporter access.

### Completion

The user receives an action and disclosure receipt. Participating websites receive only consented, aggregate friction evidence—not the user’s Interaction Passport or diagnosis.

## 5. Core user stories

### Transit renewal

As a person completing an unfamiliar service form, I can:

- understand the task one decision at a time;
- see where every answer came from;
- omit an optional phone number without penalty;
- ask a supporter about one exact step for a limited time;
- review all values, disclosures, and consequences;
- approve a simulated submission;
- receive an integrity receipt.

### Supervised PicturePath concept

In a same-device supervised concept review:

- an adult chooses the trusted-grown-up role and simple rules first;
- the child sees only two or three large picture choices;
- every choice has an inline **Hear it** control;
- **Ask only — this cannot buy** stays visible;
- one short confirmation returns to the adult review;
- the child does not see adult transaction details, analytics, wording controls, or task details;
- nothing is sent or bought.

### Website operator

As a participating website operator, I can:

- publish authoritative task semantics;
- test several interaction modes against one task;
- inspect aggregate friction points;
- receive source-level remediation proposals;
- publish a schema-valid website-authored task manifest with explicit provenance;
- avoid receiving a disability profile.

## 6. Three-sided flywheel

### User win

More independence, fewer errors, portable interaction preferences, and precise support without surrendering the whole task.

### Website win

Higher successful completion as a target, fewer repetitive support contacts, aggregate friction evidence, and a migration path from runtime adaptation to permanent source fixes.

### Platform win

Source-backed task maps, corrected interpretations, reusable adaptive components, partner manifests, and consented outcome evidence may improve later compilations after validation.

## 7. Controlled-runtime acceptance criteria

The release passes only when:

### Semantic integrity

- both source sites remain independently visible;
- two scenarios × four modes compile successfully;
- every compiled control maps to declared ActionGraph nodes;
- required nodes remain represented;
- optional phone information remains optional;
- no unknown or undeclared action becomes executable;
- PicturePath purchase authority remains blocked;
- all consequence checks remain deterministic.

### Supported decision-making

- supporter sharing exposes exactly one ActionGraph node;
- explicit consent is required;
- the share expires after 30 minutes;
- the supporter cannot inspect or control the rest of the session.

### Experience and evidence

- the compiler visibly shows Map, Link, Lock, and Render stages;
- each adapted step shows a mapped or guarded evidence state;
- the corresponding source element is progressively highlighted;
- switching modes visibly recompiles the task while preserving compatible values and position;
- reduced-motion preference disables nonessential movement;
- mobile presents the adapted task first with no horizontal overflow.

### Showcase truthfulness

- Demo Director contains 12 declared scenes whose minimum times total exactly 90 seconds; spoken playback may take longer so narration can finish;
- the same scene sequence supports pause, previous, next, and close;
- accelerated capture changes timing only, not product state or authorization;
- Demo Director never bypasses the deterministic guard;
- PicturePath remains outside the primary Demo Director sequence;
- browser capture completes without console or page errors.

### Receipts and website loop

- receipts include values, disclosures, source nodes, outcome, and SHA-256 integrity;
- Human Mode Studio labels its metrics as synthetic;
- Studio exposes source-level fixes and a generated `human-mode.json` manifest;
- scenario changes reset Action Map selection correctly.

## 8. Explicit non-goals

The MVP does not provide:

- arbitrary-web production reliability;
- automatic disability detection;
- legal, medical, financial, or eligibility advice;
- automatic accessibility compliance;
- real public-service submission;
- live retail ordering or payment;
- password, identity, or payment custody;
- unrestricted supporter access;
- background autonomy;
- real user analytics or efficacy claims.

---

## 9. v0.4 acceptance criteria — live-page adapter

### User ownership

- Human Mode is launched from the browser toolbar or side panel, not a website-controlled disability bubble.
- The exact loopback runtime contract is negotiated before arbitrary-site access is requested.
- Arbitrary-site access is requested only after the user presses compile and the local runtime proves compatible zero-action authority.
- The user states a goal or accepts a page-derived candidate goal.
- Modes are selected by the user and never inferred from diagnosis.

### Data minimization

- no field value, checked state, password, file, cookie, storage, browser-history, query-string, or fragment data appears in `LivePageSnapshot`;
- hidden controls are omitted and counted;
- password controls are represented only as sensitive omitted;
- Pydantic rejects unknown capture properties.

### Live task scope

- exactly one clearly labelled form or smallest supported group is selected inside visible main content;
- navigation, banners, footers, links, inert content, hidden content, and zero-size controls are left out;
- input, select, and textarea controls require explicit page labels and never use option text, technical IDs or names, values, or checked state as fallback labels;
- tied candidates, enabled unlabelled controls, and selected regions over 40 controls stop before compilation;
- the side panel shows count-only scope evidence while the API continues to receive the existing strict snapshot.

### Semantic preservation

- every required visible control is represented as required;
- optional controls remain optional;
- every step maps to an exact source selector and ActionGraph node;
- consequence-bearing controls expose a consequence statement;
- every live compilation passes all seven verifier checks.

### Authority

- all live steps use `action_id=null`;
- no live route clicks, fills, submits, purchases, deletes, navigates, or communicates;
- source highlighting occurs only after explicit user selection;
- optional GPT-5.6 output may modify wording only and is re-verified.

### Handoff readiness

- root and scoped `AGENTS.md` files are present;
- `.codex/setup.sh` creates a clean environment without secrets;
- task board items define allowed files, dependencies, tests, and done criteria;
- current state and known limitations are machine-readable;
- a new agent can run the fast suite from a clean checkout.
