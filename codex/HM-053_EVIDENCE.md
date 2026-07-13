# HM-053 Evidence — One Labelled Live Task Area

## Selected task

`HM-053` only. No schema, permission, backend semantic, generated artifact, or website-action authority changed.

## Behavior proved

- Chooses one labelled native form in visible main content, or the smallest supported labelled group when no native form qualifies.
- Uses native form ownership so associated controls outside a form stay with it and descendants owned by another form do not leak in.
- Leaves out navigation, banners, footers, links, inert or hidden content, and zero-size page items.
- Requires explicit page labels; option text, technical names/IDs, values, checked state, and hidden descendant text cannot become fallback labels.
- Stops before the API on tied task areas, enabled unnamed page items, more than 40 selected controls, an unresolved exact source selector, or malformed scope evidence.
- Keeps integer-only scope counts in the extension. The existing strict `LivePageSnapshot` sent to the API is unchanged.
- Clears an earlier result and extension-owned highlight before a new read. Page-owned classes, attributes, and style IDs are preserved.
- Uses the public summary: **One part of this page was checked**, followed by included and left-out page-item counts.

## Browser-harness cases

The production `content.js` and `sidepanel.js` run in headless Chromium through `scripts/live_adapter_smoke.py`. This is not an installed-extension run; HM-041 retains the separate unpacked-MV3 proof.

Cases include:

- navigation-heavy page and header search;
- hidden, inert, zero-size, password, query, and field-value canaries;
- equal competing forms;
- unlabelled control and option-text/ARIA label canaries;
- 41-control region;
- smallest group and labelled `role=form` fallback;
- deep no-ID source path and unresolved deep context;
- native form ownership;
- duplicate IDs and exact highlight target;
- aria-label-only task goal;
- hidden descendant text;
- 40-heading and 280-character bounds;
- hostile page-owned highlight class, attribute, and style ID;
- successful result to failed read, highlighted result to re-read, and malformed count scope.

## Commands and results

Baseline before edits:

```powershell
.\.codex\setup.ps1
.\.codex\validate_fast.ps1
```

- setup: pass; 96 tests;
- fast baseline: pass; 96 tests, 24 generated artifacts current, 7 schemas, 8 controlled routes, 1 live route, 13 task contracts, 137 indexed blobs.

Task-specific validation:

```powershell
node --check browser_extension/content.js
node --check browser_extension/sidepanel.js
.\.venv\Scripts\python.exe scripts\validate_extension.py
.\.venv\Scripts\python.exe scripts\live_adapter_smoke.py
```

- JavaScript syntax: pass;
- extension contract: pass;
- expanded production-script Chromium harness: pass;
- browser/page/console errors: 0.

Final post-change fast gate: pass; 152 indexed blobs, 24 generated artifacts current, 7 schemas, 8 controlled routes, 1 live route, and all 96 tests. The only warning was the existing Starlette `httpx` deprecation notice.

## Evidence

- Machine-readable result: `evidence/live_adapter_smoke.json`.
- Local ignored source screenshot: `evidence/screenshots/09_live_adapter_source_highlight.png` — the highlighted **Send application** button only.
- Local ignored side-panel screenshot: `evidence/screenshots/10_live_adapter_panel.png` — extension UI only.
- `raw_page_values_retained_in_screenshots=false` is asserted in the machine-readable report. The unsafe earlier full-viewport screenshot was deleted before final validation.

## Remaining limit

This proves deterministic behavior against synthetic adversarial pages in a browser harness. It does not prove correct meaning or arbitrary public-site reliability. HM-046 remains the next task for a low-risk tested public-page sequence with the synthetic page as fallback.

## Rollback

Revert the single HM-053 commit. No schema, data, permission, or generated-artifact migration is required.
