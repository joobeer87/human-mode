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


def install_speech_stub(page: Page) -> None:
    page.add_init_script(
        """
        (() => {
          let timer = null;
          let active = null;
          const listeners = new Set();
          const voices = [
            { name: "Test US voice", lang: "en-US", default: true, voiceURI: "test-us" },
            { name: "Test Canadian voice", lang: "en-CA", default: false, voiceURI: "test-ca" },
            { name: "Test French voice", lang: "fr-CA", default: false, voiceURI: "test-fr" },
          ];
          globalThis.__humanModeSpeechTest = {
            spoken: [], started: [], completed: [], cancelled: [], cancelCount: 0,
            durationMs: 70, voices, selectedVoices: [],
            setVoices(nextVoices, announce = true) {
              voices.splice(0, voices.length, ...nextVoices);
              if (announce) listeners.forEach(listener => listener());
            },
          };
          class TestUtterance {
            constructor(text) {
              this.text = text; this.lang = ""; this.rate = 1; this.voice = null;
              this.onend = null; this.onerror = null;
            }
          }
          Object.defineProperty(globalThis, "SpeechSynthesisUtterance", { configurable: true, value: TestUtterance });
          Object.defineProperty(globalThis, "speechSynthesis", { configurable: true, value: {
            getVoices() { return [...voices]; },
            addEventListener(type, listener) { if (type === "voiceschanged") listeners.add(listener); },
            removeEventListener(type, listener) { if (type === "voiceschanged") listeners.delete(listener); },
            cancel() {
              globalThis.__humanModeSpeechTest.cancelCount += 1;
              if (timer !== null) clearTimeout(timer);
              if (active) globalThis.__humanModeSpeechTest.cancelled.push(active.text);
              timer = null;
              active = null;
            },
            speak(utterance) {
              globalThis.__humanModeSpeechTest.spoken.push(utterance.text);
              globalThis.__humanModeSpeechTest.started.push(utterance.text);
              globalThis.__humanModeSpeechTest.selectedVoices.push({
                name: utterance.voice?.name || null,
                lang: utterance.lang,
              });
              active = utterance;
              timer = setTimeout(() => {
                timer = null;
                if (active !== utterance) return;
                active = null;
                globalThis.__humanModeSpeechTest.completed.push(utterance.text);
                utterance.onend?.();
              }, globalThis.__humanModeSpeechTest.durationMs);
            },
          }});
        })();
        """
    )


def assert_public_text_sizes(page: Page) -> dict[str, float]:
    selectors = (
        ".nav-button",
        ".mode-button small",
        ".step-heading p",
        ".evidence-copy strong",
        ".validation-strip button",
        ".source-button",
        ".toast",
        ".graph-node strong",
        ".graph-node small",
        ".inspector-section p",
        ".studio-card>p",
        ".platform-principles p",
        ".platform-comparison p",
        ".comparison-label",
        ".mode-roadmap small",
    )
    sizes: dict[str, float] = {}
    for selector in selectors:
        if page.locator(selector).count() == 0:
            continue
        size = float(page.locator(selector).first.evaluate("node => parseFloat(getComputedStyle(node).fontSize)"))
        assert size >= 12, f"public text is too small: {selector} = {size}px"
        sizes[selector] = size
    frame = page.frame_locator("#siteFrame")
    for selector in (".hm-demo-banner", ".field-hint", "#submit-section>label", ".fine-print", ".side-link"):
        if frame.locator(selector).count() == 0:
            continue
        size = float(frame.locator(selector).first.evaluate("node => parseFloat(getComputedStyle(node).fontSize)"))
        assert size >= 12, f"sample website text is too small: {selector} = {size}px"
        sizes[f"sample:{selector}"] = size
    return sizes


