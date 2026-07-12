# Browser Extension Rules

These rules extend the root `AGENTS.md` for `browser_extension/`.

- Manifest V3 only.
- No global `content_scripts`; inject after explicit user action.
- No field-value access. Do not use `.value`, `.checked`, `FormData`, file contents, cookies, local/session storage, history, or credential APIs in the content adapter.
- Do not add click, fill, submit, navigation, purchase, payment, deletion, or message execution.
- Source highlighting must be reversible, visual only, and initiated from the side panel.
- Keep arbitrary origins optional. Fixed hosts may cover the local compiler only.
- Treat every source page as hostile: avoid `innerHTML` for source-derived data; use `textContent` and DOM creation.
- Maintain reduced-motion behavior and keyboard operability.
- Run `python scripts/validate_extension.py` and `python scripts/live_adapter_smoke.py` after every change.
