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

    for script in ("background.js", "content.js", "sidepanel.js"):
        subprocess.run(["node", "--check", str(EXT / script)], check=True, capture_output=True, text=True)

    print("PASS: MV3 manifest, least-privilege permissions, privacy boundary, assets, and JavaScript syntax")


if __name__ == "__main__":
    main()
