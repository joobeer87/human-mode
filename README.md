# Human Mode MVP — v0.4.0

> **Responsive design taught websites to adapt to screens. Human Mode teaches websites to adapt to people.**

Human Mode shows a website task in a clearer view chosen by the person using it. It keeps required information, optional information, sharing, and what happens next separate and visible.

The internal code name is **MEAT Mode**: **Meaning, Evidence, Actions, Trust**.

Human Mode does not guess why someone wants help, promise automatic accessibility compliance, or use website buttons on its own.

![Human Mode controlled demo release candidate](evidence/2026-07-19_build_week_thumbnail.png)

## Two separate review surfaces

Human Mode deliberately keeps its polished product story separate from its live-page pilot.

| Surface | Purpose | What it can do | What it cannot do |
| --- | --- | --- | --- |
| Controlled showcase on port 8000 | Primary 12-scene review using made-up transit and toy pages | Demonstrate ClearStep, Focus, Trust, local preferences, local help previews, final review, and Studio | Contact anyone, submit a real form, or buy anything |
| Read-only extension service on port 8001 | Secondary pilot on a page the user explicitly approves | Read bounded page structure and labels, build a candidate view, and highlight one source after a user request | Accept a Passport, answers, model settings, or action commands; click, fill, submit, buy, delete, sign, navigate, or send anything |

The showcase uses synthetic data. Its help preview, demo record, receipt, and Studio report stay local and are not evidence of a real website transaction. By default, it contacts no outside service. If an operator explicitly enables optional GPT wording, the saved graph and preferences are sent to OpenAI for wording only; the judge demo leaves this off. The live extension uses a different service and a smaller API so showcase-only routes cannot be reached through it.

## v0.4 milestone: a real read-only page adapter

The new Chromium Manifest V3 extension can inspect the active page after an explicit user action and compile a **candidate** ActionGraph from live structure and accessible labels.

It captures:

- sanitized origin and path;
- page title, language, headings, and bounded text blocks;
- visible interactive element type, label, selector, required state, disabled state, and option labels;
- form method and a sanitized action path;
- a declared `human-mode.json` manifest URL when present.

It does **not** capture:

- form-field values or checked state;
- passwords, selected files, form payloads, cookies, local storage, session storage, or browser history;
- URL query parameters or fragments.

The live adapter has no action authority. Every generated live step has:

```json
{"read_only": true, "action_id": null}
```

The extension can highlight source evidence only after the user selects **Show on original page**. It contains no click, fill, submit, purchase, deletion, navigation, or messaging command.

## Controlled showcase journeys

Everything in these journeys is made up and runs locally.

### ClearStep

A made-up public-service task for adults who benefit from one clear, safe decision at a time:

- age-appropriate plain language and optional speech;
- one meaningful step at a time;
- source-linked PDF evidence;
- a local one-question help preview that does not contact anyone;
- optional information staying optional;
- a final review that sends nothing;
- a local demo record.

### PicturePath

A supervised toy-choice concept that still needs testing with children:

- visual and spoken choices;
- parent-defined category and price policy;
- seller, sponsorship, delivery, and recurring-charge disclosure;
- one child choice shown to a grown-up on the same device;
- no checkout, payment, account, or address capability.

### Platform modes

- **ClearStep:** one clear decision at a time.
- **Focus:** required work first, unrelated material suppressed.
- **Trust:** disclosure and consequence-bearing controls brought forward.
- **PicturePath:** visual and audio presentation with no added authority.

## Architecture at a glance

```text
CONTROLLED SHOWCASE                    READ-ONLY LIVE EXTENSION
made-up task + Interaction Passport    approved page structure + labels
                │                                      │
                ▼                                      ▼
      authoritative fixture graph            redacted page snapshot
                │                          no values · query · cookies
                ▼                                      │
      deterministic compilation                         ▼
      optional GPT-5.6 wording                 candidate ActionGraph
      followed by meaning checks                         │
                │                                      ▼
                ▼                           deterministic compilation
 local demo UI, previews, receipt             no Passport · model · actions
 and Studio report; nothing is sent                      │
                                                       ▼
                                            read-only adaptive side panel
                                           highlight only on user request
```

The source website remains the place where the real task happens. Every live-page result in v0.4 is a draft to compare with the original page. The extension may notice a `human-mode.json` link, but it does not fetch or verify that file yet. Every live step keeps its exact source selector and source node.

## Build Week judge path

Python 3.11+ is required.

### 1. Start the controlled showcase

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python app.py
```

On Windows PowerShell:

```powershell
.\\.codex\\setup.ps1
.\\.venv\\Scripts\\python.exe app.py
```

That starts the controlled showcase. Open:

- Product: `http://127.0.0.1:8000/`
- Synthetic live page: `http://127.0.0.1:8000/demo/live`
- API: `http://127.0.0.1:8000/docs`

