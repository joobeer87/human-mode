from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from human_mode.api import app
from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import Mode

SCREENSHOTS = ROOT / "evidence" / "screenshots"
REPORT = ROOT / "evidence" / "live_adapter_smoke.json"
SCOPE_FIXTURES = ROOT / "static" / "live_scope"
ADVERSARIAL_CANARIES = (
    "OUTSIDE_SCOPE_CANARY",
    "SHADOW_VALUE_CANARY",
    "HIDDEN_TYPE_CANARY",
    "DISPLAY_NONE_CANARY",
    "VISIBILITY_HIDDEN_CANARY",
    "OPACITY_ZERO_CANARY",
    "ZERO_SIZE_CANARY",
    "RADIO_VALUE_CANARY",
    "RADIO_CHECKED_CANARY",
    "CHECKBOX_VALUE_CANARY",
    "CHECKBOX_CHECKED_CANARY",
    "RADIO_NAME_ONE_CANARY",
    "RADIO_NAME_TWO_CANARY",
    "RADIO_MULTI_VALUE_CANARY",
    "RADIO_MULTI_CHECKED_CANARY",
    "COMPOSITE_TEXT_VALUE_CANARY",
    "COMPOSITE_RADIO_NAME_CANARY",
    "COMPOSITE_RADIO_VALUE_CANARY",
    "COMPOSITE_RADIO_CHECKED_CANARY",
    "LONG_RADIO_NAME_ONE_CANARY",
    "LONG_RADIO_NAME_TWO_CANARY",
    "LONG_RADIO_VALUE_ONE_CANARY",
    "LONG_RADIO_VALUE_TWO_CANARY",
    "RADIO_WHITESPACE_NAME_CANARY",
    "WHITESPACE_RADIO_VALUE_ONE_CANARY",
    "WHITESPACE_RADIO_VALUE_TWO_CANARY",
    "EXTERNAL_RADIO_NAME_CANARY",
    "EXTERNAL_RADIO_VALUE_ONE_CANARY",
    "EXTERNAL_RADIO_VALUE_TWO_CANARY",
    "EXTERNAL_RADIO_VALUE_OUTSIDE_CANARY",
    "FORM_OVERRIDE_RADIO_NAME_CANARY",
    "FORM_OVERRIDE_RADIO_VALUE_ONE_CANARY",
    "FORM_OVERRIDE_RADIO_VALUE_TWO_CANARY",
    "FORM_OVERRIDE_TEXT_VALUE_CANARY",
    "SERVER_ERROR_PAGE_TEXT_CANARY",
)
BROWSER_ERROR_CATEGORIES = (
    "source_console",
    "source_page",
    "fixture_console",
    "fixture_page",
    "panel_console",
    "panel_page",
    "panel_flow_console",
    "panel_flow_page",
)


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


def record_browser_error(counts: dict[str, int], category: str) -> None:
    counts[category] += 1


def watch_browser_errors(page: Any, counts: dict[str, int], category: str) -> None:
    page.on("pageerror", lambda _error: record_browser_error(counts, f"{category}_page"))
    page.on(
        "console",
        lambda message: record_browser_error(counts, f"{category}_console") if message.type == "error" else None,
    )


def assert_canaries_absent(canaries: tuple[str, ...], *surfaces: object) -> None:
    for surface in surfaces:
        serialized = surface if isinstance(surface, str) else json.dumps(surface, ensure_ascii=False, sort_keys=True)
        for canary in canaries:
            assert canary not in serialized


def assert_canaries_absent_from_files(canaries: tuple[str, ...], paths: tuple[Path, ...]) -> None:
    for path in paths:
        payload = path.read_bytes()
        for canary in canaries:
            assert canary.encode("utf-8") not in payload


def assert_read_only_source_linked(result: dict[str, Any]) -> None:
    assert result["read_only"] is True
    assert result["verification"]["passed"] is True
    assert result["steps"]
    for step in result["steps"]:
        assert step["action_id"] is None
        assert step["metadata"]["read_only"] is True
        assert step["source_node_ids"]
        assert step["source_refs"]
        assert step["metadata"]["source_selector"] == step["source_refs"][0]["locator"]


def capture_identity(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        "page_id": snapshot["page_id"],
        "elements": [
            (element["element_id"], element["selector"])
            for element in snapshot["elements"]
        ],
        "control_groups": [
            (
                group["group_id"],
                group["kind"],
                group["label"],
                group["selector"],
                tuple(group["member_element_ids"]),
                group["required"],
            )
            for group in snapshot["control_groups"]
        ],
    }


def compile_fixture_through_api(client: TestClient, snapshot: dict[str, Any], goal: str) -> dict[str, Any]:
    response = client.post(
        "/api/live/compile",
        json={"page": snapshot, "mode": "clearstep", "user_goal": goal, "prefer_live_ai": False},
    )
    assert response.status_code == 200
    assert_canaries_absent(ADVERSARIAL_CANARIES, response.text)
    result = response.json()
    assert_read_only_source_linked(result)
    assert_canaries_absent(ADVERSARIAL_CANARIES, result)
    return result


def open_capture_fixture(browser: Any, path: Path, content_js: str, browser_errors: dict[str, int]) -> Any:
    page = browser.new_page(viewport={"width": 1000, "height": 800}, device_scale_factor=1)
    watch_browser_errors(page, browser_errors, "fixture")
    page.set_content(path.read_text(encoding="utf-8"), wait_until="load")
    page.evaluate(
        """
        window.__HUMAN_MODE_LIVE_ADAPTER__ = true;
        window.chrome = {
          runtime: { onMessage: { addListener(fn) { window.__hmMessageListener = fn; } } }
        };
        """
    )
    page.add_script_tag(content=content_js)
    return page


def safe_fixture_snapshot(capture: dict[str, Any], source_url: str) -> dict[str, Any]:
    assert capture["ok"] is True
    assert set(capture) == {"ok", "snapshot", "scope"}
    assert all(isinstance(value, int) and not isinstance(value, bool) for value in capture["scope"].values())
    snapshot = capture["snapshot"]
    snapshot["url"] = source_url
    snapshot["origin"] = "https://scope.example.test"
    for form in snapshot["forms"]:
        form["action_url"] = "https://scope.example.test/fixture-submit"
    return snapshot


