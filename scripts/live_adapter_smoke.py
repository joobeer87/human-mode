from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import Mode

SCREENSHOTS = ROOT / "evidence" / "screenshots"
REPORT = ROOT / "evidence" / "live_adapter_smoke.json"


def browser_path(playwright: Any) -> str:
    configured = os.getenv("CHROMIUM_PATH")
    if configured and Path(configured).exists():
        return configured
    found = shutil.which("chromium") or shutil.which("chromium-browser")
    if found:
        return found
    bundled = Path(playwright.chromium.executable_path)
    if bundled.exists():
        return str(bundled)
    cache = Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright"
    installed = sorted(cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
    if installed:
        return str(installed[0])
    raise RuntimeError("No Chromium executable is available for the serverless browser harness")


def main() -> None:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    html = (ROOT / "static" / "live_application.html").read_text(encoding="utf-8")
    sidepanel_html = (ROOT / "browser_extension" / "sidepanel.html").read_text(encoding="utf-8")
    sidepanel_html = re.sub(r"\s*<link[^>]+sidepanel\.css[^>]*>", "", sidepanel_html)
    sidepanel_html = re.sub(r"\s*<script[^>]+sidepanel\.js[^>]*></script>", "", sidepanel_html)
    css = (ROOT / "browser_extension" / "sidepanel.css").read_text(encoding="utf-8")
    content_js = (ROOT / "browser_extension" / "content.js").read_text(encoding="utf-8")
    panel_js = (ROOT / "browser_extension" / "sidepanel.js").read_text(encoding="utf-8")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=browser_path(playwright),
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 980}, device_scale_factor=1)
        page.on("pageerror", lambda exc: errors.append(f"source-pageerror: {exc}"))
        page.on("console", lambda msg: errors.append(f"source-console-error: {msg.text}") if msg.type == "error" else None)
        page.set_content(html, wait_until="load")
        page.evaluate(
            """
            window.chrome = {
              runtime: { onMessage: { addListener(fn) { window.__hmMessageListener = fn; } } }
            };
            """
        )
        page.add_script_tag(content=content_js)
        snapshot: dict[str, Any] = page.evaluate("window.__HumanModeLiveTest.capturePage()")
        sanitized = page.evaluate(
            "window.__HumanModeLiveTest.sanitizeUrl('https://services.example.test/access-pass?private=must-disappear#document')"
        )
        assert sanitized == "https://services.example.test/access-pass"
        snapshot["url"] = sanitized
        snapshot["origin"] = "https://services.example.test"
        for form in snapshot["forms"]:
            form["action_url"] = "https://services.example.test/synthetic-submit"

        serialized = json.dumps(snapshot)
        assert "A value that must never leave the page" not in serialized
        assert "private@example.invalid" not in serialized
        assert "never-capture-this" not in serialized
        assert "synthetic-secret-token" not in serialized
        assert snapshot["privacy"]["values_transmitted"] is False
        assert snapshot["privacy"]["hidden_controls_omitted"] == 1
        assert snapshot["privacy"]["password_controls_omitted"] == 1
        assert not any(element["input_type"] == "hidden" for element in snapshot["elements"])
        password = next(element for element in snapshot["elements"] if element["input_type"] == "password")
        assert password["value_state"] == "sensitive-omitted"
        assert all("value" not in element for element in snapshot["elements"])

        request = LiveCompileRequest(
            page=LivePageSnapshot.model_validate(snapshot),
            mode=Mode.CLEARSTEP,
            user_goal="Apply for a reduced-fee recreation pass",
            prefer_live_ai=False,
        )
        result = compile_live_page(request)
        assert result.read_only is True
        assert result.verification.passed is True
        assert result.privacy.values_transmitted is False
        assert result.extraction.consequential_actions_detected == 2
        assert all(step.action_id is None for step in result.steps)
        assert "This is a draft based on the page. Check every step against the original website." in result.warnings

        first_selector = result.steps[0].metadata["source_selector"]
        highlight = page.evaluate("selector => window.__HumanModeLiveTest.highlight(selector)", first_selector)
        assert highlight["ok"] is True
        assert page.locator(".human-mode-live-highlight").count() == 1
        page.screenshot(path=str(SCREENSHOTS / "09_live_adapter_source_highlight.png"), full_page=False)

        panel = browser.new_page(viewport={"width": 430, "height": 980}, device_scale_factor=1)
        panel.on("pageerror", lambda exc: errors.append(f"panel-pageerror: {exc}"))
        panel.on("console", lambda msg: errors.append(f"panel-console-error: {msg.text}") if msg.type == "error" else None)
        panel.set_content(sidepanel_html, wait_until="load")
        panel.add_style_tag(content=css)
        panel.evaluate(
            """
            window.chrome = {
              storage: { local: { get: async () => ({}), set: async () => ({}) } },
              tabs: { query: async () => [], sendMessage: async () => ({ok:false, reason:'preview'}) },
              permissions: { contains: async () => false, request: async () => false },
              scripting: { executeScript: async () => [] }
            };
            """
        )
        panel.add_script_tag(content=panel_js)
        panel.evaluate("result => window.HumanModePanel.renderResult(result)", result.model_dump(mode="json"))
        panel.locator("#resultPanel").wait_for(state="visible")
        assert panel.locator("#resultGoal").inner_text() == "Apply for a reduced-fee recreation pass"
        assert panel.locator(".step-card").count() == len(result.steps)
        trust_label = panel.locator("#verifiedPill").text_content()
        assert trust_label == "Draft — check page", f"unexpected live trust label: {trust_label!r}"
        proof = panel.locator("#proofStrip").inner_text()
        assert "Nothing you typed was read" in proof
        assert "No website buttons used" in proof
        assert panel.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        panel.set_viewport_size({"width": 360, "height": 980})
        assert panel.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        panel.set_viewport_size({"width": 430, "height": 980})
        panel.screenshot(path=str(SCREENSHOTS / "10_live_adapter_panel.png"), full_page=True)
        browser.close()

    report = {
        "status": "pass" if not errors else "fail",
        "adapter_version": "0.4.0",
        "harness": "serverless Chromium set_content execution of production content and side-panel scripts",
        "content_capture": "pass",
        "query_and_fragment_redaction": "pass",
        "field_value_capture": "none",
        "sensitive_control_handling": "pass",
        "backend_live_compilation": "pass",
        "semantic_verification": "pass",
        "read_only_authority": "pass",
        "source_highlighting": "pass",
        "sidepanel_rendering": "pass",
        "mv3_unpacked_sideload_runtime": "not_run",
        "mv3_unpacked_sideload_reason": "This focused smoke runs the production scripts in a serverless browser page. HM-041 owns the separate toolbar and installed side-panel journey.",
        "screenshots": ["09_live_adapter_source_highlight.png", "10_live_adapter_panel.png"],
        "errors": errors,
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if errors:
        raise AssertionError("; ".join(errors))
    print("PASS: live capture, zero-value privacy, read-only compilation, source highlight, and side-panel rendering")


if __name__ == "__main__":
    main()
