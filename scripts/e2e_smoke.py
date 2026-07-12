from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import httpx
from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "evidence" / "screenshots"
RESULT_PATH = ROOT / "evidence" / "e2e_result.json"


def free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            response = httpx.get(f"{url}/api/health", timeout=1.0)
            if response.status_code == 200:
                return
        except Exception as exc:  # pragma: no cover - only used in the external smoke run
            last_error = exc
        time.sleep(0.2)
    raise RuntimeError(f"Server did not become ready: {last_error}")


def mark(message: str) -> None:
    print(f"[e2e] {message}", flush=True)


def shot(page: Page, name: str) -> None:
    page.evaluate("document.querySelectorAll(\'.toast\').forEach(node => node.remove())")
    page.screenshot(path=str(SCREENSHOTS / name), full_page=False)
    mark(f"captured {name}")


def chromium_path(playwright: Any) -> str | None:
    configured = os.getenv("CHROMIUM_PATH")
    if configured and Path(configured).exists():
        return configured
    bundled = Path(playwright.chromium.executable_path)
    if bundled.exists():
        return str(bundled)
    cache = Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright"
    installed = sorted(cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
    return str(installed[0]) if installed else None


def close_receipt(page: Page) -> None:
    page.locator("#receiptDialog").get_by_role("button", name="Done").click()
    page.locator("#receiptDialog").wait_for(state="hidden")


def run_desktop(page: Page, base_url: str, errors: list[str]) -> dict[str, Any]:
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on("console", lambda msg: errors.append(f"console-error: {msg.text}") if msg.type == "error" else None)
    page.set_default_timeout(15_000)
    page.goto(base_url, wait_until="networkidle")
    page.get_by_text("Human Mode ready", exact=True).wait_for()
    assert "Websites already change to fit different screens" in page.locator("body").inner_text()
    shot(page, "01_original_transit.png")

    # ClearStep: full transit flow, scoped sharing, deterministic guard, and receipt.
    mark("compile ClearStep")
    page.locator("#activateButton").click()
    page.locator('[data-testid="compile-theatre"]').wait_for()
    page.locator('[data-testid="experience-shell"]').wait_for()
    page.wait_for_timeout(1250)  # settled cinematic state, not the arrival blur
    assert page.locator("#verificationBadge").inner_text().strip().endswith("Checked against the demo task")
    assert page.locator(".progress-label").inner_text() == "Step 1 of 5"
    assert page.locator("#evidenceRibbon").is_visible()
    assert "Transit card illustration" in page.locator("#evidenceLabel").inner_text()
    expect(page.frame_locator("#siteFrame").locator("#card-number-help")).to_have_class(re.compile(r"hm-highlight"))
    shot(page, "02_clearstep_active.png")
    # The cinematic entry is proven above; the remainder runs in reduced-motion mode for deterministic CI.
    page.evaluate("document.body.classList.add('reduce-motion')")

    # A mode change updates the presentation while preserving the task.
    page.locator('[data-mode="focus"]').click()
    expect(page.locator("body")).to_have_attribute("data-mode", "focus")
    page.locator('[data-testid="experience-shell"][data-mode="focus"]').wait_for()
    page.locator('[data-mode="clearstep"]').click()
    expect(page.locator("body")).to_have_attribute("data-mode", "clearstep")
    page.locator('[data-testid="experience-shell"][data-mode="clearstep"]').wait_for()

    page.locator("#stepInput").fill("0482917356")
    expect(page.frame_locator("#siteFrame").locator("#cardNumber")).to_have_value("0482917356")
    page.locator("#nextStepButton").click()
    page.locator('[data-choice-id="eligibility_letter"]').click()
    expect(page.frame_locator("#siteFrame").locator("#category")).to_have_value("Approved functional eligibility assessment")
    page.locator("#nextStepButton").click()
    page.locator("#askSupportButton").click()
    page.locator("#supportConsent").check()
    page.locator("#sendSupportButton").click()
    page.locator("#supportDialog").wait_for(state="hidden")
    page.locator("#nextStepButton").click()
    page.locator("#nextStepButton").click()  # phone is intentionally omitted
    assert page.locator(".progress-label").inner_text() == "Step 5 of 5"
    page.locator("#nextStepButton").click()
    page.locator("#guardDialog").wait_for()
    assert "Left blank" in page.locator("#guardSummary").inner_text()
    page.locator("#guardReviewCheck").check()
    page.locator("#guardAcknowledgeCheck").check()
    page.locator("#confirmActionButton").click()
    page.locator("#receiptDialog").wait_for()
    receipt_text = page.locator("#receiptContent").inner_text()
    assert "No real information was sent" in receipt_text
    assert "Technical record check" in receipt_text
    close_receipt(page)
    mark("ClearStep journey complete")

    # The graph must remain aligned with the current scenario.
    page.locator('[data-view="graph"]').click()
    page.locator(".graph-lanes").wait_for()
    assert "Renew a reduced-fare transit card" in page.locator("#graphInspector").inner_text()

    # PicturePath: child can choose and request; purchase remains unavailable.
    mark("compile PicturePath")
    page.locator('[data-scenario="toy"]').click()
    page.locator('[data-view="journey"]').click()
    page.locator("#activateButton").click()
    page.locator('[data-testid="experience-shell"]').wait_for()
    assert page.locator(".progress-label").inner_text() == "Step 1 of 5"
    page.locator('[data-choice-id="space"]').click()
    page.locator("#nextStepButton").click()
    page.locator('[data-product-id="moon_rocket"]').click()
    expect(page.frame_locator("#siteFrame").locator("#moon_rocket")).to_have_class(re.compile(r"hm-highlight"))
    shot(page, "03_picturepath_product.png")
    mark("advance PicturePath to review")
    page.wait_for_timeout(850)
    page.locator("#nextStepButton").click()
    expect(page.locator(".progress-label")).to_have_text("Step 3 of 5")
    page.wait_for_timeout(850)
    page.locator("#nextStepButton").click()
    expect(page.locator(".progress-label")).to_have_text("Step 4 of 5")
    page.wait_for_timeout(850)
    page.locator("#nextStepButton").click()
    expect(page.locator(".progress-label")).to_have_text("Step 5 of 5")
    current_review = page.locator(".step-card .review-list")
    assert "Can this page buy it?" in current_review.inner_text()
    assert "No" in current_review.inner_text()
    page.locator("#nextStepButton").click()
    page.locator("#guardReviewCheck").check()
    page.locator("#guardAcknowledgeCheck").check()
    page.locator("#confirmActionButton").click()
    page.locator("#parentDialog").wait_for()
    mark("parent review open")
    assert "No purchase occurred" in page.locator("#parentDialog").inner_text()
    shot(page, "04_parent_review.png")
    page.locator("#parentApproveButton").click()
    page.locator("#receiptDialog").wait_for()
    assert "No real order or payment happened" in page.locator("#receiptContent").inner_text()
    close_receipt(page)
    mark("PicturePath journey complete")

    page.locator('[data-view="studio"]').click()
    page.locator(".kpi-grid").wait_for()
    assert "Example data" in page.locator("#studioContent").inner_text()
    assert "Website task guide" in page.locator("#studioView").inner_text()
    shot(page, "05_website_studio.png")
    mark("Studio validated")

    page.locator('[data-view="graph"]').click()
    page.locator(".graph-lanes").wait_for()
    graph_text = page.locator("#graphInspector").inner_text()
    assert "Find a space toy and ask Dad" in graph_text
    assert "Transit card" not in graph_text
    shot(page, "06_action_graph.png")
    mark("Action Map validated")

    # The built-in Demo Director exposes a deterministic 90-second showcase.
    page.locator("#showcaseButton").click()
    page.locator("#demoDirector").wait_for()
    assert page.locator("#directorScene").inner_text() == "01 / 12"
    assert page.evaluate("window.HumanModeDemo.duration") == 90
    page.locator("#directorPause").click()
    shot(page, "07_demo_director.png")
    page.locator("#directorClose").click()
    mark("Demo Director validated")
    page.locator("#demoDirector").wait_for(state="hidden")

    return {
        "desktop_clearstep": "pass",
        "desktop_picturepath": "pass",
        "scoped_support": "pass",
        "deterministic_guard": "pass",
        "receipt": "pass",
        "source_field_sync": "pass",
        "studio": "pass",
        "graph_scenario_alignment": "pass",
        "compile_theatre": "pass",
        "progressive_source_evidence": "pass",
        "mode_recompile": "pass",
        "demo_director_90s": "pass",
    }


def run_mobile(context: Any, base_url: str, errors: list[str]) -> dict[str, Any]:
    mark("mobile journey")
    page = context.new_page()
    page.set_default_timeout(15_000)
    page.on("pageerror", lambda exc: errors.append(f"mobile-pageerror: {exc}"))
    page.goto(base_url, wait_until="networkidle")
    page.evaluate("document.body.classList.add('reduce-motion')")
    page.locator("#activateButton").click()
    page.locator('[data-testid="experience-shell"]').wait_for()
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    adaptive_y = page.locator(".adaptive-panel").bounding_box()["y"]
    source_y = page.locator(".site-panel").bounding_box()["y"]
    assert overflow <= 1, f"mobile horizontal overflow: {overflow}px"
    assert adaptive_y < source_y, "adaptive task should appear before the source site on mobile"
    page.evaluate("document.querySelectorAll(\'.toast\').forEach(node => node.remove())")
    page.screenshot(path=str(SCREENSHOTS / "08_mobile_clearstep.png"), full_page=False)
    page.close()
    return {"mobile_overflow_px": overflow, "adaptive_first": True }


def main() -> None:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    for old in SCREENSHOTS.glob("*.png"):
        old.unlink()

    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({"HOST": "127.0.0.1", "PORT": str(port), "PYTHONPATH": str(ROOT)})
    server_log = (ROOT / "evidence" / "server.log").open("w", encoding="utf-8")
    server = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env, stdout=server_log, stderr=subprocess.STDOUT)
    errors: list[str] = []
    result: dict[str, Any] = {"status": "fail", "base_url": base_url}
    try:
        wait_for_server(base_url)
        with sync_playwright() as playwright:
            executable = chromium_path(playwright)
            launch_options = {
                "headless": True,
                "args": ["--no-sandbox", "--disable-dev-shm-usage"],
            }
            if executable:
                launch_options["executable_path"] = executable
            browser = playwright.chromium.launch(**launch_options)
            desktop = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            desktop_page = desktop.new_page()
            checks = run_desktop(desktop_page, base_url, errors)
            desktop.close()
            mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True)
            checks["mobile"] = run_mobile(mobile, base_url, errors)
            mobile.close()
            browser.close()
        if errors:
            raise AssertionError("Browser errors: " + " | ".join(errors))
        result.update({"status": "pass", "checks": checks, "screenshots": sorted(path.name for path in SCREENSHOTS.glob("*.png")), "browser_errors": errors})
    except Exception as exc:
        result.update({"error": f"{type(exc).__name__}: {exc}", "browser_errors": errors})
        raise
    finally:
        RESULT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
        server_log.close()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