def main() -> None:
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    browser_errors = {category: 0 for category in BROWSER_ERROR_CATEGORIES}
    html = (ROOT / "static" / "live_application.html").read_text(encoding="utf-8")
    sidepanel_html = (ROOT / "browser_extension" / "sidepanel.html").read_text(encoding="utf-8")
    sidepanel_html = re.sub(r"\s*<link[^>]+sidepanel\.css[^>]*>", "", sidepanel_html)
    sidepanel_html = re.sub(r"\s*<script[^>]+sidepanel\.js[^>]*></script>", "", sidepanel_html)
    css = (ROOT / "browser_extension" / "sidepanel.css").read_text(encoding="utf-8")
    content_js = (ROOT / "browser_extension" / "content.js").read_text(encoding="utf-8")
    panel_js = (ROOT / "browser_extension" / "sidepanel.js").read_text(encoding="utf-8")

    with TestClient(app) as api_client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=browser_path(playwright),
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        browser_version = browser.version
        page = browser.new_page(viewport={"width": 1440, "height": 980}, device_scale_factor=1)
        watch_browser_errors(page, browser_errors, "source")
        page.set_content(html, wait_until="load")
        page.evaluate(
            """
            window.__HUMAN_MODE_LIVE_ADAPTER__ = true;
            window.chrome = {
              runtime: { onMessage: { addListener(fn) { window.__hmMessageListener = fn; } } }
            };
            """
        )
        page.add_script_tag(content=content_js)
        assert page.evaluate("window.__HUMAN_MODE_LIVE_ADAPTER__") == {
            "protocol": "human-mode-content/1",
            "adapter": "human-mode-live-adapter/0.4",
            "snapshot": "human-mode-live-page/0.4",
        }
        content_status = page.evaluate(
            """() => new Promise((resolve) => {
              window.__hmMessageListener({type:'HM_STATUS_V1'}, null, resolve);
            })"""
        )
        assert content_status == {
            "ok": True,
            "protocol": "human-mode-content/1",
            "adapter": "human-mode-live-adapter/0.4",
            "snapshot": "human-mode-live-page/0.4",
        }
        assert page.evaluate(
            """() => {
              let responseCalled = false;
              const returned = window.__hmMessageListener(
                {type:'HM_CAPTURE_PAGE'}, null, () => { responseCalled = true; }
              );
              return {returned, responseCalled};
            }"""
        ) == {"returned": False, "responseCalled": False}
        capture: dict[str, Any] = page.evaluate(
            """() => new Promise((resolve) => {
              window.__hmMessageListener({type:'HM_CAPTURE_PAGE_V1'}, null, resolve);
            })"""
        )
        assert capture["ok"] is True
        repeated_capture: dict[str, Any] = page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        assert repeated_capture["ok"] is True
        assert capture_identity(capture["snapshot"]) == capture_identity(repeated_capture["snapshot"])
        assert capture["scope"]["regions_checked"] == 1
        assert capture["scope"]["controls_checked"] == 12
        assert capture["scope"]["controls_left_out"] == 0
        assert all(isinstance(value, int) and not isinstance(value, bool) for value in capture["scope"].values())
        snapshot = capture["snapshot"]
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
        assert len(snapshot["control_groups"]) == 1
        assert snapshot["control_groups"][0]["kind"] == "radio"
        assert snapshot["control_groups"][0]["required"] is True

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

        nav_page = open_capture_fixture(browser, SCOPE_FIXTURES / "nav_heavy.html", content_js, browser_errors)
        nav_capture: dict[str, Any] = nav_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        nav_snapshot = safe_fixture_snapshot(nav_capture, "https://scope.example.test/workshop")
        nav_ids = {element["element_id"] for element in nav_snapshot["elements"]}
        assert nav_ids == {"workshopEmail", "workshopDate", "fixturePassword", "fixtureReminder", "checkWorkshop"}
        assert nav_capture["scope"]["regions_checked"] == 1
        assert nav_capture["scope"]["controls_checked"] == 5
        assert nav_capture["scope"]["controls_left_out"] == 4
        assert not ({"siteSearch", "footerEmail", "inertControl", "ariaHiddenControl", "zeroControl"} & nav_ids)
        nav_serialized = json.dumps(nav_snapshot)
        for canary in (
            "scope-visible-canary@example.invalid",
            "scope-password-canary",
            "scope-hidden-canary",
            "scope-inert-canary",
            "scope-aria-hidden-canary",
            "scope-zero-canary",
            "query-canary",
        ):
            assert canary not in nav_serialized
        assert nav_snapshot["privacy"]["hidden_controls_omitted"] == 4
        assert nav_snapshot["privacy"]["password_controls_omitted"] == 1
        nav_result = compile_live_page(LiveCompileRequest(
            page=LivePageSnapshot.model_validate(nav_snapshot),
            mode=Mode.CLEARSTEP,
            user_goal="Check a workshop date",
            prefer_live_ai=False,
        ))
        assert nav_result.read_only is True
        assert nav_result.verification.passed is True
        assert all(step.action_id is None and step.metadata["read_only"] is True for step in nav_result.steps)
        nav_highlight = nav_page.evaluate(
            "selector => window.__HumanModeLiveTest.highlight(selector)",
            next(element["selector"] for element in nav_snapshot["elements"] if element["element_id"] == "checkWorkshop"),
        )
        assert nav_highlight == {"ok": True, "selector": "#checkWorkshop"}
        assert nav_page.locator("#checkWorkshop.human-mode-live-highlight").count() == 1
        nav_page.evaluate("window.__HumanModeLiveTest.clearHighlight()")
        assert nav_page.locator(".human-mode-live-highlight").count() == 0
        nav_page.close()

        expected_failures = {
            "tied_forms.html": "ambiguous_task_regions",
            "unlabelled_control.html": "unnamed_task_controls",
            "oversized_region.html": "task_region_too_large",
            "option_label_canary.html": "unnamed_task_controls",
            "duplicate_aria_ids.html": "ambiguous_label_reference",
            "open_shadow_control.html": "unsupported_shadow_controls",
            "duplicate_buttons.html": "ambiguous_task_buttons",
            "identity_collision.html": "ambiguous_control_identity",
            "multiple_radio_groups.html": "ambiguous_control_group",
            "composite_radio_fieldset.html": "ambiguous_control_group",
            "radio_long_name_groups.html": "ambiguous_control_group",
            "radio_whitespace_name_groups.html": "ambiguous_control_group",
            "radio_external_peer.html": "ambiguous_control_group",
            "radio_form_override.html": "ambiguous_control_group",
        }
        for fixture_name, failure_code in expected_failures.items():
            fixture_page = open_capture_fixture(browser, SCOPE_FIXTURES / fixture_name, content_js, browser_errors)
            failure = fixture_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
            assert failure == {"ok": False, "code": failure_code}
            assert "OPTION_TEXT_MUST_NOT_BECOME_A_LABEL" not in json.dumps(failure)
            assert_canaries_absent(ADVERSARIAL_CANARIES, failure)
            fixture_page.close()

        adversarial_panel_results: list[dict[str, Any]] = []

        hidden_styles_page = open_capture_fixture(
            browser, SCOPE_FIXTURES / "hidden_styles.html", content_js, browser_errors
        )
        hidden_styles_capture: dict[str, Any] = hidden_styles_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        hidden_styles_snapshot = safe_fixture_snapshot(
            hidden_styles_capture, "https://scope.example.test/booking"
        )
        assert hidden_styles_capture["scope"]["controls_checked"] == 2
        assert hidden_styles_snapshot["privacy"]["hidden_controls_omitted"] == 5
        assert_canaries_absent(ADVERSARIAL_CANARIES, hidden_styles_capture, hidden_styles_snapshot)
        hidden_styles_result = compile_fixture_through_api(
            api_client, hidden_styles_snapshot, "Check a booking"
        )
        adversarial_panel_results.append(hidden_styles_result)
        hidden_styles_page.close()

        unrelated_shadow_page = open_capture_fixture(
            browser, SCOPE_FIXTURES / "unrelated_shadow_control.html", content_js, browser_errors
        )
        unrelated_shadow_capture: dict[str, Any] = unrelated_shadow_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        unrelated_shadow_snapshot = safe_fixture_snapshot(
            unrelated_shadow_capture, "https://scope.example.test/library-card"
        )
        assert unrelated_shadow_capture["scope"]["controls_checked"] == 2
        assert all(
            element["label"] != "Unrelated page widget"
            for element in unrelated_shadow_snapshot["elements"]
        )
        unrelated_shadow_result = compile_fixture_through_api(
            api_client, unrelated_shadow_snapshot, "Check a library card"
        )
        adversarial_panel_results.append(unrelated_shadow_result)
        unrelated_shadow_page.close()

        dynamic_page = open_capture_fixture(
            browser, SCOPE_FIXTURES / "dynamic_required.html", content_js, browser_errors
        )
        dynamic_before_capture: dict[str, Any] = dynamic_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        dynamic_before_snapshot = safe_fixture_snapshot(
            dynamic_before_capture, "https://scope.example.test/notice"
        )
        dynamic_before = next(
            element for element in dynamic_before_snapshot["elements"] if element["element_id"] == "noticeDate"
        )
        dynamic_before_code = next(
            element for element in dynamic_before_snapshot["elements"] if element["element_id"] == "noticeCode"
        )
        assert dynamic_before["required"] is False
        assert dynamic_before_code["required"] is False
        dynamic_before_result = compile_fixture_through_api(
            api_client, dynamic_before_snapshot, "Update a notice"
        )
        dynamic_page.evaluate("window.setNoticeDateRequired(true)")
        dynamic_after_capture: dict[str, Any] = dynamic_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        dynamic_after_snapshot = safe_fixture_snapshot(
            dynamic_after_capture, "https://scope.example.test/notice"
        )
        dynamic_after = next(
            element for element in dynamic_after_snapshot["elements"] if element["element_id"] == "noticeDate"
        )
        dynamic_after_code = next(
            element for element in dynamic_after_snapshot["elements"] if element["element_id"] == "noticeCode"
        )
        assert dynamic_after["required"] is True
        assert dynamic_after_code["required"] is True
        dynamic_after_result = compile_fixture_through_api(
            api_client, dynamic_after_snapshot, "Update a notice"
        )
        assert_canaries_absent(
            ADVERSARIAL_CANARIES,
            dynamic_before_capture,
            dynamic_before_result,
            dynamic_after_capture,
            dynamic_after_result,
        )
        adversarial_panel_results.extend((dynamic_before_result, dynamic_after_result))
        dynamic_page.close()

        radio_page = open_capture_fixture(
            browser, SCOPE_FIXTURES / "radio_group.html", content_js, browser_errors
        )
        radio_capture: dict[str, Any] = radio_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        radio_repeat_capture: dict[str, Any] = radio_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        assert capture_identity(radio_capture["snapshot"]) == capture_identity(radio_repeat_capture["snapshot"])
        radio_snapshot = safe_fixture_snapshot(radio_capture, "https://scope.example.test/reminder")
        radio_repeat_snapshot = safe_fixture_snapshot(
            radio_repeat_capture, "https://scope.example.test/reminder"
        )
        radio_elements = [element for element in radio_snapshot["elements"] if element["input_type"] == "radio"]
        assert len(radio_elements) == 3
        assert len(radio_snapshot["control_groups"]) == 1
        radio_group = radio_snapshot["control_groups"][0]
        assert radio_group == {
            "group_id": radio_group["group_id"],
            "kind": "radio",
            "label": "How should the website remind you?",
            "selector": radio_group["selector"],
            "member_element_ids": ["emailReminder", "textReminder", "noReminder"],
            "required": True,
        }
        assert radio_page.locator(radio_group["selector"]).count() == 1
        assert all("value" not in element and "checked" not in element for element in radio_snapshot["elements"])
        assert_canaries_absent(ADVERSARIAL_CANARIES, radio_capture, radio_snapshot)
        radio_result = compile_fixture_through_api(api_client, radio_snapshot, "Choose a reminder")
        assert radio_result["extraction"]["required_controls"] == 1
        radio_group_steps = [
            step for step in radio_result["steps"]
            if step["metadata"].get("source_group_id") == radio_group["group_id"]
        ]
        assert len(radio_group_steps) == 1
        radio_step = radio_group_steps[0]
        assert radio_step["metadata"]["selection_mode"] == "one"
        assert radio_step["metadata"]["source_element_ids"] == radio_group["member_element_ids"]
        assert radio_step["metadata"]["required_source_element_ids"] == ["emailReminder"]
        assert [choice["label"] for choice in radio_step["choices"]] == ["Email", "Text message", "No reminder"]
        assert {choice["metadata"]["source_selector"] for choice in radio_step["choices"]} == {
            "#emailReminder", "#textReminder", "#noReminder"
        }
        assert all(choice["metadata"]["required"] is False for choice in radio_step["choices"])
        assert all(choice["metadata"]["read_only"] is True for choice in radio_step["choices"])
        assert not any("shows each choice separately" in warning for warning in radio_result["warnings"])
        group_highlight = radio_page.evaluate(
            "selector => window.__HumanModeLiveTest.highlight(selector)",
            radio_step["metadata"]["source_selector"],
        )
        assert group_highlight["ok"] is True
        assert radio_page.locator("fieldset.human-mode-live-highlight").count() == 1
        radio_page.evaluate("window.__HumanModeLiveTest.clearHighlight()")

        radio_mode_results = [
            compile_live_page(LiveCompileRequest(
                page=LivePageSnapshot.model_validate(radio_snapshot),
                mode=mode,
                user_goal="Choose a reminder",
            ))
            for mode in Mode
        ]
        radio_repeat_result = compile_live_page(LiveCompileRequest(
            page=LivePageSnapshot.model_validate(radio_repeat_snapshot),
            mode=Mode.CLEARSTEP,
            user_goal="Choose a reminder",
        ))
        semantic_ids = [
            (
                compiled.graph.id,
                tuple(node.id for node in compiled.graph.nodes),
                tuple(source.id for node in compiled.graph.nodes for source in node.source_refs),
                frozenset(step.id for step in compiled.steps),
                frozenset(choice.id for step in compiled.steps for choice in step.choices),
            )
            for compiled in radio_mode_results
        ]
        assert all(identity == semantic_ids[0] for identity in semantic_ids[1:])
        assert radio_repeat_result.graph.id == radio_mode_results[0].graph.id
        assert [node.id for node in radio_repeat_result.graph.nodes] == [
            node.id for node in radio_mode_results[0].graph.nodes
        ]
        assert {step.id for step in radio_repeat_result.steps} == {
            step.id for step in radio_mode_results[0].steps
        }
        assert all(not node.dependencies for node in radio_mode_results[0].graph.nodes)
        assert radio_mode_results[0].graph.edges == []
        adversarial_panel_results.append(radio_result)
        radio_page.close()

        checkbox_page = open_capture_fixture(
            browser, SCOPE_FIXTURES / "checkbox_group.html", content_js, browser_errors
        )
        checkbox_capture: dict[str, Any] = checkbox_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        checkbox_repeat_capture: dict[str, Any] = checkbox_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        assert capture_identity(checkbox_capture["snapshot"]) == capture_identity(checkbox_repeat_capture["snapshot"])
        checkbox_snapshot = safe_fixture_snapshot(
            checkbox_capture, "https://scope.example.test/notices"
        )
        checkbox_group = checkbox_snapshot["control_groups"][0]
        assert checkbox_group["kind"] == "checkbox"
        assert checkbox_group["label"] == "How may the website send notices?"
        assert checkbox_group["selector"] == "#noticeChannels"
        assert checkbox_group["member_element_ids"] == ["emailNotices", "textNotices", "paperNotices"]
        assert checkbox_group["required"] is False
        disabled_checkbox_elements = [
            element for element in checkbox_snapshot["elements"]
            if element["element_id"] in {"faxNotices", "pagerNotices"}
        ]
        assert len(disabled_checkbox_elements) == 2
        assert all(element["disabled"] is True for element in disabled_checkbox_elements)
        assert not ({"faxNotices", "pagerNotices"} & set(checkbox_group["member_element_ids"]))
        assert_canaries_absent(ADVERSARIAL_CANARIES, checkbox_capture, checkbox_snapshot)
        checkbox_result = compile_fixture_through_api(
            api_client, checkbox_snapshot, "Choose notice settings"
        )
        checkbox_group_steps = [
            step for step in checkbox_result["steps"]
            if step["metadata"].get("source_group_id") == checkbox_group["group_id"]
        ]
        assert len(checkbox_group_steps) == 1
        checkbox_step = checkbox_group_steps[0]
        assert checkbox_step["metadata"]["selection_mode"] == "many"
        assert [choice["label"] for choice in checkbox_step["choices"]] == [
            "Email notices", "Text notices", "Paper notices"
        ]
        assert [choice["metadata"]["required"] for choice in checkbox_step["choices"]] == [True, False, False]
        assert {choice["metadata"]["source_selector"] for choice in checkbox_step["choices"]} == {
            "#emailNotices", "#textNotices", "#paperNotices"
        }
        assert all(choice["metadata"]["read_only"] is True for choice in checkbox_step["choices"])
        assert_canaries_absent(ADVERSARIAL_CANARIES, checkbox_result)
        adversarial_panel_results.append(checkbox_result)
        checkbox_page.close()

        group_page = open_capture_fixture(browser, SCOPE_FIXTURES / "smallest_group.html", content_js, browser_errors)
        group_capture: dict[str, Any] = group_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        group_snapshot = safe_fixture_snapshot(group_capture, "https://scope.example.test/contact")
        assert [element["element_id"] for element in group_snapshot["elements"]] == ["phoneChoice"]
        assert group_capture["scope"]["controls_left_out"] == 1
        group_page.close()

        role_form_page = open_capture_fixture(browser, SCOPE_FIXTURES / "role_form.html", content_js, browser_errors)
        role_form_capture: dict[str, Any] = role_form_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        role_form_snapshot = safe_fixture_snapshot(role_form_capture, "https://scope.example.test/library")
        role_form_ids = {element["element_id"] for element in role_form_snapshot["elements"]}
        assert "postalCode" in role_form_ids
        assert len(role_form_ids) == 2
        assert len([element_id for element_id in role_form_ids if element_id.startswith("element-")]) == 1
        role_form_page.close()

        deep_page = open_capture_fixture(browser, SCOPE_FIXTURES / "deep_source.html", content_js, browser_errors)
        deep_capture: dict[str, Any] = deep_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        deep_snapshot = safe_fixture_snapshot(deep_capture, "https://scope.example.test/deep")
        deep_control = deep_snapshot["elements"][0]
        assert deep_control["element_id"].startswith("element-")
        assert deep_page.locator(deep_control["selector"]).count() == 1
        assert "Deep context may be left out" not in json.dumps(deep_snapshot["text_blocks"])
        assert deep_page.evaluate("selector => window.__HumanModeLiveTest.highlight(selector)", deep_control["selector"])["ok"] is True
        assert deep_page.locator(f"{deep_control['selector']}.human-mode-live-highlight").count() == 1
        deep_page.evaluate("window.__HumanModeLiveTest.clearHighlight()")
        deep_page.close()

        ownership_page = open_capture_fixture(browser, SCOPE_FIXTURES / "form_ownership.html", content_js, browser_errors)
        ownership_capture: dict[str, Any] = ownership_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        ownership_snapshot = safe_fixture_snapshot(ownership_capture, "https://scope.example.test/service-date")
        ownership_ids = {element["element_id"] for element in ownership_snapshot["elements"]}
        assert ownership_ids == {"insideChosen", "reviewChosen", "externalRequired"}
        assert "overriddenOwner" not in ownership_ids
        external_required = next(element for element in ownership_snapshot["elements"] if element["element_id"] == "externalRequired")
        assert external_required["required"] is True
        ownership_result = compile_live_page(LiveCompileRequest(
            page=LivePageSnapshot.model_validate(ownership_snapshot),
            mode=Mode.CLEARSTEP,
            user_goal="Choose a service date",
            prefer_live_ai=False,
        ))
        assert ownership_result.verification.passed is True
        assert ownership_result.extraction.required_controls == 2
        ownership_page.close()

        duplicate_page = open_capture_fixture(browser, SCOPE_FIXTURES / "duplicate_id.html", content_js, browser_errors)
        duplicate_capture: dict[str, Any] = duplicate_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        duplicate_snapshot = safe_fixture_snapshot(duplicate_capture, "https://scope.example.test/duplicate")
        duplicate_control = next(element for element in duplicate_snapshot["elements"] if element["label"] == "Request number")
        assert duplicate_control["element_id"].startswith("element-")
        assert duplicate_control["selector"] != "#sharedControl"
        assert duplicate_page.evaluate(
            "selector => document.querySelector(selector) === document.querySelector('main #sharedControl')",
            duplicate_control["selector"],
        ) is True
        assert duplicate_page.evaluate("selector => window.__HumanModeLiveTest.highlight(selector)", duplicate_control["selector"])["ok"] is True
        assert duplicate_page.locator("main #sharedControl.human-mode-live-highlight").count() == 1
        assert duplicate_page.locator("header #sharedControl.human-mode-live-highlight").count() == 0
        duplicate_page.close()

        aria_page = open_capture_fixture(browser, SCOPE_FIXTURES / "aria_label_region.html", content_js, browser_errors)
        aria_capture: dict[str, Any] = aria_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        aria_snapshot = safe_fixture_snapshot(aria_capture, "https://scope.example.test/housing")
        assert aria_snapshot["headings"][0] == {
            "level": 2,
            "text": "Apply for a housing benefit",
            "selector": "#housingForm",
        }
        aria_result = compile_live_page(LiveCompileRequest(
            page=LivePageSnapshot.model_validate(aria_snapshot),
            mode=Mode.CLEARSTEP,
            user_goal=None,
            prefer_live_ai=False,
        ))
        assert aria_result.goal == "Apply for a housing benefit"
        aria_page.close()

        hidden_text_page = open_capture_fixture(browser, SCOPE_FIXTURES / "hidden_text_canary.html", content_js, browser_errors)
        hidden_text_capture: dict[str, Any] = hidden_text_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        hidden_text_snapshot = safe_fixture_snapshot(hidden_text_capture, "https://scope.example.test/hidden-text")
        hidden_text_serialized = json.dumps(hidden_text_snapshot)
        for canary in (
            "HEADING_HIDDEN_CANARY",
            "PARAGRAPH_HIDDEN_CANARY",
            "LABEL_HIDDEN_CANARY",
            "BUTTON_HIDDEN_CANARY",
        ):
            assert canary not in hidden_text_serialized
        assert next(element for element in hidden_text_snapshot["elements"] if element["element_id"] == "visibleField")["label"] == "Visible label"
        hidden_text_page.close()

        heading_limit_page = open_capture_fixture(browser, SCOPE_FIXTURES / "heading_limit.html", content_js, browser_errors)
        heading_limit_capture: dict[str, Any] = heading_limit_page.evaluate("window.__HumanModeLiveTest.captureTaskRegion()")
        heading_limit_snapshot = safe_fixture_snapshot(heading_limit_capture, "https://scope.example.test/headings")
        assert len(heading_limit_snapshot["headings"]) == 40
        assert heading_limit_snapshot["headings"][0]["text"] == "R" * 280
        LivePageSnapshot.model_validate(heading_limit_snapshot)
        heading_limit_page.close()

        hostile_page = open_capture_fixture(browser, SCOPE_FIXTURES / "hostile_highlight.html", content_js, browser_errors)
        hostile_capture: dict[str, Any] = hostile_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        assert hostile_capture["ok"] is True
        assert hostile_page.locator("#human-mode-live-highlight-style").count() == 1
        assert hostile_page.locator("#pageOwnedHighlight.human-mode-live-highlight[data-human-mode-live-highlight-owned]").count() == 1
        hostile_page.evaluate("window.__HumanModeLiveTest.clearHighlight()")
        assert hostile_page.locator("#human-mode-live-highlight-style").count() == 1
        assert hostile_page.locator("#pageOwnedHighlight.human-mode-live-highlight[data-human-mode-live-highlight-owned]").count() == 1
        hostile_highlight = hostile_page.evaluate("window.__HumanModeLiveTest.highlight('#hostileHighlightTarget')")
        assert hostile_highlight == {"ok": True, "selector": "#hostileHighlightTarget"}
        assert hostile_page.locator("[id^='human-mode-live-highlight-style']").count() == 2
        assert hostile_page.evaluate("getComputedStyle(document.querySelector('#hostileHighlightTarget')).outlineStyle") == "solid"
        assert hostile_page.evaluate("getComputedStyle(document.querySelector('#pageOwnedHighlight')).outlineStyle") == "none"
        assert hostile_page.evaluate(
            "document.querySelector('#hostileHighlightTarget').getAttributeNames().filter(name => name.startsWith('data-human-mode-live-highlight-owned')).length"
        ) == 1
        hostile_page.evaluate("window.__HumanModeLiveTest.clearHighlight()")
        assert hostile_page.locator("#human-mode-live-highlight-style").count() == 1
        assert hostile_page.locator("#pageOwnedHighlight.human-mode-live-highlight[data-human-mode-live-highlight-owned]").count() == 1
        assert hostile_page.locator("#hostileHighlightTarget.human-mode-live-highlight").count() == 0

        hostile_page.evaluate(
            """() => {
              const captured = document.querySelector('#hostileHighlightTarget');
              const replacement = captured.cloneNode(true);
              captured.replaceWith(replacement);
            }"""
        )
        replaced_highlight = hostile_page.evaluate(
            "window.__HumanModeLiveTest.highlight('#hostileHighlightTarget')"
        )
        assert replaced_highlight == {
            "ok": False,
            "reason": "The matching page item changed. Make the view again.",
        }
        assert hostile_page.locator("[id^='human-mode-live-highlight-style']").count() == 1
        assert hostile_page.locator("#hostileHighlightTarget.human-mode-live-highlight").count() == 0

        hostile_recapture: dict[str, Any] = hostile_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion()"
        )
        assert hostile_recapture["ok"] is True
        hostile_page.evaluate(
            """() => {
              const captured = document.querySelector('#hostileHighlightTarget');
              const duplicate = captured.cloneNode(true);
              duplicate.textContent = 'Duplicate review control';
              captured.after(duplicate);
            }"""
        )
        duplicated_highlight = hostile_page.evaluate(
            "window.__HumanModeLiveTest.highlight('#hostileHighlightTarget')"
        )
        assert duplicated_highlight == replaced_highlight
        assert hostile_page.locator("[id^='human-mode-live-highlight-style']").count() == 1
        assert hostile_page.locator("#hostileHighlightTarget.human-mode-live-highlight").count() == 0
        assert hostile_page.locator("[data-human-mode-live-highlight-owned]").count() == 1
        hostile_page.close()

        highlight = page.evaluate("window.__HumanModeLiveTest.highlight('#sendApplication')")
        assert highlight == {"ok": True, "selector": "#sendApplication"}
        safe_highlight = page.locator("#sendApplication.human-mode-live-highlight")
        assert safe_highlight.count() == 1
        safe_highlight.screenshot(path=str(SCREENSHOTS / "09_live_adapter_source_highlight.png"))
        page.evaluate("window.__HumanModeLiveTest.clearHighlight()")

        panel = browser.new_page(viewport={"width": 430, "height": 980}, device_scale_factor=1)
        watch_browser_errors(panel, browser_errors, "panel")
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
            window.fetch = async (url) => {
              if (String(url).endsWith('/api/extension/v1/health')) {
                return {ok: true, status: 200, json: async () => ({
                  status: 'ok', service: 'human-mode-extension', api_version: 'human-mode-extension-api/1',
                  transport: 'loopback', read_only: true
                })};
              }
              if (String(url).endsWith('/api/extension/v1/capabilities')) {
                return {ok: true, status: 200, json: async () => ({
                  compatible: true,
                  versions: {
                    api: 'human-mode-extension-api/1', adapter: 'human-mode-live-adapter/0.4',
                    snapshot: 'human-mode-live-page/0.4', result: 'human-mode-live-result/0.4'
                  },
                  supported_modes: ['clearstep', 'focus', 'trust'],
                  capture: {
                    page_structure: true, accessible_labels: true, required_state: true, choice_labels: true,
                    field_values: false, cookies: false, local_storage: false, password_values: false,
                    query_parameters: false
                  },
                  authority: {
                    read_only: true, click: false, fill: false, submit: false, purchase: false,
                    delete: false, sign: false, navigate: false, external_communication: false
                  }
                })};
              }
              throw new Error('Unexpected side-panel fetch');
            };
            void 0;
            """
        )
        panel.add_script_tag(content=panel_js)
        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": result.model_dump(mode="json"), "scope": capture["scope"]},
        )
        panel.locator("#resultPanel").wait_for(state="visible")
        assert panel.locator("#resultGoal").inner_text() == "Apply for a reduced-fee recreation pass"
        assert panel.locator(".step-card").count() == len(result.steps)
        trust_label = panel.locator("#verifiedPill").text_content()
        assert trust_label == "Made-up example — draft to check", f"unexpected live trust label: {trust_label!r}"
        assert panel.locator("#trustNote").text_content() == "Made-up example. It is not a public website test."
        proof = panel.locator("#proofStrip").inner_text()
        assert "0 field values read" in proof
        assert "0 website actions used" in proof
        for tag_selector in (".goal-field small", ".compiler-rail b", ".kind-tag", ".required-tag", ".optional-tag", ".risk-tag"):
            assert panel.locator(tag_selector).count() > 0, f"missing meaningful tag: {tag_selector}"
            tag_size = panel.locator(tag_selector).first.evaluate("element => parseFloat(getComputedStyle(element).fontSize)")
            assert tag_size >= 12, f"meaningful tag is too small: {tag_selector}={tag_size}px"
        assert panel.locator("#scopeSummary").inner_text() == "One part of this page was checked · 12 page items were included · 0 other page items were left out"
        panel.evaluate("result => window.HumanModePanel.renderResult(result)", radio_result)
        radio_choice_text = panel.locator(".choice-list").inner_text()
        for label in ("Email", "Text message", "No reminder"):
            assert label in radio_choice_text
        assert "— required" not in radio_choice_text
        assert panel.locator(".choice-list").evaluate("element => parseFloat(getComputedStyle(element).fontSize)") >= 12
        panel.evaluate("result => window.HumanModePanel.renderResult(result)", checkbox_result)
        checkbox_choice_text = panel.locator(".choice-list").inner_text()
        assert "Email notices — required" in checkbox_choice_text
        assert "Text notices" in checkbox_choice_text
        assert "Paper notices" in checkbox_choice_text
        assert checkbox_choice_text.count("— required") == 1
        panel.evaluate("result => window.HumanModePanel.renderResult(result)", result.model_dump(mode="json"))
        assert panel.locator("#scopeSummary").inner_text() == "Sample view · no live page was checked"
        sample_label = panel.locator("#verifiedPill").text_content()
        assert sample_label == "Sample view — draft to check", f"unexpected sample trust label: {sample_label!r}"
        for adversarial_result in adversarial_panel_results:
            panel.evaluate("result => window.HumanModePanel.renderResult(result)", adversarial_result)
            assert_canaries_absent(
                ADVERSARIAL_CANARIES,
                panel.locator("#resultPanel").inner_text(),
                panel.locator("body").inner_text(),
            )
        panel.evaluate(
            """() => {
              window.__hmTestedScope = {
                regions_checked: 1, controls_checked: 6, controls_left_out: 4,
                main_areas_seen: 1, region_candidates_considered: 1
              };
              window.__hmBankClear = {
                mode: 'clearstep', read_only: true, verification: {passed: true},
                steps: ['Amount', 'From', 'Switch currencies', 'To', 'Select date range', 'Convert']
                  .map((title) => ({title}))
              };
              window.__hmBankTrust = {
                mode: 'trust', read_only: true, verification: {passed: true},
                steps: ['Review: Switch currencies', 'Review: Convert', 'Amount', 'From', 'To', 'Select date range']
                  .map((title) => ({title}))
              };
              window.__hmTestedNow = Date.parse('2026-07-13T12:00:00Z');
            }"""
        )
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmTestedScope, 'https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmBankClear, window.__hmTestedNow)"
        ) == "Tested on July 13, 2026 — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter?ignored=yes#ignored', "
            "window.__hmTestedScope, 'https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmBankClear, window.__hmTestedNow)"
        ) == "Tested on July 13, 2026 — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustNoteFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmTestedScope, 'https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmBankClear, window.__hmTestedNow)"
        ) == "Human Mode tested this exact page on July 13, 2026. Not approved by this website."
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmTestedScope, 'https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmBankTrust, window.__hmTestedNow)"
        ) == "Tested on July 13, 2026 — draft to check"
        assert panel.evaluate(
            """() => {
              const drifted = structuredClone(window.__hmBankClear);
              drifted.steps[4].title = 'Date';
              return window.HumanModePanel.trustLabelFor(
                'https://www.bankofcanada.ca/rates/exchange/currency-converter/', window.__hmTestedScope,
                'https://www.bankofcanada.ca/rates/exchange/currency-converter/', drifted, window.__hmTestedNow
              );
            }"""
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "{...window.__hmTestedScope, controls_checked:5}, "
            "'https://www.bankofcanada.ca/rates/exchange/currency-converter/', window.__hmBankClear, window.__hmTestedNow)"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "{...window.__hmTestedScope, controls_left_out:5}, "
            "'https://www.bankofcanada.ca/rates/exchange/currency-converter/', window.__hmBankClear, window.__hmTestedNow)"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "{...window.__hmTestedScope, region_candidates_considered:2}, "
            "'https://www.bankofcanada.ca/rates/exchange/currency-converter/', window.__hmBankClear, window.__hmTestedNow)"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmTestedScope, 'https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "window.__hmBankClear, Date.parse('2026-07-27T07:05:12Z'))"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/rates/exchange/currency-converter/', "
            "{regions_checked:1,controls_checked:6,controls_left_out:4,main_areas_seen:1,region_candidates_considered:1})"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://www.bankofcanada.ca/terms/', "
            "{regions_checked:1,controls_checked:1,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1})"
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            "window.HumanModePanel.trustLabelFor('https://catalog.loc.gov/', "
            "{regions_checked:1,controls_checked:1,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1})"
        ) == "Untested page — draft to check"
        panel.evaluate(
            "payload => { const tested = structuredClone(payload.result); "
            "tested.source_url = 'https://www.bankofcanada.ca/rates/exchange/currency-converter/'; "
            "tested.mode = 'clearstep'; tested.read_only = true; tested.steps = tested.steps.slice(0, 6); "
            "['Amount', 'From', 'Switch currencies', 'To', 'Select date range', 'Convert'].forEach((title, index) => { tested.steps[index].title = title; }); "
            "window.HumanModePanel.renderResult(tested, payload.scope, "
            "'https://www.bankofcanada.ca/rates/exchange/currency-converter/', Date.parse('2026-07-13T12:00:00Z')); }",
            {"result": result.model_dump(mode="json"), "scope": {
                "regions_checked": 1,
                "controls_checked": 6,
                "controls_left_out": 4,
                "main_areas_seen": 1,
                "region_candidates_considered": 1,
            }},
        )
        assert panel.locator("#verifiedPill").text_content() == "Tested on July 13, 2026 — draft to check"
        assert panel.locator("#trustNote").text_content() == "Human Mode tested this exact page on July 13, 2026. Not approved by this website."
        panel.set_viewport_size({"width": 360, "height": 980})
        assert panel.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        panel.set_viewport_size({"width": 430, "height": 980})
        assert panel.evaluate("window.HumanModePanel.isCountOnlyScope({regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1})") is True
        assert panel.evaluate("window.HumanModePanel.isCountOnlyScope({regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1,selector:'#private'})") is False
        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": result.model_dump(mode="json"), "scope": capture["scope"]},
        )
        assert panel.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        panel.set_viewport_size({"width": 360, "height": 980})
        assert panel.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        panel.set_viewport_size({"width": 430, "height": 980})
        panel.screenshot(path=str(SCREENSHOTS / "10_live_adapter_panel.png"), full_page=True)

        panel_flow = browser.new_page(viewport={"width": 430, "height": 980}, device_scale_factor=1)
        watch_browser_errors(panel_flow, browser_errors, "panel_flow")
        panel_flow.set_content(sidepanel_html, wait_until="load")
        panel_flow.add_style_tag(content=css)
        panel_flow.evaluate(
            """
            window.__hmMessages = [];
            window.__hmEvents = [];
            window.__hmFetchUrls = [];
            window.__hmStorageGets = [];
            window.__hmStorageSets = [];
            window.__hmSessionSets = [];
            window.__hmHealthOk = true;
            window.__hmHealthFetchCount = 0;
            window.__hmCapabilityFetchCount = 0;
            window.__hmCompileFetchCount = 0;
            window.__hmPermissionChecks = 0;
            window.__hmPermissionRequests = 0;
            window.__hmScriptExecutions = 0;
            window.__hmCaptureCalls = 0;
            window.__hmCaptureResponse = null;
            window.__hmCompileResult = null;
            window.__hmCompileVersions = null;
            window.__hmLastCapabilityRequest = null;
            window.__hmLastCompileRequest = null;
            window.__hmVersions = {
              api: 'human-mode-extension-api/1',
              adapter: 'human-mode-live-adapter/0.4',
              snapshot: 'human-mode-live-page/0.4',
              result: 'human-mode-live-result/0.4'
            };
            window.__hmHealth = {
              status: 'ok', service: 'human-mode-extension', api_version: 'human-mode-extension-api/1',
              transport: 'loopback', read_only: true
            };
            window.__hmContentStatus = {
              ok: true,
              protocol: 'human-mode-content/1',
              adapter: 'human-mode-live-adapter/0.4',
              snapshot: 'human-mode-live-page/0.4'
            };
            window.__hmCapabilities = {
              compatible: true,
              versions: structuredClone(window.__hmVersions),
              supported_modes: ['clearstep', 'focus', 'trust'],
              capture: {
                page_structure: true, accessible_labels: true, required_state: true, choice_labels: true,
                field_values: false, cookies: false, local_storage: false, password_values: false,
                query_parameters: false
              },
              authority: {
                read_only: true, click: false, fill: false, submit: false, purchase: false,
                delete: false, sign: false, navigate: false, external_communication: false
              }
            };
            window.__hmGoodCapabilities = structuredClone(window.__hmCapabilities);
            window.chrome = {
              storage: {
                local: {
                  get: async (key) => {
                    window.__hmStorageGets.push(key);
                    return {humanModeBackend: 'https://remote.example.test/SERVER_ERROR_PAGE_TEXT_CANARY'};
                  },
                  set: async (payload) => { window.__hmStorageSets.push(structuredClone(payload)); }
                },
                session: {
                  get: async () => ({}),
                  set: async (payload) => { window.__hmSessionSets.push(structuredClone(payload)); }
                }
              },
              tabs: {
                query: async () => [{id: 77, url: 'https://scope.example.test/task'}],
                sendMessage: async (tabId, message) => {
                  window.__hmMessages.push({tabId, type: message.type, selector: message.selector || null});
                  if (message.type === 'HM_STATUS_V1') {
                    window.__hmEvents.push('content-status');
                    return structuredClone(window.__hmContentStatus);
                  }
                  if (message.type === 'HM_CAPTURE_PAGE_V1') {
                    window.__hmCaptureCalls += 1;
                    window.__hmEvents.push('capture');
                    return window.__hmCaptureResponse;
                  }
                  return {ok: true};
                }
              },
              permissions: {
                contains: async () => {
                  window.__hmPermissionChecks += 1;
                  window.__hmEvents.push('permission-check');
                  return true;
                },
                request: async () => {
                  window.__hmPermissionRequests += 1;
                  window.__hmEvents.push('permission-request');
                  return true;
                }
              },
              scripting: { executeScript: async () => {
                window.__hmScriptExecutions += 1;
                window.__hmEvents.push('inject');
                return [];
              } }
            };
            window.fetch = async (url, options = {}) => {
              const target = String(url);
              window.__hmFetchUrls.push(target);
              if (target.endsWith('/api/extension/v1/health')) {
                window.__hmHealthFetchCount += 1;
                window.__hmEvents.push('health');
                if (!window.__hmHealthOk) throw new TypeError('local service unavailable');
                return {ok: true, status: 200, json: async () => structuredClone(window.__hmHealth)};
              }
              if (target.endsWith('/api/extension/v1/capabilities')) {
                window.__hmCapabilityFetchCount += 1;
                window.__hmEvents.push('capabilities');
                window.__hmLastCapabilityRequest = JSON.parse(String(options.body || '{}'));
                return {ok: true, status: 200, json: async () => structuredClone(window.__hmCapabilities)};
              }
              if (!target.endsWith('/api/extension/v1/compile')) throw new Error('unexpected fetch route');
              window.__hmCompileFetchCount += 1;
              window.__hmEvents.push('compile');
              window.__hmLastCompileRequest = JSON.parse(String(options.body || '{}'));
              return {ok: true, status: 200, json: async () => ({
                versions: structuredClone(window.__hmCompileVersions || window.__hmVersions),
                result: structuredClone(window.__hmCompileResult)
              })};
            };
            void 0;
            """
        )
        panel_flow.add_script_tag(content=panel_js)
        panel_flow.wait_for_function("document.querySelector('#runtimeStateText')?.textContent === 'View only · Local app connected'")
        assert panel_flow.locator("#backendInput").input_value() == "http://127.0.0.1:8001"
        assert panel_flow.evaluate("window.__hmStorageGets") == ["humanModeServiceAddressV1"]
        assert all(url.startswith("http://127.0.0.1:8001/api/extension/v1/") for url in panel_flow.evaluate("window.__hmFetchUrls"))
        assert panel_flow.evaluate("window.__hmLastCapabilityRequest") == {
            "versions": {
                "api": "human-mode-extension-api/1",
                "adapter": "human-mode-live-adapter/0.4",
                "snapshot": "human-mode-live-page/0.4",
                "result": "human-mode-live-result/0.4",
            }
        }
        for candidate, expected in (
            ("http://127.0.0.1:8001", "http://127.0.0.1:8001"),
            ("http://localhost", "http://localhost"),
            ("HTTP://LOCALHOST:8001/", "http://localhost:8001"),
        ):
            assert panel_flow.evaluate(
                "candidate => window.HumanModePanel.normalizeLoopbackServiceAddress(candidate)", candidate
            ) == expected
        for rejected_address in (
            "https://localhost:8001",
            "http://127.1:8001",
            "http://2130706433:8001",
            "http://0x7f000001:8001",
            "http://0177.0.0.1:8001",
            "http://127.0.0.2:8001",
            "http://127.0.0.1:0",
            "http://[::1]:8001",
            "http://user@localhost:8001",
            "http://localhost:8001/path",
            "http://localhost:8001?private=1",
            "http://localhost:8001#private",
        ):
            rejected = panel_flow.evaluate(
                """candidate => {
                  try { return {ok:true, value:window.HumanModePanel.normalizeLoopbackServiceAddress(candidate)}; }
                  catch (error) { return {ok:false, code:error.code, message:error.message}; }
                }""",
                rejected_address,
            )
            assert rejected == {
                "ok": False,
                "code": "service_address_not_local",
                "message": "Use the Human Mode app running on this computer.",
            }
        service_fetches_before_bad_save = panel_flow.evaluate("window.__hmFetchUrls.length")
        service_writes_before_bad_save = panel_flow.evaluate("window.__hmStorageSets.length")
        panel_flow.locator("details.settings").evaluate("element => { element.open = true; }")
        panel_flow.locator("#backendInput").fill("https://remote.example.test/private")
        panel_flow.locator("#saveBackendButton").click()
        assert panel_flow.locator("#statusText").inner_text() == "Use the Human Mode app running on this computer."
        assert panel_flow.evaluate("window.__hmFetchUrls.length") == service_fetches_before_bad_save
        assert panel_flow.evaluate("window.__hmStorageSets.length") == service_writes_before_bad_save
        panel_flow.locator("#backendInput").fill("http://127.0.0.1:8001")
        panel_flow.evaluate(
            "payload => { window.__hmCaptureResponse = payload.capture; window.__hmCompileResult = payload.result; }",
            {"capture": capture, "result": result.model_dump(mode="json")},
        )
        first_click_event = panel_flow.evaluate("window.__hmEvents.length")
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        click_events = panel_flow.evaluate("index => window.__hmEvents.slice(index)", first_click_event)
        assert click_events == [
            "health", "capabilities", "permission-check", "inject", "content-status", "capture", "compile"
        ]
        assert panel_flow.evaluate("window.__hmLastCompileRequest.versions") == panel_flow.evaluate("window.__hmVersions")
        assert panel_flow.evaluate("window.__hmLastCompileRequest.request.mode") == "clearstep"
        assert panel_flow.evaluate("window.__hmLastCompileRequest.request.page.schema_version") == "human-mode-live-page/0.4"
        assert set(panel_flow.evaluate("Object.keys(window.__hmLastCompileRequest.request).sort()")) == {"page", "mode", "user_goal"}
        assert panel_flow.evaluate("window.__hmSessionSets.length") == 1
        expected_choice_selectors = [
            choice.metadata["source_selector"]
            for step in result.steps
            for choice in step.choices
            if isinstance(choice.metadata.get("source_selector"), str)
        ]
        choice_buttons = panel_flow.locator(".choice-source-button")
        assert choice_buttons.count() == len(expected_choice_selectors)
        choice_messages_before = panel_flow.evaluate("window.__hmMessages.length")
        for index, expected_selector in enumerate(expected_choice_selectors):
            choice_buttons.nth(index).click()
            panel_flow.wait_for_function(
                "expected => window.__hmMessages.length >= expected",
                arg=choice_messages_before + index + 1,
            )
            assert panel_flow.evaluate(
                "index => window.__hmMessages[index]",
                choice_messages_before + index,
            ) == {"tabId": 77, "type": "HM_HIGHLIGHT_V1", "selector": expected_selector}
        clear_choice_message_index = panel_flow.evaluate("window.__hmMessages.length")
        choice_buttons.last.click()
        panel_flow.wait_for_function(
            "expected => window.__hmMessages.length > expected",
            arg=clear_choice_message_index,
        )
        assert panel_flow.evaluate(
            "index => window.__hmMessages[index]",
            clear_choice_message_index,
        ) == {"tabId": 77, "type": "HM_CLEAR_HIGHLIGHT_V1", "selector": None}
        assert choice_buttons.last.inner_text() == "Show on page"
        panel_flow.locator(".source-button").first.click()
        panel_flow.wait_for_function("window.__hmMessages.some(item => item.type === 'HM_HIGHLIGHT_V1')")
        clear_messages_before_compile = panel_flow.evaluate(
            "window.__hmMessages.filter(item => item.type === 'HM_CLEAR_HIGHLIGHT_V1').length"
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        assert panel_flow.evaluate(
            "window.__hmMessages.filter(item => item.type === 'HM_CLEAR_HIGHLIGHT_V1').length"
        ) == clear_messages_before_compile + 1

        for failure_code in (
            "ambiguous_task_regions",
            "ambiguous_label_reference",
            "unsupported_shadow_controls",
            "ambiguous_task_buttons",
            "ambiguous_control_identity",
            "ambiguous_control_group",
        ):
            fetches_before_failure = panel_flow.evaluate("window.__hmCompileFetchCount")
            panel_flow.evaluate("code => { window.__hmCaptureResponse = {ok:false, code}; }", failure_code)
            panel_flow.locator("#compileButton").click()
            panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
            assert panel_flow.locator("#resultPanel").is_hidden()
            assert panel_flow.locator("#emptyStage").is_visible()
            assert panel_flow.locator(".source-button").count() == 0
            assert panel_flow.locator("#statusText").inner_text().endswith("Nothing was sent.")
            assert panel_flow.evaluate("window.__hmCompileFetchCount") == fetches_before_failure
            assert_canaries_absent(ADVERSARIAL_CANARIES, panel_flow.locator("body").inner_text())

        fetches_before_bad_scope = panel_flow.evaluate("window.__hmCompileFetchCount")
        panel_flow.evaluate(
            "payload => { window.__hmCaptureResponse = {ok:true, snapshot:payload, scope:{regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1,selector:'#must-not-pass'}}; }",
            snapshot,
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_hidden()
        assert panel_flow.locator("#statusText").inner_text() == "Human Mode stopped because the page check was incomplete. Nothing was sent."
        assert panel_flow.evaluate("window.__hmCompileFetchCount") == fetches_before_bad_scope

        fetches_before_stale_snapshot = panel_flow.evaluate("window.__hmCompileFetchCount")
        panel_flow.evaluate(
            """payload => {
              const stale = structuredClone(payload.snapshot);
              stale.schema_version = 'human-mode-live-page/other';
              window.__hmCaptureResponse = {ok:true, snapshot:stale, scope:payload.scope};
            }""",
            {"snapshot": snapshot, "scope": capture["scope"]},
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_hidden()
        assert panel_flow.locator("#statusText").inner_text() == (
            "This Human Mode extension and local app need the same version. Update or restart both, then try again."
        )
        assert panel_flow.evaluate("window.__hmCompileFetchCount") == fetches_before_stale_snapshot

        content_protocol_before = panel_flow.evaluate(
            "() => ({captureCalls:__hmCaptureCalls, compileFetches:__hmCompileFetchCount})"
        )
        panel_flow.evaluate(
            "() => { window.__hmContentStatus.adapter = 'human-mode-live-adapter/other'; }"
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_hidden()
        assert panel_flow.locator("#statusText").inner_text() == (
            "This Human Mode extension and local app need the same version. Update or restart both, then try again."
        )
        assert panel_flow.evaluate(
            "() => ({captureCalls:__hmCaptureCalls, compileFetches:__hmCompileFetchCount})"
        ) == content_protocol_before
        panel_flow.evaluate(
            "() => { window.__hmContentStatus.adapter = 'human-mode-live-adapter/0.4'; }"
        )

        # An unavailable local app must preserve the current result and stop before any page permission or capture work.
        panel_flow.evaluate(
            "payload => { window.__hmHealthOk = true; window.__hmCaptureResponse = payload.capture; window.__hmCompileResult = payload.result; }",
            {"capture": capture, "result": result.model_dump(mode="json")},
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        protected_result = panel_flow.locator("#resultPanel").inner_text()
        protected_downstream = panel_flow.evaluate(
            """() => ({
              permissionChecks: __hmPermissionChecks,
              permissionRequests: __hmPermissionRequests,
              scriptExecutions: __hmScriptExecutions,
              captureCalls: __hmCaptureCalls,
              compileFetches: __hmCompileFetchCount,
              renderReceipts: __hmSessionSets.length,
            })"""
        )

        # Version and malformed capability responses stop before permission, injection, capture, or compilation.
        for capability_setup in (
            "() => { window.__hmCapabilities = structuredClone(window.__hmGoodCapabilities); window.__hmCapabilities.versions.result = 'human-mode-live-result/other'; }",
            "() => { window.__hmCapabilities = {compatible:true, message:'SERVER_ERROR_PAGE_TEXT_CANARY'}; }",
        ):
            panel_flow.evaluate(capability_setup)
            panel_flow.locator("#compileButton").click()
            panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
            assert panel_flow.locator("#resultPanel").is_visible()
            assert panel_flow.locator("#resultPanel").inner_text() == protected_result
            mismatch_runtime = panel_flow.locator("#runtimeStateText").text_content()
            assert mismatch_runtime == "View only · Update local app", mismatch_runtime
            assert panel_flow.locator("#statusText").inner_text() == (
                "This Human Mode extension and local app need the same version. "
                "Update or restart both, then try again."
            )
            assert panel_flow.evaluate(
                """() => ({
                  permissionChecks: __hmPermissionChecks,
                  permissionRequests: __hmPermissionRequests,
                  scriptExecutions: __hmScriptExecutions,
                  captureCalls: __hmCaptureCalls,
                  compileFetches: __hmCompileFetchCount,
                  renderReceipts: __hmSessionSets.length,
                })"""
            ) == protected_downstream
            assert_canaries_absent(ADVERSARIAL_CANARIES, panel_flow.locator("body").inner_text())
        panel_flow.evaluate("() => { window.__hmCapabilities = structuredClone(window.__hmGoodCapabilities); }")

        offline_before = panel_flow.evaluate(
            """() => ({
              permissionChecks: __hmPermissionChecks,
              permissionRequests: __hmPermissionRequests,
              scriptExecutions: __hmScriptExecutions,
              captureCalls: __hmCaptureCalls,
              compileFetches: __hmCompileFetchCount,
            })"""
        )
        panel_flow.evaluate("window.__hmHealthOk = false")
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        panel_flow.wait_for_function("document.querySelector('#runtimeStateText')?.textContent === 'View only · Start local app'")
        assert panel_flow.locator("#resultPanel").is_visible()
        assert panel_flow.locator("#resultPanel").inner_text() == protected_result
        assert panel_flow.locator("#runtimeStateText").text_content() == "View only · Start local app"
        assert panel_flow.locator("#statusText").inner_text() == "Start the local Human Mode app before making this view. Nothing was read."
        offline_after = panel_flow.evaluate(
            """() => ({
              permissionChecks: __hmPermissionChecks,
              permissionRequests: __hmPermissionRequests,
              scriptExecutions: __hmScriptExecutions,
              captureCalls: __hmCaptureCalls,
              compileFetches: __hmCompileFetchCount,
            })"""
        )
        assert offline_after == offline_before

        # A versioned response must still pass the fixed read-only result gate before render or receipt.
        receipts_before_unsafe = panel_flow.evaluate("window.__hmSessionSets.length")
        for unsafe_mutation in (
            "() => { window.__hmCompileResult.goal = 'SERVER_ERROR_PAGE_TEXT_CANARY'; window.__hmCompileResult.steps[0].action_id = 'action.not_allowed'; }",
            "() => { window.__hmCompileResult.mode = 'trust'; }",
            "() => { window.__hmCompileResult.source_url = 'https://wrong.example.test/SERVER_ERROR_PAGE_TEXT_CANARY'; }",
            "() => { window.__hmCompileResult.compiler = 'gpt-5.6-live'; }",
            "() => { window.__hmCompileResult.privacy.values_transmitted = true; }",
            "() => { delete window.__hmCompileResult.steps[0].prompt; }",
        ):
            panel_flow.evaluate(
                """payload => {
                  window.__hmHealthOk = true;
                  window.__hmCapabilities = structuredClone(window.__hmGoodCapabilities);
                  window.__hmContentStatus = {
                    ok: true, protocol: 'human-mode-content/1', adapter: 'human-mode-live-adapter/0.4',
                    snapshot: 'human-mode-live-page/0.4'
                  };
                  window.__hmCaptureResponse = payload.capture;
                  window.__hmCompileVersions = structuredClone(window.__hmVersions);
                  window.__hmCompileResult = structuredClone(payload.result);
                }""",
                {"capture": capture, "result": result.model_dump(mode="json")},
            )
            panel_flow.evaluate(unsafe_mutation)
            panel_flow.locator("#compileButton").click()
            panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
            assert panel_flow.locator("#resultPanel").is_hidden()
            assert panel_flow.locator("#statusText").inner_text() == "Human Mode stopped because the local app returned an unsafe view."
            assert panel_flow.evaluate("window.__hmSessionSets.length") == receipts_before_unsafe
            assert_canaries_absent(ADVERSARIAL_CANARIES, panel_flow.locator("body").inner_text())

        panel_flow.evaluate(
            """payload => {
              window.__hmCompileResult = structuredClone(payload);
              window.__hmCompileVersions = structuredClone(window.__hmVersions);
              window.__hmCompileVersions.result = 'human-mode-live-result/other';
            }""",
            result.model_dump(mode="json"),
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_hidden()
        assert panel_flow.locator("#statusText").inner_text() == (
            "This Human Mode extension and local app need the same version. Update or restart both, then try again."
        )
        assert panel_flow.evaluate("window.__hmSessionSets.length") == receipts_before_unsafe
        panel_flow.close()
        browser.close()

    screenshot_paths = (
        SCREENSHOTS / "09_live_adapter_source_highlight.png",
        SCREENSHOTS / "10_live_adapter_panel.png",
    )
    assert_canaries_absent_from_files(ADVERSARIAL_CANARIES, screenshot_paths)
    browser_error_total = sum(browser_errors.values())
    report = {
        "schema_version": "human-mode-live-adapter-smoke/1.2",
        "task": "HM-058",
        "status": "pass" if browser_error_total == 0 else "fail",
        "adapter_version": "0.4.0",
        "browser": f"Chromium {browser_version}",
        "harness": "serverless Chromium set_content execution of production content and side-panel scripts",
        "content_capture": "pass",
        "query_and_fragment_redaction": "pass",
        "field_value_capture": "none",
        "sensitive_control_handling": "pass",
        "backend_live_compilation": "pass",
        "semantic_verification": "pass",
        "read_only_authority": "pass",
        "source_highlighting": "pass",
        "choice_source_highlighting": "pass_exact_latest_captured_node_explicit_and_reversible",
        "source_highlight_drift": "pass_replaced_hidden_removed_or_duplicate_target_fails_before_mutation",
        "source_highlight_evidence": "privacy_safe_button_crop_only",
        "raw_page_values_retained_in_screenshots": False,
        "sidepanel_rendering": "pass",
        "offline_backend_stops_before_permission_or_capture": "pass",
        "loopback_service_address": "pass_http_localhost_or_127_0_0_1_only_noncanonical_numeric_forms_port_zero_and_remote_addresses_rejected",
        "runtime_negotiation": "pass_health_versions_capture_authority_and_selected_mode_before_permission_injection_or_capture",
        "content_protocol": "pass_current_v1_adapter_and_snapshot_status_verified_before_capture_stale_boolean_marker_cannot_win",
        "isolated_compile_contract": "pass_extension_v1_endpoint_and_versioned_request_response_envelopes",
        "version_mismatch_handling": "pass_fixed_public_message_preserves_current_result_and_stops_before_page_access",
        "unsafe_result_handling": "pass_action_authority_wrong_mode_wrong_source_wrong_compiler_privacy_drift_and_malformed_shape_rejected_before_render_or_receipt",
        "result_binding": "pass_mode_source_privacy_compiler_verification_extraction_warnings_and_render_fields_checked",
        "legacy_service_address": "pass_old_humanModeBackend_key_ignored",
        "raw_service_error_text": "pass_never_rendered_or_retained",
        "task_region_selection": "pass_one_clear_labelled_main_region",
        "scope_report": "pass_extension_side_counts_only",
        "page_chrome_links_inert_zero_size": "excluded",
        "ambiguous_unnamed_oversized_regions": "fail_closed",
        "ambiguous_control_groups": "fail_closed_before_snapshot",
        "semantic_id_stability": "pass_same_page_recapture_and_cross_mode",
        "graph_fingerprint": "pass_changes_with_emitted_semantics",
        "grouped_controls": "pass_radio_and_checkbox_one_decision",
        "group_required_semantics": "pass_minimum_and_exact_required_members",
        "browser_error_counts": browser_errors,
        "browser_error_total": browser_error_total,
        "adversarial_scope_fixtures": [
            "nav_heavy_with_header_search",
            "tied_forms",
            "unlabelled_control",
            "oversized_region",
            "smallest_supported_group",
            "labelled_form_role",
            "option_text_label_canary",
            "deep_source_and_context",
            "native_form_ownership",
            "duplicate_ids",
            "aria_label_region_goal",
            "hidden_descendant_text",
            "heading_limits",
            "hostile_highlight_ownership",
            "captured_highlight_replacement_drift",
            "captured_highlight_duplicate_selector_drift",
            "stale_panel_result_and_malformed_scope",
            "duplicate_aria_label_references",
            "open_shadow_task_controls",
            "duplicate_enabled_button_labels",
            "hidden_control_styles",
            "dynamic_required_state",
            "stable_radio_group_identity_and_choice_sources",
            "stable_checkbox_group_identity_and_choice_sources",
            "ambiguous_control_identity",
            "multiple_radio_groups_fail_closed",
            "composite_radio_fieldset_fails_closed",
            "long_prefix_radio_names_fail_closed",
            "whitespace_distinct_radio_names_fail_closed",
            "external_native_radio_peer_fails_closed",
            "radio_form_override_fails_closed",
            "unrelated_shadow_controls_do_not_block",
        ],
        "mv3_unpacked_sideload_runtime": "not_run",
        "mv3_unpacked_sideload_reason": "This focused smoke runs the production scripts in a serverless browser page. HM-041 owns the separate toolbar and installed side-panel journey.",
        "tracked_report": "evidence/live_adapter_smoke.json",
        "screenshot_visibility": "ignored_local_only",
        "screenshots": ["09_live_adapter_source_highlight.png", "10_live_adapter_panel.png"],
        "errors": [] if browser_error_total == 0 else ["browser_error_count_nonzero"],
    }
    assert_canaries_absent(ADVERSARIAL_CANARIES, report)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if browser_error_total:
        raise AssertionError("Browser errors were recorded by safe category and count.")
    print("PASS: scoped live capture, fail-closed fixtures, zero-value privacy, read-only compilation, source highlight, and side-panel rendering")


if __name__ == "__main__":
    main()
