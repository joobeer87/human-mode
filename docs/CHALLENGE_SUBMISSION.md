# Human Mode — Build Week submission draft

This file is paste-ready where the facts are known. Angle-bracket fields must be replaced before submission. Do not remove a pending label until the matching check has passed.

## Submission status

```text
release_candidate_ready: true
public_gallery_ready: false
competition_entry_go: false
repository_published: true
final_video_exported: false
final_audio_review_passed: false
codex_session_id_added: false
eligibility_confirmation_received: false
```

These values describe the final public two-commit release branch and are valid only while `python scripts/validate_publication.py --verify-receipt` passes and the repository URL opens publicly. `competition_entry_go` stays `false` while the official rules exclude Quebec, unless the organizer provides written confirmation or publishes amended rules. A public-gallery submission must also wait for confirmation that it is permitted outside the competition.

## Paste-ready fields

**Project name:** Human Mode

**Track:** Apps for Your Life

**Submitter type:** `<INDIVIDUAL_OR_TEAM>`

**Country of residence:** Canada — Quebec eligibility confirmation pending

**Tagline:** A clearer way through the web.

**One-sentence description:** Human Mode turns a website task into source-linked steps and shows them in a view chosen by the person using it, without taking control of the website.

**Repository URL:** <a href="https://github.com/joob%65er87/human-mode">https://github.com/joob&#101;er87/human-mode</a>

The repository URL must open without special access and show the release source followed by its receipt-only attestation commit. If either check fails, change `repository_published` and `release_candidate_ready` back to `false`.

**Public video URL:** `<PUBLIC_YOUTUBE_VIDEO_URL>`

**Working build or installation URL:** <a href="https://github.com/joob%65er87/human-mode#build-week-judge-path">https://github.com/joob&#101;er87/human-mode#build-week-judge-path</a>

**Primary Codex Session ID from `/feedback`:** `<PRIMARY_CODEX_SESSION_ID>`

**Thumbnail:** `evidence/2026-07-19_build_week_thumbnail.png` — 1800 × 1200, 3:2, under 5 MB

**Built with:** Python, FastAPI, Pydantic, JavaScript, Chrome Extension Manifest V3, Playwright, pytest, Codex, and an optional GPT-5.6 wording adapter

**License:** MIT

## Current asset inventory

- Submission thumbnail: `evidence/2026-07-19_build_week_thumbnail.png`
- Four-view contact sheet: `evidence/2026-07-19_build_week_contact_sheet.png`
- Primary gallery stills: `evidence/2026-07-19_build_week_clearstep.png`, `evidence/2026-07-19_build_week_trust.png`, `evidence/2026-07-19_build_week_task_details.png`, and `evidence/2026-07-19_build_week_for_websites.png`
- Secondary setup still: `evidence/2026-07-19_build_week_extension_setup.png`
- Optional concept still: `evidence/2026-07-19_build_week_picturepath_concept_optional.png`
- Asset dimensions, hashes, source hashes, and media status: `evidence/2026-07-19_build_week_asset_manifest.json`
- Captioned 12-scene storyboard and hashes: `evidence/showcase/2026-07-19_showcase_capture.json`

All tracked release images use made-up local data. The asset manifest records `audio.status=operator_pending` and `video.status=operator_pending`; these stills are not the final narrated submission video.

## Technology, setup, and safety

**Technology summary:** The controlled showcase is a local Python and JavaScript app. The live pilot is an unpacked Chrome extension connected to a separate read-only local service. Clear data rules, fixed safety checks, automated browser reviews, and 234 tests keep task meaning and website authority outside the wording model.

**Setup path:** Clone the repository, follow the **Build Week judge path** in `README.md`, run the controlled showcase on port 8000, and use the isolated service on port 8001 only for the optional extension review. The primary demo needs no account, API key, or public website.

**Safety statement:** The live extension reads bounded page structure and labels only after a user action. It reads no form values or checked state and has no command to click, fill, submit, buy, delete, sign, navigate, or send. Modes are chosen by the user, and Human Mode makes no disability diagnosis or automatic accessibility-compliance claim.

## Project description

Websites already change to fit different screen sizes, but many still expect every person to read, remember, decide, and follow instructions in the same way. A difficult layout can hide what is required, what can be skipped, what information will be shared, and what happens next.

Human Mode rebuilds the path through a task without changing the task itself. It makes a source-linked map of the goal, questions, documents, review steps, and planned result. The person then chooses a clearer view. ClearStep shows one decision at a time. Trust makes required information, optional information, sharing, and the next result easier to inspect. The original page stays available for comparison.

The primary demonstration is a controlled 12-scene transit-card example built from saved, made-up task data. Its scene times add up to 90 seconds, but browser narration can take longer so complete sentences are heard. It shows a clearer view, links each step to the sample page, keeps an optional phone number optional, previews one local help question, and stops at a final review. It does not contact a supporter, submit an application, or send information.

