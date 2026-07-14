# Human Mode MVP — v0.4.0

> **Responsive design taught websites to adapt to screens. Human Mode teaches websites to adapt to people.**

Human Mode is a user-owned interaction runtime. It maps a website task into an explicit **ActionGraph**, renders a mode-specific path, verifies that required, optional, disclosure, and consequence semantics remain intact, and keeps deterministic control over anything that could affect the outside world.

The internal code name is **MEAT Mode**: **Meaning, Evidence, Actions, Trust**.

Human Mode is not a site-controlled accessibility bubble, an automatic compliance product, or an autonomous browser agent.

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

## Existing product journeys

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
live page after explicit user action
DOM structure + accessible labels + required state
                │
                ▼
       redacted LivePageSnapshot
     no values · no query · no cookies
                │
                ▼
        candidate ActionGraph
 meaning · evidence · actions · trust
                │
      mode + Interaction Passport
                │
                ▼
     deterministic canonical steps
 optional GPT-5.6 wording-only pass
                │
                ▼
         semantic verification
                │
                ▼
      read-only adaptive side panel
 source highlight only on user request
```

## Run Human Mode locally

Python 3.11+ is required.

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

The browser extension uses a separate read-only runtime so demo actions and Studio routes are not exposed through its service. Start it in another terminal only when reviewing the extension:

```powershell
.\scripts\run_extension_service.ps1
```

On macOS or Linux:

```bash
bash scripts/run_extension_service.sh
```

The extension runtime listens on `http://127.0.0.1:8001` and exposes only health, version and capability negotiation, supported-profile metadata, and deterministic read-only compilation. It has no API documentation route. The extension accepts only exact local HTTP service roots using `127.0.0.1` or `localhost`.

Supported-page checks live in strict versioned data under `static/profiles/`, not in the side-panel renderer. A profile can only narrow the ordinary safe capture and verify page-derived semantics, including exact ordered choice labels; it never grants permission, changes meaning, or adds website actions. Profile schema v1 deliberately rejects disabled and grouped-control profiles that it cannot prove at the compiled-step level. Promotion requires distinct typed preflight and true unpacked-extension proof bound to the same semantic contract and exact runtime-source digest. The current Bank of Canada migration profile remains **migration pending**, so it is shown as **Untested** until those current checks pass.

No API key is needed for deterministic operation.

### Optional GPT-5.6 wording pass

The controlled showcase API can optionally let GPT-5.6 propose titles, prompts, and help text. It cannot add fields, alter optionality, change consequences, or grant action authority. A deterministic verifier rejects drift. The isolated browser-extension runtime never accepts this option and always compiles locally with deterministic code.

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

Arbitrary-site origin access is optional and requested only for the active site when the user presses compile and a fresh local version and authority check passes. The fixed host permissions cover only the local runtime.

## Validate

```bash
bash scripts/validate.sh
```

The default suite checks:

1. Python and JavaScript syntax.
2. Existing UI structure and motion contracts.
3. Manifest V3 assets and least-privilege permissions.
4. Seven JSON Schemas and generated examples.
5. Eight fixture scenario/mode routes, one showcase live route, and four isolated extension routes.
6. One hundred sixty-seven unit, API, public-language, generated-artifact, and publication tests.
7. Production live-capture, zero-value privacy, source highlighting, and side-panel rendering in a browser harness.
8. The full inherited browser journey when the environment permits localhost navigation.

The focused browser harness executes the production extension scripts without installing the extension. Separate installed-extension evidence uses temporary Playwright Chromium profiles that are deleted after the test. It covers the toolbar, exact-site permission, side panel, source highlight, and Trust view on one dated exact public page, but it does not install Human Mode in an everyday Chrome profile and is not proof that arbitrary websites work.

Public releases also use an index-bound scan, a non-writing generated-artifact check, and a two-commit source/attestation workflow. See [`docs/PUBLICATION.md`](docs/PUBLICATION.md).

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

MIT. Synthetic demo assets are original to this MVP.
