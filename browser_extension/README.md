# Human Mode Live Adapter — Chromium MV3

This extension is the v0.4 read-only bridge between a live website and the Human Mode compiler.

## What it does

1. The user opens the side panel from the browser toolbar.
2. On **Compile this page**, the extension requests access to that page's origin.
3. It injects `content.js` into the active tab and captures visible structure, labels, required state, and choice labels.
4. It sends the redacted snapshot to the local Human Mode API.
5. It renders a source-linked, read-only path and can highlight the exact original element on request.

## What it never does

- Read or transmit form-field values.
- Read cookies, local storage, browsing history, files, or passwords.
- Click, fill, submit, purchase, delete, sign in, or message.
- Infer or disclose a disability.
- claim that the source website is accessible or compliant.

## Install locally

1. Run Human Mode: `python app.py`.
2. Open `chrome://extensions` in a Chromium-based browser.
3. Enable **Developer mode**.
4. Select **Load unpacked** and choose this `browser_extension/` directory.
5. Open an `http` or `https` page and select the Human Mode toolbar action.

The backend defaults to `http://127.0.0.1:8000`. Change it under **Local runtime settings** in the side panel.

## Developer checks

```bash
python scripts/validate_extension.py
python scripts/live_adapter_smoke.py
```

The smoke harness executes the production capture, compile, proof, source-highlight, and side-panel rendering logic without granting real action authority.