The secondary demonstration is a read-only Chrome extension. The user opens it and asks it to read one limited part of the visible page. For a non-local website, Chrome asks for access to that website only. The local made-up page already has loopback access for the local service, so it does not show a new site prompt. The extension does not read field values or checked state and cannot click, fill, submit, buy, delete, navigate, or send a message. The only page change it can make is a temporary source highlight after the user selects **Show on original page**.

Every live page map in v0.4 is a draft to check against the original page. The extension may notice a website task-guide link, but it does not fetch or verify that file yet. Page-specific checks can reduce what the extension reads, but they cannot make guessed meaning authoritative. Human Mode does not claim to work reliably on arbitrary websites and does not claim automatic accessibility compliance.

PicturePath is an optional concept preview outside the primary judge sequence. It explores a supervised child view in which an adult sets simple rules and reviews one choice on the same device. It has not been tested with children, and it never sends a request or buys anything.

## How Codex and GPT-5.6 were used

Codex was the main build partner. It helped turn the product rules into clear data rules, implement the controlled web demo and read-only extension, add privacy and authority checks, review public wording, build regression tests, and maintain a two-commit release process. Important product decisions stayed explicit in code and documentation: no live field values, no website actions, exact source links, and a visible distinction between proven behavior and work that is still pending.

The repository also contains an optional GPT-5.6 wording path for a limited showcase. GPT-5.6 may suggest presentation wording only. It cannot add or remove a field, change whether something is required, invent a value, change who receives information, or create an action. Deterministic code checks the returned structure and rejects wording that changes meaning or claims a false action.

That optional external API path was not live-smoke-tested for this release because no API key was authorized. It is off by default, and the judge-facing demo runs without credentials. Do not say that a live GPT-5.6 call was demonstrated unless new evidence is recorded before submission.

## What was built during Build Week

The earlier project already had the controlled Human Mode idea, saved task fixtures, and core semantic contracts. During Build Week, the work focused on making the read-only pilot safer and more reviewable:

- normal-Chrome extension setup and exact-origin permission;
- privacy-safe page reading with no field values or checked state;
- stable source links, IDs, grouped choices, and fail-closed page checks;
- an isolated loopback development runtime and versioned supported-site profiles;
- clearer ClearStep, Focus, and Trust side-panel views;
- complete local browser narration controls and responsive panel checks;
- expanded architecture, threat, limitation, validation, and release documentation;
- a reproducible test and two-commit attestation workflow.

The proposed production move from the loopback Python service to an extension-local compiler is documented, but it has not been accepted or implemented.

## Judge review path

1. Run the controlled app and select **Watch the product**.
2. Review the complete 12-scene guided demo with captions. Its minimum scene times total 90 seconds; spoken playback may take longer to finish sentences.
3. Open **Easier view**, switch between ClearStep and Trust, and compare each step with the made-up source page.
4. Open **Task details** to see source links, prerequisites, planned sharing, and what happens next.
5. Treat the read-only extension as a secondary pilot and follow its exact installation instructions.
6. If the Bank of Canada profile is shown, keep its label **Untested page — draft to check**. It is not current proof of the richer extension build.

## Technical facts for the submission

- Current automated suite: **234 tests**.
- Current generated schema set: **8 schemas**.
- Live results: every current v0.4 result is a read-only draft to compare with the original page.
- External actions: none in the live extension.
- Controlled-demo contacts, submissions, purchases, and website reports: made up and local only.
- Public-page support claim: none; the Bank of Canada profile remains **Untested page — draft to check**.
- Current true unpacked-extension rerun after the latest hardening: pending.
- Normal-Chrome visual, keyboard, and audible review of the current source: pending.

## Do not claim

- that Human Mode works on every website;
- that a live candidate map is verified meaning;
- that Human Mode is approved by or affiliated with a website shown in a demo;
- that the product provides automatic accessibility compliance;
- that PicturePath is child-tested;
- that the optional GPT-5.6 path has current live API evidence;
- that the demo contacts, sends, submits, purchases, or collects real activity.

## Final release and submission checklist

- [x] The clean release source commit passes the full validation suite.
- [x] A following receipt-only commit passes publication receipt verification.
- [x] The public repository opens without special access and shows those exact two commits.
- [ ] The README judge path works from a fresh clone.
- [x] The current 3:2 thumbnail and gallery images match the attested source.
- [ ] The public YouTube video is under three minutes and passes the full audible review in `docs/DEMO_SCRIPT.md`.
- [ ] The primary Codex Session ID from `/feedback` replaces its placeholder.
- [ ] The submitter type and every account-gated form field are copied from the live form rather than guessed.
- [x] Third-party tools and the MIT license are acknowledged; all shown demo names, pages, and data are either original, made up, or clearly attributed.
- [ ] Written organizer confirmation or amended rules resolve Quebec eligibility before any competition entry.
- [ ] The repository, video, and working build remain available through the published judging-access period.
- [x] `release_candidate_ready`, `public_gallery_ready`, and `competition_entry_go` are reported separately and truthfully.

Official working references: [Build Week rules](https://openai.devpost.com/rules), [FAQ](https://openai.devpost.com/details/faqs), [dates](https://openai.devpost.com/details/dates), and [Devpost submission steps](https://help.devpost.com/article/126-know-your-submission-steps).