def run_desktop(page: Page, base_url: str, errors: list[str]) -> dict[str, Any]:
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on("console", lambda msg: errors.append(f"console-error: {msg.text}") if msg.type == "error" else None)
    page.set_default_timeout(15_000)
    install_speech_stub(page)
    page.goto(base_url, wait_until="networkidle")
    page.get_by_text("Demo ready", exact=True).wait_for()
    assert "Websites already change to fit different screens" in page.locator("body").inner_text()
    assert "Use AI wording" not in page.locator("body").inner_text()
    assert "Built-in wording" not in page.locator("body").inner_text()
    assert page.locator("#controlBar").is_visible()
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
    assert page.evaluate("window.HumanModeSpeech.chunks('One. Two.').length") == 1
    toy_instruction = "What kind of toy? Choose space or science. Both choices follow your grown-up's rules."
    assert page.evaluate("text => window.HumanModeSpeech.chunks(text)", toy_instruction) == [toy_instruction]
    direct_start = page.evaluate("__humanModeSpeechTest.completed.length")
    assert page.evaluate("text => window.HumanModeSpeech.speak(text)", toy_instruction) is True
    page.wait_for_function("start => __humanModeSpeechTest.completed.length > start", arg=direct_start)
    assert page.evaluate("__humanModeSpeechTest.completed.at(-1)") == toy_instruction
    assert page.evaluate("__humanModeSpeechTest.selectedVoices.at(-1).lang") == "en-CA"
    assert page.evaluate(
        """() => window.HumanModeSpeech.chooseVoice([
          { name: 'French default', lang: 'fr-CA', default: true },
          { name: 'English fallback', lang: 'en-US', default: false },
        ], 'en-CA').lang"""
    ) == "en-US"

    delayed_start = page.evaluate("__humanModeSpeechTest.completed.length")
    page.evaluate(
        """() => {
          __humanModeSpeechTest.setVoices([], false);
          window.setTimeout(() => __humanModeSpeechTest.setVoices([
            { name: 'Delayed English voice', lang: 'en-US', default: true, voiceURI: 'delayed-us' },
          ]), 45);
          window.HumanModeSpeech.speak('The delayed voice list is ready.');
        }"""
    )
    page.wait_for_function("start => __humanModeSpeechTest.completed.length > start", arg=delayed_start)
    assert page.evaluate("__humanModeSpeechTest.selectedVoices.at(-1).name") == "Delayed English voice"
    page.evaluate(
        """__humanModeSpeechTest.setVoices([
          { name: 'Test US voice', lang: 'en-US', default: true, voiceURI: 'test-us' },
          { name: 'Test Canadian voice', lang: 'en-CA', default: false, voiceURI: 'test-ca' },
        ])"""
    )

    speech_start = page.evaluate("__humanModeSpeechTest.completed.length")
    page.locator("#speakStepButton").click()
    expect(page.locator("#speakStepButton")).to_have_text("Stop")
    page.wait_for_function("start => __humanModeSpeechTest.completed.length > start", arg=speech_start)
    page.wait_for_function("() => document.querySelector('#speakStepButton')?.textContent === 'Read'")
    spoken_step = " ".join(page.evaluate("start => __humanModeSpeechTest.completed.slice(start)", speech_start))
    assert "Find your card number." in spoken_step
    assert "Look at the front of your transit card." in spoken_step
    assert "Example: 4820017742." in spoken_step
    cancel_before = page.evaluate("__humanModeSpeechTest.cancelCount")
    page.locator("#speakStepButton").click()
    expect(page.locator("#speakStepButton")).to_have_text("Stop")
    page.locator("#speakStepButton").click()
    expect(page.locator("#speakStepButton")).to_have_text("Read")
    assert page.evaluate("__humanModeSpeechTest.cancelCount") == cancel_before + 1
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
    assert page.locator("#supportContact").input_value() == "Trusted person"
    assert "does not contact anyone" in page.locator("#supportDialog").inner_text()
    page.locator("#sendSupportButton").click()
    expect(page.locator(".toast").last).to_contain_text("Check the box to create this local preview")
    assert page.locator("#supportDialog").is_visible()
    page.locator("#supportConsent").check()
    page.locator("#sendSupportButton").click()
    page.locator("#supportDialog").wait_for(state="hidden")
    expect(page.locator(".toast").last).to_contain_text("No message was delivered")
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
    assert "Demo record code" in receipt_text
    assert "information the real task would send" in receipt_text.casefold()
    copied_record = page.evaluate("window.HumanModeDemo.recordText()")
    assert "This demo did not contact anyone" in copied_record
    assert "Information the real task would send" in copied_record
    for internal_name in ("request_sent", "simulated_submitted", "share_id", "supporter_shares", "action.submit_application"):
        assert internal_name not in copied_record
    close_receipt(page)
    mark("ClearStep journey complete")

    # The graph must remain aligned with the current scenario.
    page.locator('[data-view="graph"]').click()
    page.locator(".graph-lanes").wait_for()
    assert page.locator("#controlBar").is_hidden()
    assert "Renew a reduced-fare transit card" in page.locator("#graphInspector").inner_text()
    assert "information the real task would send" in page.locator("#graphInspector").inner_text().casefold()

    # PicturePath: adult setup, a separate child preview, and same-device grown-up review.
    mark("compile PicturePath")
    page.locator('.scenario-button[data-scenario="toy"]').click()
    page.locator('[data-view="journey"]').click()
    assert page.locator("#controlBar").is_visible()
    page.locator("#activateButton").click()
    page.locator("#picturePathSetupDialog").wait_for()
    setup_text = page.locator("#picturePathSetupDialog").inner_text()
    assert "still needs testing with children" in setup_text
    assert "same-device" in setup_text.lower()
    assert "cannot contact anyone or buy anything" in setup_text
    page.locator("#startPicturePathButton").click()
    page.locator('[data-testid="experience-shell"]').wait_for()
    expect(page.locator("body")).to_have_class(re.compile(r"is-child-session"))
    assert page.locator(".progress-label").inner_text() == "Step 1 of 3"
    assert page.locator(".child-product-choice").count() == 3
    assert page.locator(".hear-product-button").count() == 3
    assert page.locator(".app-header").is_hidden()
    assert page.locator(".browser-bar").is_hidden()
    assert page.locator("#controlBar").is_hidden()
    assert page.locator(".site-panel").is_hidden()
    assert page.locator("#inspectGraphButton").count() == 0
    assert page.locator("#adaptiveContent .source-button").count() == 0
    child_text = page.locator("#adaptiveContent").inner_text()
    assert "Ask only — this cannot buy." in child_text
    for forbidden in ("payment", "address", "account", "analytics", "AI wording", "task graph"):
        assert forbidden.lower() not in child_text.lower()
    speech_start = page.evaluate("__humanModeSpeechTest.spoken.length")
    page.locator('[data-hear-product="moon_rocket"]').click()
    page.wait_for_function("start => __humanModeSpeechTest.spoken.length > start", arg=speech_start)
    page.wait_for_function("() => document.querySelector('[data-hear-product=\"moon_rocket\"]')?.textContent.includes('Hear it')")
    spoken_product = " ".join(page.evaluate("start => __humanModeSpeechTest.spoken.slice(start)", speech_start))
    assert "Moon Rocket Set" in spoken_product
    assert "Build a rocket and launch a foam capsule" in spoken_product
    page.locator('[data-product-id="moon_rocket"]').click()
    shot(page, "03_picturepath_product.png")
    mark("advance PicturePath to review")
    page.locator("#nextStepButton").click()
    expect(page.locator(".progress-label")).to_have_text("Step 2 of 3")
    assert "Ask only" in page.locator(".step-card").inner_text()
    page.locator("#nextStepButton").click()
    expect(page.locator(".progress-label")).to_have_text("Step 3 of 3")
    page.locator("#nextStepButton").click()
    page.locator("#childRequestDialog").wait_for()
    assert "Ask your grown-up about this toy?" in page.locator("#childRequestDialog").inner_text()
    page.locator("#childRequestConfirmButton").click()
    page.locator("#parentDialog").wait_for()
    mark("parent review open")
    parent_text = page.locator("#parentDialog").inner_text()
    assert "same device" in parent_text.lower()
    assert "Nothing was sent or bought" in parent_text
    assert "Science or space toys" in parent_text
    shot(page, "04_parent_review.png")
    page.locator("#parentApproveButton").click()
    page.locator("#receiptDialog").wait_for()
    assert "No real request, order, or payment happened" in page.locator("#receiptContent").inner_text()
    close_receipt(page)
    page.locator('.scenario-button[data-scenario="toy"]').click()
    page.locator("#activateButton").click()
    page.locator("#picturePathRules").select_option("science")
    page.locator("#startPicturePathButton").click()
    page.locator('[data-testid="experience-shell"]').wait_for()
    assert page.locator(".child-product-choice").count() == 2
    page.locator("#leaveChildPreviewButton").click()
    expect(page.locator("body")).not_to_have_class(re.compile(r"is-child-session"))
    mark("PicturePath journey complete")

    page.locator('[data-view="studio"]').click()
    page.locator(".kpi-grid").wait_for()
    assert page.locator("#controlBar").is_hidden()
    assert "Made-up example" in page.locator("#studioContent").inner_text()
    studio_text = page.locator("#studioContent").inner_text()
    assert "No activity was used to make these totals" in studio_text
    assert "not delivered to a real website or outside service" in studio_text
    assert "Task guide for Human Mode" in page.locator("#studioView").inner_text()
    page.locator("#studioView details summary").click()
    guide_text = page.locator(".task-guide").inner_text()
    assert "You must provide" in guide_text
    assert "Toy kind" in guide_text
    assert "Chosen toy" in guide_text
    assert "You can skip" in guide_text
    assert "A grown-up reviews the choice on this device" in guide_text
    for raw_name in ("$schema", "required_fields", "consequential_actions"):
        assert raw_name not in guide_text
    shot(page, "05_website_studio.png")
    mark("Studio validated")

    page.locator('[data-view="graph"]').click()
    page.locator(".graph-lanes").wait_for()
    assert page.locator("#controlBar").is_hidden()
    graph_text = page.locator("#graphInspector").inner_text()
    assert "Choose a toy and ask your grown-up" in graph_text
    assert "Transit card" not in graph_text
    shot(page, "06_action_graph.png")
    mark("Action Map validated")

    page.locator('[data-view="about"]').click()
    assert page.locator("#controlBar").is_hidden()
    assert "What you came to do stays the same" in page.locator("#aboutView").inner_text()
    page.locator("#extensionSetupButton").click()
    page.locator("#extensionSetupDialog").wait_for()
    setup_text = page.locator("#extensionSetupDialog").inner_text()
    assert "Opening this demo does not install the browser extension" in setup_text
    assert "chrome://extensions" in setup_text
    assert "Developer mode" in setup_text
    assert "Load unpacked" in setup_text
    assert "browser_extension" in setup_text
    assert "pin Human Mode" in setup_text
    assert "allow only that website" in setup_text
    assert page.locator("#extensionSetupDialog a").get_attribute("href") == "https://www.bankofcanada.ca/rates/exchange/currency-converter/"
    page.locator("#extensionSetupDialog").get_by_role("button", name="Done").click()
    page.locator("#extensionSetupDialog").wait_for(state="hidden")

    # The visual timing is a 90-second minimum; narration is allowed to finish instead of being cut off.
    page.goto(f"{base_url}?demoSpeed=0.05", wait_until="networkidle")
    page.get_by_text("Demo ready", exact=True).wait_for()
    page.evaluate("__humanModeSpeechTest.durationMs = 500")
    narration_start = page.evaluate("__humanModeSpeechTest.completed.length")
    cancel_start = page.evaluate("__humanModeSpeechTest.cancelCount")
    page.locator("#showcaseButton").click()
    page.locator("#demoDirector").wait_for()
    assert page.locator("#directorScene").inner_text() == "01 / 12"
    assert page.evaluate("window.HumanModeDemo.duration") == 90
    assert "About 90 seconds" in page.locator("#showcaseButton").inner_text()
    page.wait_for_function(
        "start => __humanModeSpeechTest.completed.length >= start + 12",
        arg=narration_start,
        timeout=25_000,
    )
    page.locator("#demoDirector").wait_for(state="hidden")
    completed_scenes = page.evaluate("start => __humanModeSpeechTest.completed.slice(start)", narration_start)
    assert len(completed_scenes) == 12
    assert completed_scenes[0].startswith("Many websites are hard to follow.")
    assert page.evaluate("__humanModeSpeechTest.cancelCount") == cancel_start

    # Mute, pause, navigation, and close remain explicit user interruptions.
    page.evaluate("__humanModeSpeechTest.durationMs = 650")
    page.locator("#showcaseButton").click()
    page.locator("#demoDirector").wait_for()
    page.wait_for_function("() => __humanModeSpeechTest.started.length > __humanModeSpeechTest.completed.length")
    expect(page.locator("#directorMute")).to_have_attribute("aria-pressed", "false")
    page.locator("#directorMute").click()
    expect(page.locator("#directorMute")).to_have_attribute("aria-pressed", "true")
    page.locator("#directorMute").click()
    expect(page.locator("#directorMute")).to_have_attribute("aria-pressed", "false")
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
        "demo_director_about_90s": "pass",
        "full_step_speech_completion": "pass",
        "narration_auto_cancel_count": 0,
        "narrated_demo_controls": "pass",
        "route_specific_view_controls": "pass",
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


