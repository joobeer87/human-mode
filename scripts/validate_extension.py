from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "browser_extension"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("manifest_version") == 3, "Extension must use Manifest V3")
    require(manifest.get("version") == "0.4.0", "Extension version must match Human Mode v0.4.0")
    require(manifest.get("name") == "Human Mode — Clear Page View", "Extension name must describe the user-facing view")
    require(
        manifest.get("description") == "Make the current page easier to follow. Human Mode reads page labels, never what you typed, and never uses website buttons.",
        "Extension description must state the privacy and action boundary in plain language",
    )
    require("content_scripts" not in manifest, "Content scripts must be injected only after explicit user action")

    permissions = set(manifest.get("permissions", []))
    require(permissions == {"activeTab", "scripting", "sidePanel", "storage"}, f"Unexpected permissions: {permissions}")
    forbidden_permissions = {"tabs", "history", "cookies", "webRequest", "downloads", "clipboardRead", "nativeMessaging"}
    require(not (permissions & forbidden_permissions), "Extension requests a forbidden broad permission")

    optional_hosts = set(manifest.get("optional_host_permissions", []))
    require(optional_hosts == {"http://*/*", "https://*/*"}, "Arbitrary-site access must remain optional")
    fixed_hosts = set(manifest.get("host_permissions", []))
    require(fixed_hosts == {"http://127.0.0.1/*", "http://localhost/*"}, "Fixed host access must be local compiler only")

    required_files = {
        "background.js",
        "content.js",
        "sidepanel.html",
        "sidepanel.css",
        "sidepanel.js",
        "README.md",
        "PRIVACY_MODEL.md",
        "icons/icon16.png",
        "icons/icon32.png",
        "icons/icon48.png",
        "icons/icon128.png",
    }
    missing = sorted(path for path in required_files if not (EXT / path).is_file())
    require(not missing, f"Missing extension assets: {missing}")

    content = (EXT / "content.js").read_text(encoding="utf-8")
    require(".click(" not in content, "Content adapter must not click source elements")
    require(".submit(" not in content and "requestSubmit(" not in content, "Content adapter must not submit forms")
    require("cookies" in content and "local storage" in content, "Privacy boundary must be explicit in capture output")
    require("value:" not in content, "Captured element payload must not contain a value property")
    require("HM_CAPTURE_PAGE" in content and "HM_HIGHLIGHT" in content, "Capture and source-highlight contracts are required")

    panel_html = (EXT / "sidepanel.html").read_text(encoding="utf-8")
    panel_js = (EXT / "sidepanel.js").read_text(encoding="utf-8")
    panel_css = (EXT / "sidepanel.css").read_text(encoding="utf-8")
    for phrase in ("Make my view", "Draft — check page", "Nothing you typed"):
        require(phrase in panel_html, f"Side panel is missing plain-language contract: {phrase}")
    for phrase in ("Draft — check page", "Nothing you typed was read", "No website buttons used"):
        require(phrase in panel_js, f"Side panel script is missing plain-language contract: {phrase}")
    for phrase in ("semantic checks", "Semantics verified", "Compile this page", "source-linked"):
        require(phrase.casefold() not in f"{panel_html}\n{panel_js}".casefold(), f"Side panel exposes internal wording: {phrase}")
    require("response.text()" not in panel_js, "Side panel must not expose raw service responses")
    require("width:1px;height:1px" in panel_css, "Hidden mode controls must not create horizontal overflow")

    for script in ("background.js", "content.js", "sidepanel.js"):
        subprocess.run(["node", "--check", str(EXT / script)], check=True, capture_output=True, text=True)

    print("PASS: MV3 manifest, least-privilege permissions, privacy boundary, assets, and JavaScript syntax")


if __name__ == "__main__":
    main()
