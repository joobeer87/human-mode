# HM-062 Evidence — Build Week Release Candidate

## Scope

Task `HM-062` freezes and documents the current v0.4 product. It does not add a website action, extension permission, remote compiler, field-value capture, production cutover, child-readiness claim, accessibility-compliance claim, or arbitrary-website claim.

## Release package

- `docs/CHALLENGE_SUBMISSION.md` contains paste-ready public copy, truthful link states, the selected **Apps for Your Life** track, setup and safety summaries, current asset paths, and a final submission checklist.
- `docs/DEMO_SCRIPT.md` contains one complete narration sentence for each of the 12 controlled scenes. The scene minimums total 90 seconds, while spoken playback may run longer to finish sentences. The current-source extension segment is optional and remains operator-reviewed.
- `README.md` separates the synthetic port-8000 showcase from the four-route port-8001 read-only extension service and records Codex, GPT-5.6, platform, setup, test, and Build Week change boundaries.
- `app_io_manifest.json` machine-separates controlled-showcase inputs and outputs from the extension's smaller read-only envelope.
- `docs/RELEASE_NOTES_v0_4.md` records the current 234-test and 8-schema release snapshot and its important limitations.

## Claim boundary

- Every current v0.4 live graph remains a candidate. The extension may notice a `human-mode.json` link but does not fetch or verify it. A supported-site profile can narrow and label checks but cannot make inferred meaning authoritative.
- The migrated Bank of Canada profile remains **Untested page — draft to check**. Historical public-page evidence was not relabelled as current-source proof.
- The controlled demo uses made-up data and does not contact, submit, send, buy, or deliver a website report.
- PicturePath remains an optional concept that has not been tested with children.
- The optional GPT-5.6 wording path is implemented, off by default, and not live-smoke-tested with an authorized API key for this candidate. The extension runtime does not accept model input.
- Current-source normal-Chrome visual, keyboard, and audible review remains an operator check.

## Current assets

`scripts/capture_previews.py` generated 12 tracked release images from the controlled local demo:

- ten 1920 × 1080 stills;
- `evidence/2026-07-19_build_week_thumbnail.png` at 1800 × 1200, 3:2, and below 5 MB;
- `evidence/2026-07-19_build_week_contact_sheet.png` at 1800 × 1200.

`evidence/2026-07-19_build_week_asset_manifest.json` records every image path, role, dimensions, SHA-256 hash, capture-source hashes, and the capture-time Git revision. It states that only synthetic demo values may appear and that no real form value, live website, or browser profile was captured.

The two tracked July 11 preview images were removed because they predated the current UI and extension-presentation work. Their ignored local release manifests remain historical workstation artifacts and are not part of the public Git index. The timestamped HM-062 assets are the only current release set.

`scripts/capture_showcase.py` generated 12 captioned 1920 × 1080 storyboard scenes. `evidence/showcase/2026-07-19_showcase_capture.json` records their hashes and capture-source hashes, confirms 90 seconds of minimum scene time in a ClearStep-to-Trust primary tour with zero PicturePath scenes, and keeps audio and final video at `operator_pending`. The shared mode label may remain visible in the page header, but the tour never activates it. The tool does not fabricate an MP4 or audio pass.

## Build Week requirements checked on 2026-07-19

The current public [official rules](https://openai.devpost.com/rules), [FAQ](https://openai.devpost.com/details/faqs), [dates](https://openai.devpost.com/details/dates), and [Devpost submission steps](https://help.devpost.com/article/126-know-your-submission-steps) were reviewed before the release package was written.

The package covers one track, English project copy, a public repository, working review instructions, the required Codex Session ID placeholder, a public YouTube video plan under three minutes with audio, Codex and GPT-5.6 explanations, and a dated distinction between pre-existing work and work completed during the submission period. The app's scene minimums total 90 seconds, but the final exported video must be measured because complete spoken sentences can extend playback. Account-gated labels and the final Session ID are not guessed.

The rules page still lists Quebec as excluded. `competition_entry_go` therefore remains false unless the organizer provides written confirmation or the published rules change. Public-gallery permission is tracked separately and also remains pending.

## Validation

Pre-change clean baseline:

- `.\.codex\setup.ps1` — pass; 26 generated artifacts, extension validation, and 234 tests.
- `.\.codex\validate_fast.ps1` — pass; 34 handoff files, 23 task contracts, 200 indexed blobs, 26 generated artifacts, 8 schemas, and 234 tests.

HM-062 task checks before the source commit:

- `python scripts/capture_previews.py` — pass after two capture-runner corrections; 12 assets, exact dimensions and hashes, stills complete, audio/video operator pending.
- `python scripts/capture_showcase.py` — pass after the runner used the existing Demo Director state API for scenes with open dialogs; 12/12 scenes, storyboard complete, Trust activated, zero PicturePath scenes, audio/video operator pending.
- visual inspection of the thumbnail, contact sheet, ClearStep, Trust, extension setup, PicturePath concept, local help, made-up report, and final scene — pass for current-source layout and truthful labels.
- Python compilation and JavaScript syntax — pass.
- `scripts/validate_ui.py` — pass; structure, plain public language, motion, unique IDs, and assets.
- `scripts/validate_extension.py` — pass; MV3 permissions, task-region and public-page gates, privacy, assets, and JavaScript syntax.
- `scripts/validate_handoff.py` — pass before task closeout; 34 handoff files and 23 task contracts.
- `scripts/validate_publication.py` — pass against the complete staged source commit; 225 indexed blobs and no private-path, secret, or habitat finding.
- `scripts/generate_artifacts.py --check` — pass; 26 files current.
- `scripts/validate_artifacts.py` — pass; 8 schemas, generated samples, 8 controlled fixture routes, 1 read-only live route, and supported-site profiles.
- `python -m pytest -q` — pass; 234 tests. The only warning is the existing Starlette/httpx deprecation warning.
- three independent read-only audits of submission claims, generated assets, and closeout state — required before final staging; all actionable findings are corrected or recorded below.

The authoritative release source hash, validation timestamps, validation command, indexed files, and result are recorded only by the following receipt commit in `evidence/public_build_receipt.json`. On the public branch, run `python scripts/validate_publication.py --verify-receipt`; `release_candidate_ready` is true only while that command passes. Any later source change requires a new source commit, full validation, and receipt-only commit.

## Final status

| State | Value | Reason |
|---|---|---|
| `release_candidate_ready` | `true` after receipt verification | Copy, assets, tests, full validation, source commit, and following v2 receipt form one candidate. |
| `public_gallery_ready` | `false` | Final narrated video, audible review, public video URL, Session ID, and gallery permission remain operator or organizer pending. |
| `competition_entry_go` | `false` | The published rules still exclude Quebec; written organizer confirmation or amended rules is required. |

## Operator-pending work

1. Reload the current unpacked extension in the normal Chrome recording profile and complete the visual, keyboard, and local-voice review.
2. Record, export, and watch the final video from start to finish; confirm every sentence and caption is complete and the file is under three minutes.
3. Upload the final video publicly to YouTube and record its URL.
4. Use `/feedback` in the primary Codex task and paste the returned Session ID into the submission.
5. Record the organizer's written Quebec eligibility or permitted-gallery response.

## Rollback and next task

Revert the HM-062 source-and-asset commit and its following receipt-only commit together. Do not reuse the receipt for changed source.

`HM-045` is the next validator-selectable task. `HM-063` remains planned and must not start until the operator explicitly accepts the HM-061 topology and the submitted release anchor is protected.
