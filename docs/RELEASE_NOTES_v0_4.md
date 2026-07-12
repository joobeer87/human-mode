# Human Mode v0.4.0 — Live Page Adapter and Codex Handoff

## Delivered

- Installable Chromium Manifest V3 extension.
- Explicit per-origin permission request on user action; no global content script.
- Redacted `LivePageSnapshot` contract.
- Deterministic live-page-to-ActionGraph compiler.
- Seven semantic verification checks for every live compilation.
- Source-linked ClearStep, Focus, Trust, and PicturePath renderings.
- Exact source highlighting on user request.
- Optional GPT-5.6 wording pass with deterministic semantic re-verification.
- Synthetic unknown-page fixture and visual browser evidence.
- Two additional JSON Schemas.
- Seven new unit/API tests, raising the suite from 26 to 33.
- Codex operating contract, setup scripts, parallel task board, prompts, state, and definition of done.

## Security and privacy delta

The extension does not request history, tabs, cookies, webRequest, downloads, clipboard, or native-messaging permissions. Arbitrary origins are optional; local compiler origins are the only fixed hosts.

Field values are never inspected or serialized. Hidden controls are omitted. Password controls are represented only as `sensitive-omitted`. Query strings and fragments are removed before compilation.

## Honest limitation

The current managed Chromium environment enforces `URLBlocklist=*` and `ExtensionInstallBlocklist=*`, so a true unpacked-extension sideload was not possible during this run. Production scripts were executed in a serverless browser harness, the Manifest V3 package was statically validated, and API/compiler behavior was tested. A real unrestricted Chromium smoke is the first Codex P0 task.