def run_zoom_reflow(context: Any, base_url: str, label: str, errors: list[str]) -> dict[str, Any]:
    page = context.new_page()
    page.set_default_timeout(15_000)
    page.on("pageerror", lambda exc: errors.append(f"{label}-pageerror: {exc}"))
    page.goto(base_url, wait_until="networkidle")
    expect(page.locator("#serverStatus")).to_have_text("Demo ready")
    page.evaluate("document.body.classList.add('reduce-motion')")
    page.locator("#activateButton").click()
    page.locator('[data-testid="experience-shell"]').wait_for()
    sizes = assert_public_text_sizes(page)
    journey_overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert journey_overflow <= 1, f"{label} journey horizontal overflow: {journey_overflow}px"
    activate_box = page.locator("#activateButton").bounding_box()
    viewport_width = page.viewport_size["width"]
    assert activate_box and activate_box["x"] >= -1 and activate_box["x"] + activate_box["width"] <= viewport_width + 1
    page.locator('[data-view="graph"]').click()
    page.locator(".graph-lanes").wait_for()
    sizes.update(assert_public_text_sizes(page))
    assert page.locator("#controlBar").is_hidden()
    graph_overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert graph_overflow <= 1, f"{label} task-details horizontal overflow: {graph_overflow}px"
    page.locator('[data-view="studio"]').click()
    page.locator(".studio-grid").wait_for()
    sizes.update(assert_public_text_sizes(page))
    page.locator('[data-view="about"]').click()
    page.locator(".platform-principles").wait_for()
    sizes.update(assert_public_text_sizes(page))
    about_overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert about_overflow <= 1, f"{label} about horizontal overflow: {about_overflow}px"
    assert page.locator(".mode-roadmap>div").count() == 8
    page.locator(".mode-roadmap>div").last.scroll_into_view_if_needed()
    assert page.locator(".mode-roadmap>div").last.is_visible()
    shot(page, f"09_{label}_reflow.png" if label == "zoom_125" else f"10_{label}_reflow.png")
    page.close()
    return {
        "journey_overflow_px": journey_overflow,
        "task_details_overflow_px": graph_overflow,
        "about_overflow_px": about_overflow,
        "minimum_public_text_px": min(sizes.values()),
    }


