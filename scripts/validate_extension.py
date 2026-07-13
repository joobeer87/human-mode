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
    require("MAX = { headings: 40, textBlocks: 100, elements: 40 }" in content, "One task region must stop at 40 controls")
    for phrase in (
        "main, [role='main']",
        "header, nav, footer",
        "getClientRects().length",
        "rect.width > 0 && rect.height > 0",
        "unnamed_task_controls",
        "ambiguous_task_regions",
        "task_region_too_large",
        "captureTaskRegion",
    ):
        require(phrase in content, f"Task-region gate is missing: {phrase}")
    for forbidden_label_source in ('getAttribute("name")', 'getAttribute("value")', ".checked"):
        require(forbidden_label_source not in content, f"Source labels must not fall back to {forbidden_label_source}")
    require("a[href]" not in content, "Page links must remain outside the live task-control capture")

    panel_html = (EXT / "sidepanel.html").read_text(encoding="utf-8")
    panel_js = (EXT / "sidepanel.js").read_text(encoding="utf-8")
    panel_css = (EXT / "sidepanel.css").read_text(encoding="utf-8")
    for phrase in ("Make my view", "Draft — check page", "Nothing you typed"):
        require(phrase in panel_html, f"Side panel is missing plain-language contract: {phrase}")
    for phrase in ("Draft — check page", "Nothing you typed was read", "No website buttons used"):
        require(phrase in panel_js, f"Side panel script is missing plain-language contract: {phrase}")
    for phrase in ("One part of this page was checked", "other page items were left out"):
        require(phrase in f"{panel_html}\n{panel_js}", f"Side panel is missing the public scope summary: {phrase}")
    for phrase in (
        "more than one possible task",
        "page item has no clear label",
        "too many page items",
        "Nothing was sent.",
    ):
        require(phrase in panel_js, f"Side panel is missing a plain fail-closed explanation: {phrase}")
    for phrase in ("page region", "controls checked", "controls left out", "control with no clear label"):
        require(phrase not in f"{panel_html}\n{panel_js}", f"Side panel exposes technical task-scope wording: {phrase}")
    require("isCountOnlyScope(response.scope)" in panel_js, "Malformed or non-count scope evidence must stop before the API request")
    require("await clearResult()" in panel_js, "A new read must remove stale result and highlight state first")
    for phrase in ("semantic checks", "Semantics verified", "Compile this page", "source-linked"):
        require(phrase.casefold() not in f"{panel_html}\n{panel_js}".casefold(), f"Side panel exposes internal wording: {phrase}")
    require("response.text()" not in panel_js, "Side panel must not expose raw service responses")
    require("width:1px;height:1px" in panel_css, "Hidden mode controls must not create horizontal overflow")

    scope_fixtures = ROOT / "static" / "live_scope"
    required_scope_fixtures = {
        "nav_heavy.html",
        "tied_forms.html",
        "unlabelled_control.html",
        "oversized_region.html",
        "smallest_group.html",
        "role_form.html",
        "option_label_canary.html",
        "deep_source.html",
        "hostile_highlight.html",
        "form_ownership.html",
        "duplicate_id.html",
        "aria_label_region.html",
        "hidden_text_canary.html",
        "heading_limit.html",
    }
    missing_scope_fixtures = sorted(name for name in required_scope_fixtures if not (scope_fixtures / name).is_file())
    require(not missing_scope_fixtures, f"Missing task-region fixtures: {missing_scope_fixtures}")

    for script in ("background.js", "content.js", "sidepanel.js"):
        subprocess.run(["node", "--check", str(EXT / script)], check=True, capture_output=True, text=True)

    print("PASS: MV3 manifest, least-privilege permissions, task-region gate, privacy boundary, assets, and JavaScript syntax")


if __name__ == "__main__":
    main()
