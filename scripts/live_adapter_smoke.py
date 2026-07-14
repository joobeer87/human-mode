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
    "PROFILE_VALUE_CANARY",
    "PROFILE_OUTSIDE_VALUE_CANARY",
    "PROFILE_EXCLUDED_LIST_CANARY",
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


def verified_profile_fixture() -> dict[str, Any]:
    # Fixture-only references exercise browser validation and rendering; they are not server provenance evidence.
    return {
        "schema_version": "human-mode-supported-site-profile/1",
        "profile_id": "profile-narrowing-fixture",
        "profile_version": "1.0.0",
        "verifier_version": "human-mode-supported-profile-verifier/1",
        "verification_status": "verified",
        "page": {
            "origin": "https://profiles.humanmode.dev",
            "path": "/narrow/",
            "public_no_login": True,
        },
        "capture_plan": {
            "container": {"kind": "element-id", "value": "profileTask", "within": "main", "match": "exactly-one"},
            "anchors": [
                {"kind": "accessible-name", "value": "Request type", "match": "exactly-one"},
                {"kind": "accessible-name", "value": "Check details", "match": "exactly-one"},
            ],
            "allowed_text_kinds": ["paragraph"],
            "max_controls": 2,
        },
        "expected": {
            "scope_counts": {
                "regions_checked": 1,
                "main_areas_seen": 1,
                "region_candidates_considered": 1,
                "controls_checked": 2,
                "controls_left_out": 1,
            },
            "controls": [
                {
                    "accessible_name": "Request type", "tag": "select", "input_type": None,
                    "required": True, "disabled": False, "option_count": 2,
                    "option_labels": ["Personal", "Family"],
                },
                {
                    "accessible_name": "Check details", "tag": "button", "input_type": "submit",
                    "required": False, "disabled": False, "option_count": 0, "option_labels": [],
                },
            ],
            "grouped_decisions": [],
            "step_semantics_by_mode": {
                "clearstep": [
                    {
                        "title": "Request type", "source_accessible_name": "Request type", "required": True,
                        "risk": "low", "source_kind": "decision", "choice_count": 2,
                    },
                    {
                        "title": "Check details", "source_accessible_name": "Check details", "required": False,
                        "risk": "medium", "source_kind": "action", "choice_count": 0,
                    },
                ],
            },
        },
        "supported_modes": ["clearstep"],
        "checked_at": "2026-07-14T00:00:00Z",
        "expires_at": "2026-07-20T00:00:00Z",
        "fingerprint_id": "profile-narrowing-fixture-2026-07-14",
        "fallback_reason": "This page changed or the test expired. Check the draft against the website.",
        "provenance": {
            "evidence_task_id": "HM-046",
            "migration_task_id": "HM-059",
            "retained_evidence": "public-counts-and-status-only",
            "evidence_refs": ["evidence/profile-fixture-history.json"],
            "verification_evidence_refs": [
                "evidence/profile-fixture-preflight.json",
                "evidence/profile-fixture-extension.json",
            ],
            "migration_sources": [
                {"kind": "repository-file", "reference": "browser_extension/content.js"},
            ],
            "derivation": "profile-aware-preflight-and-extension",
        },
        "claims": {
            "website_approved": False,
            "website_endorsed": False,
            "website_manifest_backed": False,
        },
    }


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
    assert set(capture) == {"ok", "snapshot", "scope", "profile"}
    assert capture["profile"] == {
        "status": "none",
        "profile_id": None,
        "profile_version": None,
        "verifier_version": None,
        "fingerprint": None,
        "reason": "no-profile",
    }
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
    pending_profile = json.loads(
        (ROOT / "static" / "profiles" / "bank-of-canada-currency-converter.json").read_text(encoding="utf-8")
    )
    verified_profile = verified_profile_fixture()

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
            "protocol": "human-mode-content/2",
            "adapter": "human-mode-live-adapter/0.4",
            "snapshot": "human-mode-live-page/0.4",
        }
        content_status = page.evaluate(
            """() => new Promise((resolve) => {
              window.__hmMessageListener({type:'HM_STATUS_V2'}, null, resolve);
            })"""
        )
        assert content_status == {
            "ok": True,
            "protocol": "human-mode-content/2",
            "adapter": "human-mode-live-adapter/0.4",
            "snapshot": "human-mode-live-page/0.4",
        }
        assert page.evaluate(
            """() => {
              let responseCalled = false;
              const returned = window.__hmMessageListener(
                {type:'HM_CAPTURE_PAGE_V1'}, null, () => { responseCalled = true; }
              );
              return {returned, responseCalled};
            }"""
        ) == {"returned": False, "responseCalled": False}
        capture: dict[str, Any] = page.evaluate(
            """() => new Promise((resolve) => {
              window.__hmMessageListener({type:'HM_CAPTURE_PAGE_V2', profiles:[], mode:'clearstep'}, null, resolve);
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
        presentation_results = {
            presentation_mode.value: compile_live_page(
                LiveCompileRequest(
                    page=LivePageSnapshot.model_validate(snapshot),
                    mode=presentation_mode,
                    user_goal="Apply for a reduced-fee recreation pass",
                    prefer_live_ai=False,
                )
            ).model_dump(mode="json")
            for presentation_mode in (Mode.FOCUS, Mode.TRUST)
        }
        assert all(
            compiled["read_only"] is True
            and compiled["privacy"]["values_transmitted"] is False
            and all(step["action_id"] is None for step in compiled["steps"])
            for compiled in presentation_results.values()
        )

        profile_page = browser.new_page(viewport={"width": 1000, "height": 800}, device_scale_factor=1)
        watch_browser_errors(profile_page, browser_errors, "fixture")
        profile_page.route(
            "https://profiles.humanmode.dev/narrow/",
            lambda route: route.fulfill(
                status=200,
                content_type="text/html",
                body=(SCOPE_FIXTURES / "profile_narrowing.html").read_text(encoding="utf-8"),
            ),
        )
        profile_page.goto("https://profiles.humanmode.dev/narrow/", wait_until="load")
        profile_page.evaluate(
            """() => {
              Date.now = () => Date.parse('2026-07-15T12:00:00Z');
              window.__HUMAN_MODE_LIVE_ADAPTER__ = true;
              window.chrome = {
                runtime: { onMessage: { addListener(fn) { window.__hmMessageListener = fn; } } }
              };
            }"""
        )
        profile_page.add_script_tag(content=content_js)

        generic_profile_capture: dict[str, Any] = profile_page.evaluate(
            "window.__HumanModeLiveTest.captureTaskRegion([], 'clearstep')"
        )
        assert generic_profile_capture["ok"] is True
        assert generic_profile_capture["profile"]["status"] == "none"
        assert generic_profile_capture["scope"]["controls_checked"] == 3
        assert generic_profile_capture["scope"]["controls_left_out"] == 0
        generic_profile_serialized = json.dumps(generic_profile_capture["snapshot"])
        assert "PROFILE_EXCLUDED_LIST_CANARY" in generic_profile_serialized
        assert "outsideProfile" in generic_profile_serialized
        assert "PROFILE_VALUE_CANARY" not in generic_profile_serialized
        assert "PROFILE_OUTSIDE_VALUE_CANARY" not in generic_profile_serialized

        profile_capture: dict[str, Any] = profile_page.evaluate(
            "profile => window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep')",
            verified_profile,
        )
        assert profile_capture["ok"] is True
        assert profile_capture["scope"] == verified_profile["expected"]["scope_counts"]
        assert profile_capture["profile"] == {
            "status": "matched",
            "profile_id": verified_profile["profile_id"],
            "profile_version": verified_profile["profile_version"],
            "verifier_version": verified_profile["verifier_version"],
            "fingerprint": profile_capture["profile"]["fingerprint"],
            "reason": "profile-matched",
        }
        assert re.fullmatch(r"[0-9a-f]{16}", profile_capture["profile"]["fingerprint"])
        profile_serialized = json.dumps(profile_capture["snapshot"])
        assert "PROFILE_EXCLUDED_LIST_CANARY" not in profile_serialized
        assert "outsideProfile" not in profile_serialized
        assert_canaries_absent(ADVERSARIAL_CANARIES, profile_capture["snapshot"])

        profile_result = compile_fixture_through_api(
            api_client,
            profile_capture["snapshot"],
            "Check these details",
        )
        assert [step["title"] for step in profile_result["steps"]] == ["Request type", "Check details"]
        assert [choice["label"] for choice in profile_result["steps"][0]["choices"]] == ["Personal", "Family"]
        assert all(step["source_refs"] for step in profile_result["steps"])
        assert [
            step["source_refs"][0]["locator"] for step in profile_result["steps"]
        ] == [
            step["metadata"]["source_selector"] for step in profile_result["steps"]
        ]

        verified_recheck = profile_page.evaluate(
            """payload => window.__HumanModeLiveTest.verifyProfile(
              payload.profile, 'clearstep', payload.fingerprint
            )""",
            {"profile": verified_profile, "fingerprint": profile_capture["profile"]["fingerprint"]},
        )
        assert verified_recheck == {"ok": True, "profile": profile_capture["profile"]}
        profile_page.evaluate("document.querySelector('#profileName').required = false")
        drifted_recheck = profile_page.evaluate(
            """payload => window.__HumanModeLiveTest.verifyProfile(
              payload.profile, 'clearstep', payload.fingerprint
            )""",
            {"profile": verified_profile, "fingerprint": profile_capture["profile"]["fingerprint"]},
        )
        assert drifted_recheck == {
            "ok": True,
            "profile": {
                "status": "drifted",
                "profile_id": verified_profile["profile_id"],
                "profile_version": verified_profile["profile_version"],
                "verifier_version": verified_profile["verifier_version"],
                "fingerprint": None,
                "reason": "profile_recheck_changed",
            },
        }
        profile_page.evaluate("document.querySelector('#profileName').required = true")

        profile_page.evaluate("document.querySelector('#profileName').options[1].textContent = 'Household'")
        changed_label_recheck = profile_page.evaluate(
            """payload => window.__HumanModeLiveTest.verifyProfile(
              payload.profile, 'clearstep', payload.fingerprint
            )""",
            {"profile": verified_profile, "fingerprint": profile_capture["profile"]["fingerprint"]},
        )
        assert changed_label_recheck["profile"]["status"] == "drifted"
        assert changed_label_recheck["profile"]["reason"] == "profile_recheck_changed"
        profile_page.evaluate("document.querySelector('#profileName').options[1].textContent = 'Family'")

        profile_page.evaluate(
            """() => {
              const select = document.querySelector('#profileName');
              select.insertBefore(select.options[1], select.options[0]);
            }"""
        )
        reordered_label_recheck = profile_page.evaluate(
            """payload => window.__HumanModeLiveTest.verifyProfile(
              payload.profile, 'clearstep', payload.fingerprint
            )""",
            {"profile": verified_profile, "fingerprint": profile_capture["profile"]["fingerprint"]},
        )
        assert reordered_label_recheck["profile"]["status"] == "drifted"
        assert reordered_label_recheck["profile"]["reason"] == "profile_recheck_changed"
        profile_page.evaluate(
            """() => {
              const select = document.querySelector('#profileName');
              select.insertBefore(select.options[1], select.options[0]);
            }"""
        )

        profile_page.evaluate("document.querySelector('main').id = 'profileAncestor'")
        ancestor_profile = json.loads(json.dumps(verified_profile))
        ancestor_profile["capture_plan"]["container"]["value"] = "profileAncestor"
        ancestor_capture = profile_page.evaluate(
            "profile => window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep')",
            ancestor_profile,
        )
        assert ancestor_capture["ok"] is True
        assert ancestor_capture["profile"]["status"] == "drifted"
        assert ancestor_capture["profile"]["reason"] == "profile_container_outside_safe_region"
        assert ancestor_capture["scope"]["controls_checked"] == 3
        profile_page.evaluate("document.querySelector('main').removeAttribute('id')")

        duplicate_id_capture = profile_page.evaluate(
            """profile => {
              const duplicate = document.createElement('span');
              duplicate.id = 'profileTask';
              document.querySelector('#profileTask').append(duplicate);
              const result = window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep');
              duplicate.remove();
              return result;
            }""",
            verified_profile,
        )
        assert duplicate_id_capture["ok"] is True
        assert duplicate_id_capture["profile"]["status"] == "drifted"
        assert duplicate_id_capture["profile"]["reason"] == "profile_container_changed"

        expired_profile = json.loads(json.dumps(verified_profile))
        expired_profile["checked_at"] = "2026-06-01T00:00:00Z"
        expired_profile["expires_at"] = "2026-06-08T00:00:00Z"
        expired_capture = profile_page.evaluate(
            "profile => window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep')",
            expired_profile,
        )
        assert expired_capture["ok"] is True
        assert expired_capture["profile"]["status"] == "none"
        assert expired_capture["scope"]["controls_checked"] == 3

        profile_page.evaluate("history.replaceState(null, '', '/narrow/changed')")
        wrong_path_capture = profile_page.evaluate(
            "profile => window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep')",
            verified_profile,
        )
        assert wrong_path_capture["ok"] is True
        assert wrong_path_capture["profile"]["status"] == "none"
        profile_page.evaluate("history.replaceState(null, '', '/narrow/')")

        raw_selector_profile = json.loads(json.dumps(verified_profile))
        raw_selector_profile["capture_plan"]["container"]["kind"] = "css-selector"
        assert profile_page.evaluate(
            "profile => window.__HumanModeLiveTest.captureTaskRegion([profile], 'clearstep')",
            raw_selector_profile,
        ) == {"ok": False, "code": "invalid_profile_registry"}

        invalid_profile_variants: list[dict[str, Any]] = []
        for origin in (
            "https://example.com", "https://sub.example.com",
            "https://example.net", "https://sub.example.net",
            "https://example.org", "https://sub.example.org",
            "https://example.edu", "https://sub.example.edu",
            "https://profiles.humanmode.dev:8443", "https://profíles.humanmode.dev",
            "https://profiles.humanmode.dev.",
            "https://profiles..humanmode.dev", "https://-profiles.humanmode.dev",
            "https://profiles-.humanmode.dev",
        ):
            candidate = json.loads(json.dumps(verified_profile))
            candidate["page"]["origin"] = origin
            invalid_profile_variants.append(candidate)
        for checked_at in ("0000-01-01T00:00:00Z", "2026-02-30T00:00:00Z", "2026-07-14T24:00:00Z"):
            candidate = json.loads(json.dumps(verified_profile))
            candidate["checked_at"] = checked_at
            invalid_profile_variants.append(candidate)
        for path in ("/naïve/", "/narrow//changed", "/narrow/%63hanged"):
            candidate = json.loads(json.dumps(verified_profile))
            candidate["page"]["path"] = path
            invalid_profile_variants.append(candidate)
        for reference in (
            "evidence/profile%2ffixture.json", "evidence/profile//fixture.json",
            "evidence/profile fixture.json", "evidence/profile.json?raw=1",
            "evidence/profile.json#part", "evidence\\profile.json",
        ):
            candidate = json.loads(json.dumps(verified_profile))
            candidate["provenance"]["evidence_refs"][0] = reference
            invalid_profile_variants.append(candidate)
        for reference in (
            "browser_extension\\content.js", "browser_extension/content.js?raw=1",
            "browser_extension/content.js#part", "browser_extension/%63ontent.js",
            "browser_extension//content.js", "browser_extension/../content.js",
        ):
            candidate = json.loads(json.dumps(verified_profile))
            candidate["provenance"]["migration_sources"][0]["reference"] = reference
            invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["provenance"]["verification_evidence_refs"][0] = candidate["provenance"]["evidence_refs"][0]
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["provenance"]["migration_sources"].append(
            json.loads(json.dumps(candidate["provenance"]["migration_sources"][0]))
        )
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["expected"]["grouped_decisions"] = [
            {"accessible_name": "Choices", "kind": "radio", "required": False, "choice_count": 2},
        ]
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["expected"]["controls"][0]["disabled"] = True
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["expected"]["controls"][1]["tag"] = "a"
        candidate["expected"]["controls"][1]["input_type"] = None
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["expected"]["controls"][0]["option_labels"] = ["Personal", "Personal"]
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["expected"]["controls"][0]["option_labels"] = ["Personal"]
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["capture_plan"]["anchors"][0]["value"] = "request type"
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["capture_plan"]["anchors"][1]["value"] = "Request type"
        invalid_profile_variants.append(candidate)
        candidate = json.loads(json.dumps(verified_profile))
        candidate["profile_version"] = "1." + ("0" * 31)
        invalid_profile_variants.append(candidate)
        for candidate in invalid_profile_variants:
            assert profile_page.evaluate(
                "profile => window.__HumanModeLiveTest.validSupportedProfile(profile)", candidate
            ) is False

        duplicate_fingerprint = json.loads(json.dumps(verified_profile))
        duplicate_fingerprint["profile_id"] = "profile-narrowing-fixture-two"
        duplicate_fingerprint["page"] = {
            "origin": "https://profiles-two.humanmode.dev",
            "path": "/narrow-two/",
            "public_no_login": True,
        }
        assert profile_page.evaluate(
            "profiles => window.__HumanModeLiveTest.captureTaskRegion(profiles, 'clearstep')",
            [verified_profile, duplicate_fingerprint],
        ) == {"ok": False, "code": "invalid_profile_registry"}
        profile_page.close()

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
                    snapshot: 'human-mode-live-page/0.4', result: 'human-mode-live-result/0.4',
                    profiles: 'human-mode-supported-profiles/1'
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
              if (String(url).endsWith('/api/extension/v1/profiles')) {
                return {
                  ok: true,
                  status: 200,
                  headers: {get: () => null},
                  json: async () => structuredClone(window.__hmProfileEnvelope)
                };
              }
              throw new Error('Unexpected side-panel fetch');
            };
            void 0;
            """
        )
        panel.evaluate(
            "profiles => { window.__hmProfileEnvelope = {schema_version:'human-mode-supported-profiles/1', profiles}; }",
            [pending_profile, verified_profile],
        )
        panel.add_script_tag(content=panel_js)
        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": result.model_dump(mode="json"), "scope": capture["scope"]},
        )
        panel.locator("#resultPanel").wait_for(state="visible")
        assert panel.locator("#resultGoal").inner_text() == "Apply for a reduced-fee recreation pass"
        assert panel.locator(".step-card:visible").count() == 1
        assert panel.locator("#stepProgress").inner_text() == f"Step 1 of {len(result.steps)}"
        first_step_help = panel.locator(".step-card:visible").inner_text()
        assert result.steps[0].title in first_step_help
        assert result.steps[0].prompt in first_step_help
        for choice in result.steps[0].choices:
            assert choice.label in first_step_help
        if result.steps[0].consequence:
            assert result.steps[0].consequence in first_step_help
        trust_label = panel.locator("#verifiedPill").text_content()
        assert trust_label == "Made-up example — draft to check", f"unexpected live trust label: {trust_label!r}"
        assert panel.locator("#trustNote").text_content() == "Made-up example. It is not a public website test."
        proof = panel.locator("#proofStrip").inner_text()
        assert "0 field values read" in proof
        assert "0 website actions used" in proof
        for tag_selector in (".goal-field small", ".compiler-rail b"):
            assert panel.locator(tag_selector).count() > 0, f"missing meaningful tag: {tag_selector}"
            tag_size = panel.locator(tag_selector).first.evaluate("element => parseFloat(getComputedStyle(element).fontSize)")
            assert tag_size >= 12, f"meaningful tag is too small: {tag_selector}={tag_size}px"
        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": presentation_results["focus"], "scope": capture["scope"]},
        )
        for tag_selector in (".kind-tag", ".required-tag", ".optional-tag", ".risk-tag"):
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
        pending_semantics = pending_profile["expected"]["step_semantics_by_mode"]["clearstep"]
        pending_controls = {
            control["accessible_name"]: control for control in pending_profile["expected"]["controls"]
        }
        pending_exact_result = {
            "mode": "clearstep",
            "source_url": f'{pending_profile["page"]["origin"]}{pending_profile["page"]["path"]}',
            "read_only": True,
            "verification": {"passed": True},
            "steps": [
                {
                    "title": semantic["title"],
                    "required": semantic["required"],
                    "risk": semantic["risk"],
                    "action_id": None,
                    "choices": [
                        {"label": label}
                        for label in pending_controls[semantic["source_accessible_name"]]["option_labels"]
                    ],
                    "metadata": {
                        "source_kind": semantic["source_kind"],
                        "read_only": True,
                        "source_selector": f"#pending-source-{index}",
                    },
                    "source_refs": [{
                        "source_type": "page",
                        "locator": f"#pending-source-{index}",
                        "label": semantic["source_accessible_name"],
                        "excerpt": semantic["source_accessible_name"],
                    }],
                }
                for index, semantic in enumerate(pending_semantics)
            ],
        }
        panel.evaluate(
            """payload => {
              window.__hmProfileScope = structuredClone(payload.scope);
              window.__hmProfileResult = structuredClone(payload.result);
              window.__hmProfileEvidence = structuredClone(payload.evidence);
              window.__hmProfileNow = Date.parse('2026-07-15T12:00:00Z');
              window.__hmPendingScope = structuredClone(payload.pendingScope);
              window.__hmPendingResult = structuredClone(payload.pendingResult);
              window.__hmPendingEvidence = {
                status: 'matched',
                profile_id: payload.pending.profile_id,
                profile_version: payload.pending.profile_version,
                verifier_version: payload.pending.verifier_version,
                fingerprint: '0123456789abcdef',
                reason: 'profile-matched'
              };
            }""",
            {
                "scope": profile_capture["scope"],
                "result": profile_result,
                "evidence": profile_capture["profile"],
                "pending": pending_profile,
                "pendingScope": pending_profile["expected"]["scope_counts"],
                "pendingResult": pending_exact_result,
            },
        )
        assert panel.evaluate(
            """() => window.HumanModePanel.trustLabelFor(
              window.__hmProfileResult.source_url,
              window.__hmProfileScope,
              window.__hmProfileResult.source_url,
              window.__hmProfileResult,
              window.__hmProfileEvidence,
              window.__hmProfileNow
            )"""
        ) == "Tested on July 14, 2026 — draft to check"
        assert panel.evaluate(
            """() => window.HumanModePanel.trustNoteFor(
              window.__hmProfileResult.source_url,
              window.__hmProfileScope,
              window.__hmProfileResult.source_url,
              window.__hmProfileResult,
              window.__hmProfileEvidence,
              window.__hmProfileNow
            )"""
        ) == "Human Mode tested this exact page on July 14, 2026. Not approved by this website."
        trust_downgrades = panel.evaluate(
            """() => {
              const label = (candidate, scope = window.__hmProfileScope, source = window.__hmProfileResult.source_url,
                captured = window.__hmProfileResult.source_url, evidence = window.__hmProfileEvidence,
                now = window.__hmProfileNow) => window.HumanModePanel.trustLabelFor(
                  source, scope, captured, candidate, evidence, now
                );
              const mutate = (fn) => {
                const candidate = structuredClone(window.__hmProfileResult);
                fn(candidate);
                return label(candidate);
              };
              return {
                title: mutate((candidate) => { candidate.steps[0].title = 'Changed title'; }),
                required: mutate((candidate) => { candidate.steps[0].required = false; }),
                risk: mutate((candidate) => { candidate.steps[0].risk = 'high'; }),
                sourceKind: mutate((candidate) => { candidate.steps[0].metadata.source_kind = 'information'; }),
                changedChoice: mutate((candidate) => { candidate.steps[0].choices[1].label = 'Household'; }),
                reorderedChoices: mutate((candidate) => { candidate.steps[0].choices.reverse(); }),
                sourceName: mutate((candidate) => {
                  candidate.steps[0].source_refs[0].label = 'Changed source';
                }),
                sourceLocator: mutate((candidate) => { candidate.steps[0].source_refs[0].locator = '#changed'; }),
                selector: mutate((candidate) => { candidate.steps[0].metadata.source_selector = '#changed'; }),
                action: mutate((candidate) => { candidate.steps[0].action_id = 'not-read-only'; }),
                scope: label(window.__hmProfileResult, {...window.__hmProfileScope, controls_left_out: 2}),
                sourceQuery: label(
                  window.__hmProfileResult,
                  window.__hmProfileScope,
                  `${window.__hmProfileResult.source_url}?ignored=yes`,
                  window.__hmProfileResult.source_url
                ),
                capturedPath: label(
                  window.__hmProfileResult,
                  window.__hmProfileScope,
                  window.__hmProfileResult.source_url,
                  `${window.__hmProfileResult.source_url}changed`
                ),
                expired: label(
                  window.__hmProfileResult,
                  window.__hmProfileScope,
                  window.__hmProfileResult.source_url,
                  window.__hmProfileResult.source_url,
                  window.__hmProfileEvidence,
                  Date.parse('2026-07-20T00:00:00Z')
                ),
                drifted: label(
                  window.__hmProfileResult,
                  window.__hmProfileScope,
                  window.__hmProfileResult.source_url,
                  window.__hmProfileResult.source_url,
                  {...window.__hmProfileEvidence, status:'drifted', fingerprint:null, reason:'profile_recheck_changed'}
                ),
                noEvidence: label(
                  window.__hmProfileResult,
                  window.__hmProfileScope,
                  window.__hmProfileResult.source_url,
                  window.__hmProfileResult.source_url,
                  null
                )
              };
            }"""
        )
        assert set(trust_downgrades.values()) == {"Untested page — draft to check"}
        assert panel.evaluate(
            """() => window.HumanModePanel.trustLabelFor(
              window.__hmPendingResult.source_url,
              window.__hmPendingScope,
              window.__hmPendingResult.source_url,
              window.__hmPendingResult,
              window.__hmPendingEvidence,
              window.__hmProfileNow
            )"""
        ) == "Untested page — draft to check"
        assert panel.evaluate(
            """() => window.HumanModePanel.trustLabelFor(
              'https://catalog.loc.gov/',
              {regions_checked:1,controls_checked:1,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1}
            )"""
        ) == "Untested page — draft to check"
        panel.evaluate(
            """() => window.HumanModePanel.renderResult(
              window.__hmProfileResult,
              window.__hmProfileScope,
              window.__hmProfileResult.source_url,
              window.__hmProfileEvidence,
              window.__hmProfileNow
            )"""
        )
        assert panel.locator("#verifiedPill").text_content() == "Tested on July 14, 2026 — draft to check"
        assert panel.locator("#trustNote").text_content() == "Human Mode tested this exact page on July 14, 2026. Not approved by this website."
        assert panel.evaluate("window.HumanModePanel.isCountOnlyScope({regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1})") is True
        assert panel.evaluate("window.HumanModePanel.isCountOnlyScope({regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1,selector:'#private'})") is False

        mode_descriptions: dict[str, str] = {}
        for presentation_mode, presentation_result in presentation_results.items():
            panel.evaluate(
                "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
                {"result": presentation_result, "scope": capture["scope"]},
            )
            assert panel.locator("#resultPanel").get_attribute("data-mode") == presentation_mode
            assert panel.locator(".step-card:visible").count() == len(presentation_result["steps"])
            assert panel.locator("#stepProgress").is_hidden()
            assert panel.locator("#readStepButton").is_hidden()
            assert panel.locator("#stepBackButton").is_hidden()
            visible_steps = panel.locator(".step-card:visible").evaluate_all(
                """cards => cards.map(card => ({
                  position: Number(card.dataset.stepPosition),
                  title: card.querySelector('h3')?.textContent || '',
                  badge: getComputedStyle(card, '::before').content
                    .replace(/^["']/, '').replace(/["']$/, '')
                })).sort((left, right) => left.position - right.position)"""
            )
            assert visible_steps == [
                {"position": index + 1, "title": step["title"], "badge": str(index + 1)}
                for index, step in enumerate(presentation_result["steps"])
            ]
            mode_descriptions[presentation_mode] = panel.locator("#modeDescription").inner_text()
            if presentation_mode == "focus":
                assert panel.locator(".focus-group").count() in (1, 2)
                focus_group_titles = panel.locator(".focus-group-title").all_inner_texts()
                assert focus_group_titles
                assert set(focus_group_titles).issubset({"Start here", "More from this page"})
                assert panel.locator(".trust-group").count() == 0
            else:
                assert panel.locator(".focus-group").count() == 0
                assert panel.locator(".trust-group").count() in (1, 2, 3)
                trust_group_titles = panel.locator(".trust-group-title").all_inner_texts()
                assert trust_group_titles
                assert set(trust_group_titles).issubset({"Check first", "What could happen", "Other page items"})
                for index, step in enumerate(presentation_result["steps"]):
                    if step["metadata"].get("source_kind") != "action":
                        continue
                    action_meta = panel.locator(f'.step-card[data-step-position="{index + 1}"] .step-meta').inner_text()
                    action_meta_folded = action_meta.casefold()
                    assert "optional" not in action_meta_folded
                    assert "on original website" in action_meta_folded, (
                        f"action step is missing its location label: {action_meta!r}"
                    )
        assert mode_descriptions == {
            "focus": "Start with the main page items. Supporting details stay visible below.",
            "trust": "See what needs attention, what the page asks for, and what could happen.",
        }
        trust_request_result = json.loads(json.dumps(presentation_results["trust"]))
        trust_request_result["steps"][0]["data_disclosed"] = ["a bounded review detail"]
        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": trust_request_result, "scope": capture["scope"]},
        )
        first_trust_requests = panel.locator(
            '.step-card[data-step-position="1"] .trust-page-request'
        )
        assert first_trust_requests.all_inner_texts() == [
            "This page asks for: a bounded review detail."
        ]
        trust_request_copy = first_trust_requests.inner_text().casefold()
        assert " sent" not in trust_request_copy
        assert " shared" not in trust_request_copy

        responsive_results = {
            "clearstep": result.model_dump(mode="json"),
            **presentation_results,
        }
        for presentation_mode, presentation_result in responsive_results.items():
            panel.evaluate(
                "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
                {"result": presentation_result, "scope": capture["scope"]},
            )
            for panel_width in (430, 350, 320):
                panel.set_viewport_size({"width": panel_width, "height": 980})
                assert panel.evaluate(
                    "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
                ), f"{presentation_mode} overflowed at {panel_width}px"
                undersized_text = panel.evaluate(
                    """() => [...document.querySelectorAll('body *')].filter((element) => {
                      const style = getComputedStyle(element);
                      if (style.display === 'none' || style.visibility === 'hidden') return false;
                      return [...element.childNodes].some(
                        (node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim()
                      );
                    }).map((element) => ({
                      tag: element.tagName,
                      className: element.className,
                      text: element.textContent.trim().slice(0, 80),
                      size: parseFloat(getComputedStyle(element).fontSize)
                    })).filter((item) => item.size < 12)"""
                )
                assert undersized_text == [], (
                    f"{presentation_mode} has meaningful text below 12px at {panel_width}px: {undersized_text}"
                )

        panel.evaluate(
            "payload => window.HumanModePanel.renderResult(payload.result, payload.scope)",
            {"result": result.model_dump(mode="json"), "scope": capture["scope"]},
        )
        panel.emulate_media(reduced_motion="reduce")
        reduced_motion = panel.evaluate(
            """() => ({
              resultAnimation: getComputedStyle(document.querySelector('#resultPanel')).animationName,
              resultAnimationDuration: getComputedStyle(document.querySelector('#resultPanel')).animationDuration,
              compileTransition: getComputedStyle(document.querySelector('#compileButton')).transitionDuration
            })"""
        )
        assert reduced_motion["resultAnimation"] == "none"
        assert set(reduced_motion["resultAnimationDuration"].split(", ")) == {"0s"}
        assert set(reduced_motion["compileTransition"].split(", ")) == {"0s"}
        panel.emulate_media(reduced_motion="no-preference")
        panel.set_viewport_size({"width": 430, "height": 980})
        panel.wait_for_timeout(450)
        panel.screenshot(path=str(SCREENSHOTS / "10_live_adapter_panel.png"), full_page=True)

        panel_flow = browser.new_page(viewport={"width": 430, "height": 980}, device_scale_factor=1)
        watch_browser_errors(panel_flow, browser_errors, "panel_flow")
        panel_flow.set_content(sidepanel_html, wait_until="load")
        panel_flow.add_style_tag(content=css)
        panel_flow.evaluate(
            """
            window.__hmMessages = [];
            Date.now = () => Date.parse('2026-07-15T12:00:00Z');
            window.__hmEvents = [];
            window.__hmFetchUrls = [];
            window.__hmStorageGets = [];
            window.__hmStorageSets = [];
            window.__hmSessionSets = [];
            window.__hmHealthOk = true;
            window.__hmHealthFetchCount = 0;
            window.__hmCapabilityFetchCount = 0;
            window.__hmProfileFetchCount = 0;
            window.__hmCompileFetchCount = 0;
            window.__hmPermissionChecks = 0;
            window.__hmPermissionRequests = 0;
            window.__hmScriptExecutions = 0;
            window.__hmCaptureCalls = 0;
            window.__hmCaptureResponse = null;
            window.__hmCompileResult = null;
            window.__hmCompileVersions = null;
            window.__hmVerifyResponse = null;
            window.__hmLastCapabilityRequest = null;
            window.__hmLastCaptureMessage = null;
            window.__hmLastVerifyMessage = null;
            window.__hmLastCompileRequest = null;
            window.__hmFetchOptions = {};
            window.__hmSpeechVoices = [{
              name: 'Human Mode local test voice', lang: 'en-CA', localService: true,
              default: true, voiceURI: 'human-mode-local-test'
            }];
            window.__hmSpeech = {spoken: [], cancelCount: 0, active: null, voiceListeners: []};
            Object.defineProperty(window, 'SpeechSynthesisUtterance', {
              configurable: true,
              value: class {
                constructor(text = '') {
                  this.text = String(text);
                  this.lang = '';
                  this.voice = null;
                  this.rate = 1;
                  this.pitch = 1;
                  this.onstart = null;
                  this.onend = null;
                  this.onerror = null;
                }
              }
            });
            Object.defineProperty(window, 'speechSynthesis', {
              configurable: true,
              value: {
                getVoices: () => window.__hmSpeechVoices,
                speak: (utterance) => {
                  window.__hmSpeech.spoken.push(utterance.text);
                  window.__hmSpeech.active = utterance;
                  utterance.onstart?.();
                },
                cancel: () => {
                  window.__hmSpeech.cancelCount += 1;
                  window.__hmSpeech.active = null;
                },
                addEventListener: (type, listener) => {
                  if (type === 'voiceschanged') window.__hmSpeech.voiceListeners.push(listener);
                },
                removeEventListener: (type, listener) => {
                  if (type === 'voiceschanged') {
                    window.__hmSpeech.voiceListeners = window.__hmSpeech.voiceListeners.filter(
                      (candidate) => candidate !== listener
                    );
                  }
                },
              }
            });
            window.__hmVersions = {
              api: 'human-mode-extension-api/1',
              adapter: 'human-mode-live-adapter/0.4',
              snapshot: 'human-mode-live-page/0.4',
              result: 'human-mode-live-result/0.4',
              profiles: 'human-mode-supported-profiles/1'
            };
            window.__hmHealth = {
              status: 'ok', service: 'human-mode-extension', api_version: 'human-mode-extension-api/1',
              transport: 'loopback', read_only: true
            };
            window.__hmContentStatus = {
              ok: true,
              protocol: 'human-mode-content/2',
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
                  if (message.type === 'HM_STATUS_V2') {
                    window.__hmEvents.push('content-status');
                    return structuredClone(window.__hmContentStatus);
                  }
                  if (message.type === 'HM_CAPTURE_PAGE_V2') {
                    window.__hmCaptureCalls += 1;
                    window.__hmEvents.push('capture');
                    window.__hmLastCaptureMessage = structuredClone(message);
                    return window.__hmCaptureResponse;
                  }
                  if (message.type === 'HM_VERIFY_PROFILE_V2') {
                    window.__hmEvents.push('profile-verify');
                    window.__hmLastVerifyMessage = structuredClone(message);
                    if (window.__hmVerifyResponse) return structuredClone(window.__hmVerifyResponse);
                    return {
                      ok: true,
                      profile: {
                        status: 'none', profile_id: null, profile_version: null,
                        verifier_version: null, fingerprint: null, reason: 'no-profile'
                      }
                    };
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
              window.__hmFetchOptions[target.split('/').at(-1)] = structuredClone(options);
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
              if (target.endsWith('/api/extension/v1/profiles')) {
                window.__hmProfileFetchCount += 1;
                window.__hmEvents.push('profiles');
                return {
                  ok: true,
                  status: 200,
                  headers: {get: () => window.__hmProfileContentLength || null},
                  json: async () => structuredClone(window.__hmProfileEnvelope)
                };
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
        panel_flow.evaluate(
            """profiles => {
              window.__hmProfileEnvelope = {schema_version:'human-mode-supported-profiles/1', profiles};
              window.__hmGoodProfileEnvelope = structuredClone(window.__hmProfileEnvelope);
            }""",
            [pending_profile, verified_profile],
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
                "profiles": "human-mode-supported-profiles/1",
            }
        }
        assert all(
            options.get("redirect") == "error"
            for options in panel_flow.evaluate("Object.values(window.__hmFetchOptions)")
        )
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
            "health", "capabilities", "profiles", "permission-check", "inject", "content-status", "capture",
            "compile", "profile-verify",
        ]
        assert panel_flow.evaluate("window.__hmLastCompileRequest.versions") == panel_flow.evaluate("window.__hmVersions")
        assert panel_flow.evaluate("window.__hmFetchOptions.compile.redirect") == "error"
        assert panel_flow.evaluate("window.__hmLastCompileRequest.request.mode") == "clearstep"
        assert panel_flow.evaluate("window.__hmLastCompileRequest.request.page.schema_version") == "human-mode-live-page/0.4"
        assert set(panel_flow.evaluate("Object.keys(window.__hmLastCompileRequest.request).sort()")) == {"page", "mode", "user_goal"}
        assert panel_flow.evaluate("window.__hmLastCaptureMessage.mode") == "clearstep"
        assert panel_flow.evaluate("window.__hmLastCaptureMessage.profiles.length") == 2
        assert panel_flow.evaluate("window.__hmLastVerifyMessage") == {
            "type": "HM_VERIFY_PROFILE_V2",
            "profile": None,
            "mode": "clearstep",
            "fingerprint": None,
        }
        assert panel_flow.evaluate("window.__hmSessionSets.length") == 1
        assert panel_flow.locator("#resultPanel").get_attribute("data-mode") == "clearstep"
        assert panel_flow.locator("#modeDescription").inner_text() == (
            "One page item at a time. Use Back and Next to review the whole path."
        )
        assert panel_flow.locator(".step-card:visible").count() == 1
        assert panel_flow.locator("#stepProgress").inner_text() == f"Step 1 of {len(result.steps)}"
        assert panel_flow.locator("#stepBackButton").is_disabled()
        assert "Next" in panel_flow.locator("#stepNextButton").inner_text()

        # Narration must use only the local browser voice, include every visible instruction, and remain optional.
        first_visible_help = panel_flow.locator(".step-card:visible").inner_text()
        speech_fetches_before = panel_flow.evaluate("window.__hmFetchUrls.length")
        speech_messages_before = panel_flow.evaluate("window.__hmMessages.length")
        speech_start = panel_flow.evaluate("window.__hmSpeech.spoken.length")
        speech_cancel_before_completion = panel_flow.evaluate("window.__hmSpeech.cancelCount")
        panel_flow.locator("#readStepButton").click()
        assert panel_flow.evaluate("window.__hmSpeech.spoken.length") == speech_start + 1
        assert panel_flow.evaluate("window.__hmSpeech.active.voice.localService") is True
        completed_chunks = panel_flow.evaluate(
            """() => {
              let completed = 0;
              while (window.__hmSpeech.active && completed < 100) {
                const utterance = window.__hmSpeech.active;
                window.__hmSpeech.active = null;
                utterance.onend?.();
                completed += 1;
              }
              return completed;
            }"""
        )
        spoken_chunks = panel_flow.evaluate(
            "start => window.__hmSpeech.spoken.slice(start)", speech_start
        )
        assert completed_chunks == len(spoken_chunks)
        assert len(spoken_chunks) >= 2
        assert all(0 < len(chunk) <= 160 for chunk in spoken_chunks)
        spoken_step = " ".join(spoken_chunks)
        assert result.steps[0].title in spoken_step
        assert result.steps[0].prompt in spoken_step
        if result.steps[0].help_text:
            assert result.steps[0].help_text in spoken_step
        for choice in result.steps[0].choices:
            assert choice.label in spoken_step
        if result.steps[0].consequence:
            assert result.steps[0].consequence in spoken_step
        assert "audio_text" not in spoken_step.casefold()
        assert panel_flow.locator("#speechStatus").inner_text() == "Reading complete."
        assert panel_flow.locator("#readStepButton").is_enabled()
        assert panel_flow.locator("#stopReadingButton").is_disabled()
        assert panel_flow.evaluate("window.__hmSpeech.cancelCount") == speech_cancel_before_completion
        assert panel_flow.evaluate("window.__hmFetchUrls.length") == speech_fetches_before
        assert panel_flow.evaluate("window.__hmMessages.length") == speech_messages_before
        assert panel_flow.locator(".step-card:visible").inner_text() == first_visible_help
        panel_flow.locator("#readStepButton").click()
        assert panel_flow.locator("#stopReadingButton").is_enabled()
        speech_cancel_before_stop = panel_flow.evaluate("window.__hmSpeech.cancelCount")
        panel_flow.locator("#stopReadingButton").click()
        assert panel_flow.evaluate("window.__hmSpeech.cancelCount") == speech_cancel_before_stop + 1
        assert panel_flow.locator("#speechStatus").inner_text() == "Reading stopped. All instructions remain visible."
        assert panel_flow.locator(".step-card:visible").inner_text() == first_visible_help
        panel_flow.evaluate(
            "() => { window.__hmSpeechVoices = [{name:'Remote test voice', lang:'en-CA', localService:false}]; }"
        )
        spoken_before_fallback = panel_flow.evaluate("window.__hmSpeech.spoken.length")
        panel_flow.locator("#readStepButton").click()
        assert panel_flow.evaluate("window.__hmSpeech.spoken.length") == spoken_before_fallback
        assert panel_flow.locator("#speechStatus").inner_text() == (
            "Spoken instructions are unavailable on this computer. All instructions remain visible."
        )
        assert panel_flow.locator(".step-card:visible").inner_text() == first_visible_help
        panel_flow.evaluate(
            """() => { window.__hmSpeechVoices = [{
              name:'Human Mode local test voice', lang:'en-CA', localService:true,
              default:true, voiceURI:'human-mode-local-test'
            }]; window.__hmSpeech.voiceListeners.forEach((listener) => listener()); }"""
        )

        reached_titles: list[str] = []
        reached_step_selectors: list[str] = []
        expected_choice_selectors = [
            choice.metadata["source_selector"]
            for step in result.steps
            for choice in step.choices
            if isinstance(choice.metadata.get("source_selector"), str)
        ]
        reached_choice_selectors: list[str] = []
        navigation_message_types: list[list[str]] = []
        for step_index, step in enumerate(result.steps):
            visible_card = panel_flow.locator(".step-card:visible")
            assert visible_card.count() == 1
            assert panel_flow.locator("#stepProgress").inner_text() == f"Step {step_index + 1} of {len(result.steps)}"
            assert visible_card.get_attribute("data-step-position") == str(step_index + 1)
            visible_badge = visible_card.evaluate(
                """card => getComputedStyle(card, '::before').content
                  .replace(/^["']/, '').replace(/["']$/, '')"""
            )
            assert visible_badge == str(step_index + 1)
            assert visible_card.locator("h3").inner_text() == step.title
            visible_help = visible_card.inner_text()
            assert step.prompt in visible_help
            if step.help_text:
                assert step.help_text in visible_help
            for choice in step.choices:
                assert choice.label in visible_help
            if step.consequence:
                assert step.consequence in visible_help
            reached_titles.append(step.title)

            choice_buttons = visible_card.locator(".choice-source-button")
            step_choice_selectors = [
                choice.metadata["source_selector"]
                for choice in step.choices
                if isinstance(choice.metadata.get("source_selector"), str)
            ]
            assert choice_buttons.count() == len(step_choice_selectors)
            for choice_index, expected_selector in enumerate(step_choice_selectors):
                choice_message_index = panel_flow.evaluate("window.__hmMessages.length")
                choice_buttons.nth(choice_index).click()
                panel_flow.wait_for_function(
                    "expected => window.__hmMessages.length > expected",
                    arg=choice_message_index,
                )
                assert panel_flow.evaluate(
                    "index => window.__hmMessages[index]", choice_message_index
                ) == {"tabId": 77, "type": "HM_HIGHLIGHT_V2", "selector": expected_selector}
                choice_buttons.nth(choice_index).click()
                panel_flow.wait_for_function(
                    "expected => window.__hmMessages.length > expected + 1",
                    arg=choice_message_index,
                )
                assert panel_flow.evaluate(
                    "index => window.__hmMessages[index]", choice_message_index + 1
                ) == {"tabId": 77, "type": "HM_CLEAR_HIGHLIGHT_V2", "selector": None}
                reached_choice_selectors.append(expected_selector)

            expected_step_selector = step.metadata["source_selector"]
            source_button = visible_card.locator(".source-button")
            source_message_index = panel_flow.evaluate("window.__hmMessages.length")
            source_button.click()
            panel_flow.wait_for_function(
                "expected => window.__hmMessages.length > expected",
                arg=source_message_index,
            )
            assert panel_flow.evaluate(
                "index => window.__hmMessages[index]", source_message_index
            ) == {"tabId": 77, "type": "HM_HIGHLIGHT_V2", "selector": expected_step_selector}
            reached_step_selectors.append(expected_step_selector)

            if step_index == 0:
                panel_flow.locator("#readStepButton").click()
                navigation_cancel_before = panel_flow.evaluate("window.__hmSpeech.cancelCount")
                navigation_start = panel_flow.evaluate("window.__hmMessages.length")
                panel_flow.locator("#stepNextButton").click()
                panel_flow.wait_for_function(
                    "expected => window.__hmMessages.length > expected",
                    arg=navigation_start,
                )
                navigation_messages = panel_flow.evaluate(
                    "index => window.__hmMessages.slice(index)", navigation_start
                )
                assert navigation_messages == [
                    {"tabId": 77, "type": "HM_CLEAR_HIGHLIGHT_V2", "selector": None}
                ]
                assert panel_flow.evaluate("window.__hmSpeech.cancelCount") > navigation_cancel_before
                panel_flow.wait_for_function(
                    "expected => document.querySelector('#stepProgress')?.textContent === expected",
                    arg=f"Step 2 of {len(result.steps)}",
                )
                navigation_message_types.append([message["type"] for message in navigation_messages])
                continue

            source_button.click()
            panel_flow.wait_for_function(
                "expected => window.__hmMessages.length > expected + 1",
                arg=source_message_index,
            )
            assert panel_flow.evaluate(
                "index => window.__hmMessages[index]", source_message_index + 1
            ) == {"tabId": 77, "type": "HM_CLEAR_HIGHLIGHT_V2", "selector": None}
            navigation_start = panel_flow.evaluate("window.__hmMessages.length")
            panel_flow.locator("#stepNextButton").click()
            if step_index + 1 < len(result.steps):
                panel_flow.wait_for_function(
                    "expected => document.querySelector('#stepProgress')?.textContent === expected",
                    arg=f"Step {step_index + 2} of {len(result.steps)}",
                )
            else:
                panel_flow.locator("#reviewCompletePanel").wait_for(state="visible")
            assert panel_flow.evaluate("window.__hmMessages.length") == navigation_start
            navigation_message_types.append([])

        assert reached_titles == [step.title for step in result.steps]
        assert reached_step_selectors == [step.metadata["source_selector"] for step in result.steps]
        assert reached_choice_selectors == expected_choice_selectors
        assert panel_flow.locator("#reviewCompletePanel").is_visible()
        assert panel_flow.locator(".step-card:visible").count() == 0
        assert panel_flow.locator("#stepProgress").inner_text() == f"Review complete · {len(result.steps)} steps reviewed"
        complete_copy = panel_flow.locator("#reviewCompletePanel").inner_text()
        assert "You reviewed this Human Mode draft." in complete_copy
        assert "Continue the task on the original website." in complete_copy
        assert "Nothing was sent or changed." in complete_copy
        assert panel_flow.locator("#reviewCompleteTitle").is_visible()
        assert panel_flow.locator("#reviewCompletePanel").get_attribute("aria-labelledby") == "reviewCompleteTitle"
        assert "website task is complete" not in complete_copy.casefold()
        assert "0 website actions used" in panel_flow.locator("#proofStrip").inner_text()
        assert all(types in ([], ["HM_CLEAR_HIGHLIGHT_V2"]) for types in navigation_message_types)
        assert not any(
            message["type"] in {"HM_CLICK", "HM_FILL", "HM_SUBMIT", "HM_NAVIGATE", "HM_PURCHASE"}
            for message in panel_flow.evaluate("window.__hmMessages")
        )

        panel_flow.locator("#stepBackButton").click()
        assert panel_flow.locator("#stepProgress").inner_text() == f"Step {len(result.steps)} of {len(result.steps)}"
        keyboard_message_start = panel_flow.evaluate("window.__hmMessages.length")
        panel_flow.evaluate(
            "() => { const target = document.querySelector('#resultPanel'); target.tabIndex = -1; target.focus(); }"
        )
        panel_flow.keyboard.press("ArrowLeft")
        assert panel_flow.locator("#stepProgress").inner_text() == f"Step {len(result.steps) - 1} of {len(result.steps)}"
        panel_flow.keyboard.press("ArrowRight")
        assert panel_flow.locator("#stepProgress").inner_text() == f"Step {len(result.steps)} of {len(result.steps)}"
        panel_flow.locator("#goalInput").focus()
        panel_flow.keyboard.press("ArrowLeft")
        assert panel_flow.locator("#stepProgress").inner_text() == f"Step {len(result.steps)} of {len(result.steps)}"
        panel_flow.evaluate("document.querySelector('#resultPanel').focus()")
        panel_flow.keyboard.press("ArrowRight")
        assert panel_flow.locator("#reviewCompletePanel").is_visible()
        assert panel_flow.evaluate("window.__hmMessages.length") == keyboard_message_start

        panel_flow.locator("#stepBackButton").click()
        panel_flow.locator(".source-button:visible").click()
        panel_flow.wait_for_function("window.__hmMessages.some(item => item.type === 'HM_HIGHLIGHT_V2')")
        clear_messages_before_compile = panel_flow.evaluate(
            "window.__hmMessages.filter(item => item.type === 'HM_CLEAR_HIGHLIGHT_V2').length"
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        assert panel_flow.evaluate(
            "window.__hmMessages.filter(item => item.type === 'HM_CLEAR_HIGHLIGHT_V2').length"
        ) == clear_messages_before_compile + 1

        panel_flow.evaluate(
            """payload => {
              window.__hmCaptureResponse = structuredClone(payload.capture);
              window.__hmCompileResult = structuredClone(payload.result);
              window.__hmVerifyResponse = {ok:true, profile:structuredClone(payload.capture.profile)};
            }""",
            {"capture": profile_capture, "result": profile_result},
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        assert panel_flow.locator("#verifiedPill").text_content() == "Tested on July 14, 2026 — draft to check"
        assert panel_flow.evaluate("window.__hmLastVerifyMessage") == {
            "type": "HM_VERIFY_PROFILE_V2",
            "profile": verified_profile,
            "mode": "clearstep",
            "fingerprint": profile_capture["profile"]["fingerprint"],
        }
        assert set(panel_flow.evaluate("Object.keys(window.__hmLastCompileRequest.request).sort()")) == {
            "page", "mode", "user_goal",
        }

        panel_flow.evaluate(
            """payload => {
              window.__hmVerifyResponse = {
                ok:true,
                profile:{
                  status:'drifted', profile_id:payload.profile_id, profile_version:payload.profile_version,
                  verifier_version:payload.verifier_version, fingerprint:null, reason:'profile_recheck_changed'
                }
              };
            }""",
            verified_profile,
        )
        panel_flow.locator("#compileButton").click()
        panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
        assert panel_flow.locator("#resultPanel").is_visible()
        assert panel_flow.locator("#verifiedPill").text_content() == "Untested page — draft to check"
        panel_flow.evaluate(
            "payload => { window.__hmCaptureResponse = payload.capture; window.__hmCompileResult = payload.result; window.__hmVerifyResponse = null; }",
            {"capture": capture, "result": result.model_dump(mode="json")},
        )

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
            "payload => { window.__hmCaptureResponse = {ok:true, snapshot:payload.snapshot, scope:{regions_checked:1,controls_checked:2,controls_left_out:0,main_areas_seen:1,region_candidates_considered:1,selector:'#must-not-pass'}, profile:payload.profile}; }",
            {"snapshot": snapshot, "profile": capture["profile"]},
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
              window.__hmCaptureResponse = {ok:true, snapshot:stale, scope:payload.scope, profile:payload.profile};
            }""",
            {"snapshot": snapshot, "scope": capture["scope"], "profile": capture["profile"]},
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

        # Malformed, oversized, ambiguous, or unsupported profile registries stop before page access.
        for profile_setup in (
            """() => {
              window.__hmProfileEnvelope = {
                schema_version:'human-mode-supported-profiles/1',
                profiles:'SERVER_ERROR_PAGE_TEXT_CANARY'
              };
            }""",
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              const duplicate = structuredClone(window.__hmProfileEnvelope.profiles[1]);
              duplicate.profile_id = 'profile-narrowing-fixture-two';
              duplicate.page = {origin:'https://profiles-two.humanmode.dev', path:'/other/', public_no_login:true};
              window.__hmProfileEnvelope.profiles.push(duplicate);
            }""",
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              window.__hmProfileEnvelope.profiles[0].verifier_version = 'human-mode-supported-profile-verifier/2';
            }""",
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              const pending = window.__hmProfileEnvelope.profiles[0];
              pending.verification_status = 'verified';
            }""",
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              window.__hmProfileEnvelope.unexpected = 'SERVER_ERROR_PAGE_TEXT_CANARY';
            }""",
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              window.__hmProfileContentLength = String(320 * 1024 + 1);
            }""",
        ):
            panel_flow.evaluate(
                """() => {
                  window.__hmCapabilities = structuredClone(window.__hmGoodCapabilities);
                  window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
                  window.__hmProfileContentLength = null;
                }"""
            )
            panel_flow.evaluate(profile_setup)
            panel_flow.locator("#compileButton").click()
            panel_flow.wait_for_function("!document.querySelector('#compileButton').disabled")
            assert panel_flow.locator("#resultPanel").is_visible()
            assert panel_flow.locator("#resultPanel").inner_text() == protected_result
            assert panel_flow.locator("#runtimeStateText").text_content() == "View only · Update local app"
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
        panel_flow.evaluate(
            """() => {
              window.__hmProfileEnvelope = structuredClone(window.__hmGoodProfileEnvelope);
              window.__hmProfileContentLength = null;
            }"""
        )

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
            "() => { window.__hmCompileResult.steps[0].data_disclosed = new Array(41).fill('bounded item'); }",
            "() => { window.__hmCompileResult.steps[0].data_disclosed = ['x'.repeat(501)]; }",
            "() => { window.__hmCompileResult.steps[0].data_disclosed = [42]; }",
        ):
            panel_flow.evaluate(
                """payload => {
                  window.__hmHealthOk = true;
                  window.__hmCapabilities = structuredClone(window.__hmGoodCapabilities);
                  window.__hmContentStatus = {
                    ok: true, protocol: 'human-mode-content/2', adapter: 'human-mode-live-adapter/0.4',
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
        "schema_version": "human-mode-live-adapter-smoke/1.4",
        "task": "HM-060",
        "status": "pass" if browser_error_total == 0 else "fail",
        "adapter_version": "0.4.0",
        "browser": f"Chromium {browser_version}",
        "harness": "serverless Chromium set_content and routed HTTPS execution of production content and side-panel scripts",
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
        "clearstep_step_review": "pass_exactly_one_visible_source_linked_step_back_next_and_safe_review_end",
        "clearstep_keyboard_navigation": "pass_arrow_left_right_outside_interactive_controls",
        "clearstep_visible_help": "pass_title_prompt_choices_consequence_and_original_page_control_remain_visible",
        "clearstep_navigation_authority": "pass_navigation_uses_zero_website_actions_and_only_removes_an_owned_highlight_when_needed",
        "local_step_narration": "pass_bounded_completion_aware_chunks_local_voice_only_explicit_stop_watchdog_and_visible_fallback",
        "focus_hierarchy": "pass_distinct_ordered_groups_retain_every_read_only_step",
        "trust_hierarchy": "pass_distinct_plain_language_groups_retain_every_read_only_step",
        "panel_text_floor": "pass_12px_minimum_meaningful_text_in_all_modes_at_320_350_430",
        "panel_narrow_reflow": "pass_no_horizontal_overflow_in_all_modes_at_320_350_430",
        "panel_reduced_motion": "pass_result_animation_and_control_transitions_removed",
        "offline_backend_stops_before_permission_or_capture": "pass",
        "loopback_service_address": "pass_http_localhost_or_127_0_0_1_only_noncanonical_numeric_forms_port_zero_and_remote_addresses_rejected",
        "runtime_negotiation": "pass_health_capabilities_bounded_profiles_versions_capture_authority_and_selected_mode_before_permission_injection_or_capture",
        "content_protocol": "pass_current_v2_adapter_snapshot_status_capture_and_profile_recheck_messages_verified_before_use",
        "profile_registry": "pass_strict_bounded_unique_ids_targets_and_fingerprints_with_no_stale_reuse",
        "profile_registry_version": "human-mode-supported-profiles/1",
        "profile_verifier_version": "human-mode-supported-profile-verifier/1",
        "profile_descendant_narrowing": "pass_profile_section_narrows_independently_safe_outer_form_without_values_or_outside_control",
        "profile_option_fingerprint": "pass_exact_ordered_labels_same_count_change_and_reorder_drift",
        "profile_pending_suppression": "pass_migration_pending_never_shows_tested",
        "profile_post_compile_recheck": "pass_matched_recheck_can_preserve_tested_and_any_drift_only_downgrades",
        "redirect_handling": "pass_error_on_redirect_for_health_capabilities_profiles_and_compile",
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
            "supported_profile_descendant_narrowing_and_drift",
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
    print("PASS: scoped capture, profile and privacy gates, read-only compilation, and HM-060 step, narration, hierarchy, reflow, and source-link review")


if __name__ == "__main__":
    main()