def run_desktop_density(context: Any, base_url: str, label: str, errors: list[str]) -> dict[str, Any]:
    page = context.new_page()
    page.set_default_timeout(15_000)
    page.on("pageerror", lambda exc: errors.append(f"{label}-pageerror: {exc}"))
    page.goto(base_url, wait_until="networkidle")
    expect(page.locator("#serverStatus")).to_have_text("Demo ready")
    page.evaluate("document.body.classList.add('reduce-motion')")
    viewport = page.viewport_size
    assert viewport

    journey_width_overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    journey_height_overflow = page.evaluate("document.documentElement.scrollHeight - window.innerHeight")
    activate_box = page.locator("#activateButton").bounding_box()
    assert journey_width_overflow <= 1, f"{label} journey horizontal overflow: {journey_width_overflow}px"
    assert journey_height_overflow <= 1, f"{label} journey vertical overflow: {journey_height_overflow}px"
    assert activate_box and activate_box["y"] >= 0 and activate_box["y"] + activate_box["height"] <= viewport["height"] + 1

    page.locator('[data-view="about"]').click()
    page.locator(".platform-principles").wait_for()
    sizes = assert_public_text_sizes(page)
    about_width_overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    about_height = page.evaluate("document.documentElement.scrollHeight")
    principles_bottom = page.locator(".platform-principles").evaluate("node => node.getBoundingClientRect().bottom")
    maximum_about_height = viewport["height"] * (1.75 if viewport["height"] <= 800 else 1.30)
    assert about_width_overflow <= 1, f"{label} about horizontal overflow: {about_width_overflow}px"
    assert principles_bottom <= viewport["height"] + 1, f"{label} principles below first viewport: {principles_bottom}px"
    assert about_height <= maximum_about_height + 1, f"{label} about too tall: {about_height}px > {maximum_about_height}px"
    shot(page, f"11_{label}_about.png" if label == "desktop_1366x768" else f"12_{label}_about.png")
    page.close()
    return {
        "journey_horizontal_overflow_px": journey_width_overflow,
        "journey_vertical_overflow_px": journey_height_overflow,
        "about_horizontal_overflow_px": about_width_overflow,
        "about_height_px": about_height,
        "about_maximum_height_px": maximum_about_height,
        "principles_bottom_px": principles_bottom,
        "minimum_public_text_px": min(sizes.values()),
    }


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
            zoom_125 = browser.new_context(viewport={"width": 1152, "height": 800}, device_scale_factor=1)
            checks["zoom_125_reflow"] = run_zoom_reflow(zoom_125, base_url, "zoom_125", errors)
            zoom_125.close()
            zoom_200 = browser.new_context(viewport={"width": 720, "height": 900}, device_scale_factor=1)
            checks["zoom_200_reflow"] = run_zoom_reflow(zoom_200, base_url, "zoom_200", errors)
            zoom_200.close()
            desktop_1366 = browser.new_context(viewport={"width": 1366, "height": 768}, device_scale_factor=1)
            checks["desktop_1366x768_density"] = run_desktop_density(desktop_1366, base_url, "desktop_1366x768", errors)
            desktop_1366.close()
            desktop_1920 = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
            checks["desktop_1920x1080_density"] = run_desktop_density(desktop_1920, base_url, "desktop_1920x1080", errors)
            desktop_1920.close()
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