Select **Watch the product** for the primary 12-scene guided story. Its scene times add up to 90 seconds, but spoken playback can take longer so sentences are not cut off. No API key, account, real form, or public website is required.

### 2. Optionally review the read-only extension

The browser extension uses a separate read-only runtime so demo actions and Studio routes are not exposed through its service. Start it in another terminal only when reviewing the extension:

```powershell
.\scripts\run_extension_service.ps1
```

On macOS or Linux:

```bash
bash scripts/run_extension_service.sh
```

The extension runtime listens on `http://127.0.0.1:8001` and exposes exactly four routes: health, version and capability negotiation, supported-profile metadata, and deterministic read-only compilation. It has no API documentation, fixture, Passport, support, receipt, Studio, or model route. The extension accepts only exact local HTTP service roots using `127.0.0.1` or `localhost`.

Page-specific checks live in versioned files under `static/profiles/`, not in the side-panel display code. They can reduce what the extension reads and compare page labels in order, but they cannot add permission, meaning, values, or website actions. The current Bank of Canada profile is still being moved to this format, so it is shown as **Untested** until fresh checks of the current extension pass.

No API key is needed for deterministic operation.

### Supported review environments

- The primary review path is Windows with Python 3.12. Current automated extension evidence uses Playwright Chromium; current-source review in an everyday Chrome profile is still an operator check.
- The code requires Python 3.11 or newer, and the extension manifest requires Chrome 116 or newer.
- PowerShell launchers are provided for Windows. POSIX launchers are provided for macOS and Linux, but the full everyday-Chrome journey has not been attested there.
- Safari and Firefox extensions are not part of v0.4.

### Optional GPT-5.6 wording pass

The controlled showcase API includes an optional GPT-5.6 path that can propose titles, prompts, and help text. It cannot add fields, alter optionality, change consequences, or grant action authority. A deterministic verifier rejects drift. The isolated browser-extension runtime never accepts this option and always compiles locally with deterministic code.

This optional path is implemented but has not been live-smoke-tested with an authorized API key for this release candidate. The primary demo therefore uses the deterministic compiler and does not pretend that a model call happened.

```bash
export OPENAI_API_KEY='...'
export HUMAN_MODE_LIVE_AI=1
export HUMAN_MODE_MODEL='gpt-5.6'
python app.py
```

## Install the browser extension

Opening the local demo does not install the browser extension. Chrome keeps installation and website access under your control.

1. Start the isolated extension runtime with `.\scripts\run_extension_service.ps1` on Windows or `bash scripts/run_extension_service.sh` elsewhere.
2. Open `chrome://extensions` in Google Chrome.
3. Enable **Developer mode**.
4. Choose **Load unpacked** and select `browser_extension/`.
5. Open Chrome's Extensions menu and pin **Human Mode**.
6. Open an `http` or `https` page.
7. Select the Human Mode toolbar action and press **Make my view**.
8. Approve access only to the website named by Chrome.

On Windows, `.\scripts\open_extension_review.ps1` checks the compatible read-only runtime, Chrome, and extension folder without changing anything. Add `-Open` to open Chrome's extensions page and the extension folder; the reviewer still performs every installation and permission step.

The manifest grants loopback HTTP access for the local service. The side panel checks the service identity, version, and read-only limits before compiling. Access to other websites is optional and requested for the current site only after the user selects **Make my view**.

## Validate

```bash
bash scripts/validate.sh
```

The default suite checks:

1. Python and JavaScript syntax.
2. Existing UI structure and motion contracts.
3. Manifest V3 assets and least-privilege permissions.
4. Eight JSON Schemas and generated examples.
5. Eight fixture scenario/mode routes, one showcase live route, and four isolated extension routes.
6. Two hundred thirty-four unit, API, public-language, generated-artifact, and publication tests.
7. Production live-capture, zero-value privacy, source highlighting, and side-panel rendering in a browser harness.
8. The full inherited browser journey when the environment permits localhost navigation.

The current focused browser test runs the production extension scripts without installing the extension. Historical installed-extension evidence from an earlier source revision used temporary Playwright Chromium profiles that were deleted after the test. The latest source still needs a fresh installed-extension run and review in an everyday Chrome profile. Neither check proves that arbitrary websites work.

Public releases also use an index-bound scan, a non-writing generated-artifact check, and a two-commit source/attestation workflow. See [`docs/PUBLICATION.md`](docs/PUBLICATION.md).

Current Build Week review assets are listed in [`evidence/2026-07-19_build_week_asset_manifest.json`](evidence/2026-07-19_build_week_asset_manifest.json). The [3:2 thumbnail](evidence/2026-07-19_build_week_thumbnail.png), [review contact sheet](evidence/2026-07-19_build_week_contact_sheet.png), and [12-scene captioned storyboard](evidence/showcase/2026-07-19_showcase_capture.json) are generated from the controlled synthetic demo. They are not proof of a live website transaction. Final narration and the public video remain operator-reviewed release steps.

