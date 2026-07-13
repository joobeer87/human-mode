# Privacy, Safety, and Accessibility Boundary

## Safety model

Human Mode separates language/model judgment from action authorization.

The model may help structure or phrase an interface. Deterministic code controls:

- whether an action exists in the task manifest;
- whether required confirmations are complete;
- whether the current mode has authority;
- what supporter scope can be shared;
- what data is listed in the receipt.

## ClearStep dignity principles

- The user selects a mode; Human Mode does not diagnose them.
- Language must be age-appropriate and must not imply lower intelligence.
- The user may decline assistance.
- A supporter cannot take over by default.
- The original source and original wording remain available.
- Every correction must be visible to the user.
- No hidden submissions or background actions are allowed.

## PicturePath child protection

- A grown-up starts and defines the supervised preview.
- Product choices are filtered deterministically against category and price rules.
- Sponsored placement remains visible.
- The child can make one choice for a grown-up to review on the same device.
- Checkout, payment, address, and account authority are absent.
- Adult review in this MVP checks only a made-up choice, not an order.
- The demo should avoid showing a child's face, real account, address, or payment data.

## Data minimization

The Interaction Passport stores interaction preferences, not diagnoses:

- language;
- instruction density;
- number of steps visible;
- audio and symbol preference;
- confirmation preference;
- reduced motion;
- scoped supporter permissions.

The MVP keeps the passport in the browser session. It is not sent to the synthetic partner website.

## Website evidence

Human Mode Studio uses synthetic metrics in this MVP. A production design should permit only:

- consented aggregate friction events;
- minimum cohort thresholds;
- no individual disability profile;
- no medical diagnosis;
- no sale of child or accessibility interaction data;
- deletion and audit controls.

## Accessibility compliance boundary

Human Mode does not claim to make a website legally compliant. It should complement, not replace:

- source-level accessible design;
- semantic HTML;
- operating-system and browser accessibility;
- assistive technology;
- testing with people with lived experience;
- remediation by the website owner.

## Demo truth boundary

All identities, services, documents, products, metrics, and outcomes are fictional. No real external action occurs.

## v0.4 live adapter boundary

The browser extension collects page **structure**, not user-entered content. It first chooses one clearly labelled task area inside visible main content and leaves out navigation, banners, footers, links, inert content, hidden content, and zero-size controls. It never accesses or serializes field values, checked state, selected files, passwords, cookies, local storage, session storage, or browsing history. URLs are reduced to origin and path before leaving the page.

Data-entry controls require an explicit page label. Human Mode does not turn option text, technical IDs or names, values, or checked state into a label. A tied choice between task areas, an enabled unlabelled control, or more than 40 controls stops the read before anything is compiled. Only count totals about the chosen scope stay in the extension; the API contract is unchanged.

Website access is optional per origin and requested only after an explicit compile action. The extension has no always-on content script.

A live ActionGraph inferred without a partner manifest is labeled a candidate. The model may improve presentation wording, but deterministic code owns source identity, required state, optional state, consequences, and authority.

Source highlighting is a reversible visual annotation. It is the only source-page mutation in v0.4.