## How Codex helped build it

Codex was used as a coding and review partner, not as the product's authority. It helped turn product criticism into clear data rules, small implementation waves, automated browser checks, privacy tests, generated schemas, regression tests, evidence records, and plain-language corrections. This made it possible to fix narration cutoffs, page density, Chrome setup, source identity, permission ordering, and extension presentation quickly while checking the same safety rules after each wave.

The human builder kept the important decisions: rebuild the path rather than the task; keep modes user-selected; keep live graphs as candidates; keep the extension read-only; separate the showcase from the live service; and be explicit about what has and has not been tested. GPT-5.6 is limited to an optional wording proposal in the controlled service. Deterministic code owns meaning, policy, identifiers, verification, and every authority decision.

## Build Week change disclosure

Human Mode existed before the official July 13–21, 2026 Build Week period. At the start of the period, the repository already included the ActionGraph core, synthetic ClearStep and PicturePath journeys, an early read-only Manifest V3 adapter, an optional GPT wording adapter, and the first validation and publication tools.

Work during the official period completed or added the current narration lifecycle, explicit normal-Chrome setup, denser pages without smaller text, adversarial privacy tests, stable source identities and grouped controls, the isolated port-8001 extension service, versioned supported-page checks, guided ClearStep/Focus/Trust side-panel views, and the long-term architecture and release-candidate hardening. Git history provides the exact commit record.

## Codex handoff

Codex should begin with:

1. [`AGENTS.md`](AGENTS.md)
2. [`codex/START_HERE.md`](codex/START_HERE.md)
3. [`codex/CURRENT_STATE.json`](codex/CURRENT_STATE.json)
4. [`codex/TASK_BOARD.md`](codex/TASK_BOARD.md)
5. [`codex/DEFINITION_OF_DONE.md`](codex/DEFINITION_OF_DONE.md)

Bootstrap a clean environment:

```bash
bash .codex/setup.sh
```

On Windows, use `.\\.codex\\setup.ps1`.

Run the fast contract suite:

```bash
bash .codex/validate_fast.sh
```

On Windows, use `.\\.codex\\validate_fast.ps1`.

The handoff includes machine-readable tasks, acceptance tests, worktree lanes, architecture decisions, known limitations, and copy-ready Codex prompts.

Long-term technical direction is documented in:

- [`docs/TARGET_ARCHITECTURE.md`](docs/TARGET_ARCHITECTURE.md) — current versus target product boundaries;
- [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md) — privacy, hostile-page, permission, service, and evidence risks;
- [`docs/READ_ONLY_PRESENTATION.md`](docs/READ_ONLY_PRESENTATION.md) — how the extension can gain the demo's clarity without gaining transaction authority;
- [`docs/SUPPORTED_SITE_PROFILE.md`](docs/SUPPORTED_SITE_PROFILE.md) — versioned exact-page test evidence;
- [`docs/ROADMAP.md`](docs/ROADMAP.md) — dependency-ordered delivery plan;
- [`docs/DOCUMENTATION_MAP.md`](docs/DOCUMENTATION_MAP.md) — source-of-truth routing.

## Repository map

```text
AGENTS.md                 repository-wide Codex operating contract
.codex/                   deterministic setup and fast validation
browser_extension/        user-owned Manifest V3 read-only adapter
codex/                    task board, prompts, state, and handoff records
human_mode/               models, compilers, verifier, guards, API
static/                   product UI and synthetic source websites
schemas/                  machine-readable contracts
scripts/                  generation, validation, smoke, and capture tools
tests/                    unit/API tests and live snapshot fixture
evidence/                 generated examples, screenshots, and run evidence
docs/                     product, architecture, safety, and release records
app_io_manifest.json       application handoff surface
```

## Non-negotiable boundaries

- The source website remains the transaction source of truth.
- A mode is user-selected; disability is never inferred.
- Human Mode does not claim to make a site legally compliant.
- Live capture never includes field values, credentials, files, cookies, or storage.
- Live compilation never creates executable action authority.
- Consequential actions in fixture demos remain deterministic and explicitly confirmed.
- PicturePath shows one choice to a grown-up on the same device and cannot purchase.
- The help preview contains one approved task item and does not contact anyone.
- Public made-up evidence is clearly labelled as made up.

## License

Human Mode is released under the MIT License. Its Python dependencies are listed in `pyproject.toml` and `requirements*.txt`; each dependency keeps its own license. The synthetic demo pages, names, data, icons, and release images are original to this MVP. No third-party music or media is included.
