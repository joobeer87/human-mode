from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import BrowserContext, Page, sync_playwright

from approved_live_demo_preflight import normalized_public_page_url
from extension_e2e import (
    EXTENSION,
    FORBIDDEN_CAPTURE_KEYS,
    all_keys,
    bundled_chromium,
    extension_worker,
    recording_proxy,
    validate_result_payload,
    wait_for,
    wait_for_server,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "evidence" / "approved_live_extension_e2e.json"
PREFLIGHT_PATH = ROOT / "evidence" / "approved_live_demo_preflight.json"
PUBLIC_PORT = int(os.getenv("HM_PUBLIC_EXTENSION_E2E_PORT", "8051"))
PUBLIC_UPSTREAM_PORT = int(os.getenv("HM_PUBLIC_EXTENSION_E2E_UPSTREAM_PORT", str(PUBLIC_PORT + 1)))
BACKEND = f"http://127.0.0.1:{PUBLIC_PORT}"
UPSTREAM = f"http://127.0.0.1:{PUBLIC_UPSTREAM_PORT}"
PUBLIC_PAGE = "https://www.bankofcanada.ca/rates/exchange/currency-converter/"
PUBLIC_ORIGIN = "https://www.bankofcanada.ca"
PUBLIC_PATTERN = f"{PUBLIC_ORIGIN}/*"
EXPECTED_GRANTED_ORIGINS = frozenset({"http://127.0.0.1/*", "http://localhost/*", PUBLIC_PATTERN})
RENDER_RECEIPT_KEY = "humanModeRenderReceipt"
EXPECTED_LABELS = ("Amount", "From", "To", "Convert")
EXPECTED_CONTROL_COUNT = 6
EXPECTED_SCOPE_COUNTS = {
    "regions_checked": 1,
    "main_areas_seen": 1,
    "region_candidates_considered": 1,
    "controls_checked": 6,
    "controls_left_out": 4,
}
TESTED_LABEL = "Tested on July 13, 2026 — draft to check"
TESTED_NOTE = "Human Mode tested this exact page on July 13, 2026. Not approved by this website."
TESTED_ON = "2026-07-13"
TESTED_EXPIRES_AT = "2026-07-27T07:05:12Z"
MANUAL_TIMEOUT_SECONDS = int(os.getenv("HM_PUBLIC_EXTENSION_E2E_MANUAL_TIMEOUT", "360"))
SENSITIVE_INPUT_TYPES = {"password", "file", "email", "tel"}


class PublicCompileRecorder:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.recorded = threading.Event()
        self.forwarded = threading.Event()
        self.records: list[dict[str, Any]] = []
        self.forwarded_count = 0
        self.to_selector: str | None = None
        self.error_code: str | None = None

    @property
    def count(self) -> int:
        with self.lock:
            return len(self.records)

    @property
    def delivered_count(self) -> int:
        with self.lock:
            return self.forwarded_count

    def fail(self, _error: object) -> None:
        candidate = str(_error)
        code = candidate if candidate and candidate.replace("_", "").isalnum() else "compile_exchange_rejected"
        with self.lock:
            self.error_code = code
        self.recorded.set()

    def mark_forwarded(self) -> None:
        with self.lock:
            self.forwarded_count += 1
        self.forwarded.set()

    def record(self, payload: object, response_payload: object) -> bool:
        try:
            summary, to_selector = validate_public_compile(payload, response_payload)
            with self.lock:
                if self.to_selector is None:
                    self.to_selector = to_selector
                elif self.to_selector != to_selector:
                    raise AssertionError("source_selector_changed")
                self.records.append(summary)
            return True
        except AssertionError as exc:
            self.fail(exc)
            return False
        except Exception:
            self.fail("compile_exchange_rejected")
            return False
        finally:
            self.recorded.set()


def require(condition: bool, code: str) -> None:
    if not condition:
        raise AssertionError(code)


def validate_public_compile(payload: object, response_payload: object) -> tuple[dict[str, Any], str]:
    require(isinstance(payload, dict), "compile_request_not_object")
    require(isinstance(response_payload, dict), "compile_response_not_object")
    assert isinstance(payload, dict)
    assert isinstance(response_payload, dict)

    require(not (all_keys(payload) & FORBIDDEN_CAPTURE_KEYS), "forbidden_capture_key")
    page = payload.get("page")
    require(isinstance(page, dict), "page_snapshot_missing")
    assert isinstance(page, dict)
    require(normalized_public_page_url(str(page.get("url", ""))) == PUBLIC_PAGE, "wrong_snapshot_page")
    require(page.get("origin") == PUBLIC_ORIGIN, "wrong_snapshot_origin")

    privacy = page.get("privacy")
    require(isinstance(privacy, dict), "snapshot_privacy_missing")
    assert isinstance(privacy, dict)
    require(privacy.get("values_transmitted") is False, "values_transmitted")
    require(privacy.get("query_parameters_removed") is True, "query_not_removed")
    require(privacy.get("fragment_removed") is True, "fragment_not_removed")

    elements = page.get("elements")
    require(isinstance(elements, list), "elements_missing")
    assert isinstance(elements, list)
    require(len(elements) == EXPECTED_CONTROL_COUNT, "control_count_changed")
    require(all(isinstance(element, dict) for element in elements), "invalid_element")
    labels = [str(element.get("label", "")).strip() for element in elements]
    expected_found = sum(1 for expected in EXPECTED_LABELS if expected.casefold() in {label.casefold() for label in labels})
    require(expected_found == len(EXPECTED_LABELS), "expected_label_missing")
    sensitive_count = sum(
        1 for element in elements if str(element.get("input_type", "")).casefold() in SENSITIVE_INPUT_TYPES
    )
    require(sensitive_count == 0, "sensitive_control_found")
    safe_value_states = sum(
        1 for element in elements if element.get("value_state") in {"not-inspected", "not-applicable"}
    )
    require(safe_value_states == len(elements), "unsafe_value_state")
    to_matches = [element for element in elements if str(element.get("label", "")).strip().casefold() == "to"]
    require(len(to_matches) == 1, "to_field_not_unique")
    to_selector = to_matches[0].get("selector")
    require(isinstance(to_selector, str) and bool(to_selector), "to_selector_missing")
    assert isinstance(to_selector, str)

    mode = payload.get("mode")
    require(mode in {"clearstep", "trust"}, "unexpected_mode")
    require(response_payload.get("mode") == mode, "response_mode_changed")
    require(normalized_public_page_url(str(response_payload.get("source_url", ""))) == PUBLIC_PAGE, "response_page_changed")
    require(response_payload.get("read_only") is True, "response_not_read_only")
    result_privacy = response_payload.get("privacy", {})
    require(isinstance(result_privacy, dict) and result_privacy.get("values_transmitted") is False, "result_values_transmitted")
    compile_summary = validate_result_payload(response_payload)
    return {
        "mode": mode,
        "controls_checked": len(elements),
        "expected_labels": len(EXPECTED_LABELS),
        "expected_labels_found": expected_found,
        "sensitive_controls_found": sensitive_count,
        "safe_value_states": safe_value_states,
        "field_values_read": 0,
        "values_transmitted": False,
        "page_checks_passed": compile_summary["page_checks_passed"],
        "page_checks_total": compile_summary["page_checks_total"],
        "step_count": compile_summary["step_count"],
        "all_action_id_null": compile_summary["all_action_id_null"],
        "all_metadata_read_only": compile_summary["all_metadata_read_only"],
    }, to_selector


def visible_viewport_control_count(page: Page) -> int:
    return int(page.evaluate(
        """() => [...document.querySelectorAll('input, select, textarea')].filter((element) => {
          if (element.closest('[hidden], [aria-hidden="true"], [inert]')) return false;
          const style = getComputedStyle(element);
          if (style.display === 'none' || ['hidden', 'collapse'].includes(style.visibility)) return false;
          const rect = element.getBoundingClientRect();
          return rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.top < innerHeight
            && rect.right > 0 && rect.left < innerWidth;
        }).length"""
    ))


def scroll_to_safe_viewport(page: Page) -> None:
    dimensions = page.evaluate("() => ({height: document.documentElement.scrollHeight, viewport: innerHeight})")
    height = int(dimensions["height"])
    viewport = max(1, int(dimensions["viewport"]))
    last = max(0, height - viewport)
    candidates = [0, last]
    candidates.extend(range(0, last + 1, 50))
    for position in dict.fromkeys(candidates):
        page.evaluate("y => scrollTo(0, y)", position)
        page.wait_for_timeout(150)
        if visible_viewport_control_count(page) == 0:
            return
    raise AssertionError("no_safe_source_viewport")


def website_action_counts(page: Page) -> dict[str, int]:
    result = page.evaluate(
        "() => globalThis.__hmPublicWebsiteActions ? ({...globalThis.__hmPublicWebsiteActions}) : null"
    )
    require(isinstance(result, dict), "website_action_sentinel_missing")
    assert isinstance(result, dict)
    return {key: int(result.get(key, 0)) for key in ("click", "input", "change", "submit")}


def permission_add_count(worker: Any) -> int:
    return int(worker.evaluate("globalThis.__hmPublicPermissionAdds || 0"))


def read_render_receipt(worker: Any) -> dict[str, Any]:
    receipt = worker.evaluate(
        "key => chrome.storage.session.get(key).then(stored => stored[key] || null)",
        RENDER_RECEIPT_KEY,
    )
    return receipt if isinstance(receipt, dict) else {}


def render_receipt_matches(
    worker: Any,
    *,
    tab_id: int,
    mode: str,
    step_count: int,
    render_count: int,
) -> bool:
    receipt = read_render_receipt(worker)
    return (
        set(receipt) == {
            "tabId", "mode", "stepCount", "renderCount", "trustLabel", "trustNote",
            "regionsChecked", "mainAreasSeen", "regionCandidatesConsidered", "controlsChecked", "controlsLeftOut",
        }
        and receipt.get("tabId") == tab_id
        and receipt.get("mode") == mode
        and receipt.get("stepCount") == step_count
        and receipt.get("renderCount") == render_count
        and receipt.get("trustLabel") == TESTED_LABEL
        and receipt.get("trustNote") == TESTED_NOTE
        and receipt.get("regionsChecked") == EXPECTED_SCOPE_COUNTS["regions_checked"]
        and receipt.get("mainAreasSeen") == EXPECTED_SCOPE_COUNTS["main_areas_seen"]
        and receipt.get("regionCandidatesConsidered") == EXPECTED_SCOPE_COUNTS["region_candidates_considered"]
        and receipt.get("controlsChecked") == EXPECTED_SCOPE_COUNTS["controls_checked"]
        and receipt.get("controlsLeftOut") == EXPECTED_SCOPE_COUNTS["controls_left_out"]
    )


def validate_preflight_evidence() -> dict[str, Any]:
    completed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "approved_live_demo_preflight.py")],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    require(completed.returncode == 0, "public_preflight_failed")
    evidence = json.loads(PREFLIGHT_PATH.read_text(encoding="utf-8"))
    require(evidence.get("status") == "pass", "public_preflight_not_pass")
    access = evidence.get("public_access", {})
    require(access.get("page_url") == PUBLIC_PAGE, "preflight_page_changed")
    require(access.get("final_page_matches") is True, "preflight_final_page_changed")
    require(access.get("robots_allows_page") is True, "preflight_robots_denied")
    require(evidence.get("trust_label") == TESTED_LABEL, "preflight_trust_label_changed")
    preflight_scope = evidence.get("task_scope", {})
    require(
        isinstance(preflight_scope, dict)
        and all(preflight_scope.get(key) == value for key, value in EXPECTED_SCOPE_COUNTS.items()),
        "preflight_scope_changed",
    )
    require(evidence.get("privacy", {}).get("field_values_read") == 0, "preflight_value_read")
    require(evidence.get("authority", {}).get("website_actions_used") == 0, "preflight_action_used")
    browser = evidence.get("browser")
    require(isinstance(browser, dict) and isinstance(browser.get("version"), str), "preflight_browser_missing")
    return {
        "status": "pass",
        "checked_at": evidence.get("checked_at"),
        "browser": browser,
        "final_page_matches": True,
        "robots_allows_page": True,
    }


def check_existing_evidence() -> None:
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    require(isinstance(report, dict), "evidence_not_object")
    expected_top_keys = {
        "authority", "browser", "browser_error_counts", "claim_boundary", "compiles",
        "delivery_and_render", "errors", "extension", "highlight", "interaction", "page_url",
        "permission", "preflight", "privacy", "recorded_at", "retained_evidence", "runtime",
        "schema_version", "status", "task", "tested_page_badge",
    }
    require(set(report) == expected_top_keys, "unexpected_evidence_shape")
    require(not (all_keys(report) & FORBIDDEN_CAPTURE_KEYS), "forbidden_evidence_key")
    require(report.get("schema_version") == "human-mode-approved-live-extension-e2e/1.1", "wrong_evidence_schema")
    require(report.get("task") == "HM-046", "wrong_evidence_task")
    require(report.get("status") == "pass", "public_extension_not_pass")
    require(report.get("page_url") == PUBLIC_PAGE, "wrong_evidence_page")
    require(report.get("retained_evidence") == "public_provenance_counts_and_status_only", "unsafe_evidence_retention")
    require(report.get("runtime") == "true unpacked MV3 in a fresh Playwright Chromium profile", "runtime_evidence_wrong")
    require(
        report.get("interaction")
        == "operator toolbar, permission, side-panel highlight, removal, and mode-change gestures with programmatic assertions",
        "interaction_evidence_wrong",
    )
    require(isinstance(report.get("recorded_at"), str) and report["recorded_at"].endswith("Z"), "recorded_at_missing")

    browser = report.get("browser")
    require(isinstance(browser, dict) and set(browser) == {"distribution", "version"}, "browser_evidence_wrong")
    require(browser.get("distribution") == "Playwright Chromium", "browser_distribution_wrong")
    require(isinstance(browser.get("version"), str) and bool(browser["version"]), "browser_version_missing")
    extension = report.get("extension")
    require(isinstance(extension, dict) and set(extension) == {"manifest_version", "version"}, "extension_evidence_wrong")
    require(extension == {"manifest_version": 3, "version": "0.4.0"}, "extension_version_wrong")
    preflight = report.get("preflight")
    require(
        isinstance(preflight, dict)
        and set(preflight) == {"browser", "checked_at", "final_page_matches", "robots_allows_page", "status"},
        "preflight_evidence_wrong",
    )
    require(preflight.get("status") == "pass", "preflight_not_pass")
    require(preflight.get("browser") == browser, "preflight_browser_changed")
    require(isinstance(preflight.get("checked_at"), str) and preflight["checked_at"].endswith("Z"), "preflight_time_missing")
    require(preflight.get("final_page_matches") is True, "preflight_page_changed")
    require(preflight.get("robots_allows_page") is True, "preflight_robots_denied")

    tested_badge = report.get("tested_page_badge")
    require(
        isinstance(tested_badge, dict)
        and set(tested_badge) == {"expires_at", "label", "note", "observed_on_both_renders", "scope_counts", "tested_on"},
        "tested_badge_evidence_wrong",
    )
    require(tested_badge.get("label") == TESTED_LABEL, "tested_badge_label_wrong")
    require(tested_badge.get("note") == TESTED_NOTE, "tested_badge_note_wrong")
    require(tested_badge.get("tested_on") == TESTED_ON, "tested_badge_date_wrong")
    require(tested_badge.get("expires_at") == TESTED_EXPIRES_AT, "tested_badge_expiry_wrong")
    require(tested_badge.get("scope_counts") == EXPECTED_SCOPE_COUNTS, "tested_badge_scope_wrong")
    require(tested_badge.get("observed_on_both_renders") is True, "tested_badge_not_observed_twice")

    permission = report.get("permission")
    permission_keys = {
        "after_user_action", "before_user_action", "completed_without_second_permission_gesture",
        "exact_origin_pattern", "no_second_grant_event", "only_exact_origin_added", "permission_add_events",
    }
    require(isinstance(permission, dict) and set(permission) == permission_keys, "permission_evidence_wrong")
    require(permission.get("before_user_action") is False, "permission_before_not_false")
    require(permission.get("after_user_action") is True, "permission_after_not_true")
    require(permission.get("exact_origin_pattern") == PUBLIC_PATTERN, "permission_pattern_wrong")
    require(permission.get("only_exact_origin_added") is True, "permission_not_exact")
    require(type(permission.get("permission_add_events")) is int and permission["permission_add_events"] == 1, "permission_event_count_wrong")
    require(
        permission.get("completed_without_second_permission_gesture") is True,
        "permission_not_reused",
    )
    require(permission.get("no_second_grant_event") is True, "second_permission_added")

    compiles = report.get("compiles", [])
    compile_keys = {
        "all_action_id_null", "all_metadata_read_only", "controls_checked", "expected_labels",
        "expected_labels_found", "field_values_read", "mode", "page_checks_passed", "page_checks_total",
        "safe_value_states", "sensitive_controls_found", "step_count", "values_transmitted",
    }
    require(isinstance(compiles, list) and len(compiles) == 2, "compile_count_wrong")
    require(all(isinstance(item, dict) and set(item) == compile_keys for item in compiles), "compile_evidence_wrong")
    require([item.get("mode") for item in compiles] == ["clearstep", "trust"], "compile_modes_wrong")
    for item in compiles:
        require(type(item.get("controls_checked")) is int and item["controls_checked"] == EXPECTED_CONTROL_COUNT, "compiled_control_count_wrong")
        require(type(item.get("expected_labels")) is int and item["expected_labels"] == len(EXPECTED_LABELS), "compiled_expected_label_count_wrong")
        require(type(item.get("expected_labels_found")) is int and item["expected_labels_found"] == len(EXPECTED_LABELS), "compiled_expected_label_missing")
        require(type(item.get("sensitive_controls_found")) is int and item["sensitive_controls_found"] == 0, "compiled_sensitive_control_found")
        require(type(item.get("safe_value_states")) is int and item["safe_value_states"] == EXPECTED_CONTROL_COUNT, "compiled_value_state_wrong")
        require(type(item.get("field_values_read")) is int and item["field_values_read"] == 0, "compiled_value_read")
        require(item.get("values_transmitted") is False, "compiled_value_transmitted")
        require(
            type(item.get("page_checks_passed")) is int
            and type(item.get("page_checks_total")) is int
            and item["page_checks_passed"] == 7
            and item["page_checks_total"] == 7,
            "compiled_checks_wrong",
        )
        require(type(item.get("step_count")) is int and item["step_count"] > 0, "compiled_step_count_wrong")
        require(item.get("all_action_id_null") is True, "compiled_action_id_present")
        require(item.get("all_metadata_read_only") is True, "compiled_not_read_only")

    delivery = report.get("delivery_and_render")
    delivery_keys = {
        "clearstep_step_count_matched", "clearstep_ui_rendered_after_forward", "compile_responses_forwarded",
        "final_render_count", "render_receipts_observed", "trust_step_count_matched",
        "trust_ui_rendered_after_forward",
    }
    require(isinstance(delivery, dict) and set(delivery) == delivery_keys, "delivery_evidence_wrong")
    require(type(delivery.get("compile_responses_forwarded")) is int and delivery["compile_responses_forwarded"] == 2, "response_forward_count_wrong")
    require(type(delivery.get("render_receipts_observed")) is int and delivery["render_receipts_observed"] == 2, "render_receipt_count_wrong")
    require(type(delivery.get("final_render_count")) is int and delivery["final_render_count"] == 2, "final_render_count_wrong")
    for key in (
        "clearstep_step_count_matched", "clearstep_ui_rendered_after_forward",
        "trust_step_count_matched", "trust_ui_rendered_after_forward",
    ):
        require(delivery.get(key) is True, f"{key}_missing")

    highlight = report.get("highlight")
    highlight_keys = {"extension_owned_style", "to_field_match", "user_removed", "visible_outline"}
    require(isinstance(highlight, dict) and set(highlight) == highlight_keys, "highlight_evidence_wrong")
    require(all(highlight.get(key) is True for key in highlight_keys), "highlight_evidence_incomplete")

    privacy = report.get("privacy")
    privacy_keys = {
        "field_values_read", "public_page_screenshots_retained", "raw_dom_retained", "raw_labels_retained",
        "safe_source_viewport_before_operator_prompts", "values_transmitted",
    }
    require(isinstance(privacy, dict) and set(privacy) == privacy_keys, "privacy_evidence_wrong")
    require(type(privacy.get("field_values_read")) is int and privacy["field_values_read"] == 0, "public_value_read")
    for key in ("values_transmitted", "raw_dom_retained", "raw_labels_retained", "public_page_screenshots_retained"):
        require(privacy.get(key) is False, f"{key}_wrong")
    require(privacy.get("safe_source_viewport_before_operator_prompts") is True, "unsafe_operator_prompt")

    authority = report.get("authority")
    authority_keys = {
        "main_frame_navigations_after_instrumentation", "source_change_events", "source_click_events",
        "source_input_events", "source_submit_events", "website_actions_used",
    }
    require(isinstance(authority, dict) and set(authority) == authority_keys, "authority_evidence_wrong")
    require(all(type(authority.get(key)) is int and authority[key] == 0 for key in authority_keys), "website_action_used")

    browser_errors = report.get("browser_error_counts")
    require(
        isinstance(browser_errors, dict) and set(browser_errors) == {"context_console", "source_page", "worker"},
        "browser_error_evidence_wrong",
    )
    require(all(type(value) is int and value >= 0 for value in browser_errors.values()), "browser_error_count_wrong")
    require(browser_errors.get("worker") == 0, "extension_worker_error")

    claims = report.get("claim_boundary")
    require(
        claims == {
            "arbitrary_web_reliability_claim": False,
            "partner_or_endorsement_claim": False,
            "website_approved": False,
        },
        "claim_boundary_wrong",
    )
    require(report.get("errors") == [], "public_extension_errors")
    print("PASS: HM-046 exact-page installed-extension evidence is read-only, reversible, and count/status only")


def main() -> None:
    report: dict[str, Any] = {
        "schema_version": "human-mode-approved-live-extension-e2e/1.1",
        "task": "HM-046",
        "status": "fail_closed",
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "page_url": PUBLIC_PAGE,
        "runtime": "true unpacked MV3 in a fresh Playwright Chromium profile",
        "interaction": "operator toolbar, permission, side-panel highlight, removal, and mode-change gestures with programmatic assertions",
        "retained_evidence": "public_provenance_counts_and_status_only",
        "errors": [],
    }
    stage = "preflight"
    failed = False
    server: subprocess.Popen[bytes] | None = None
    proxy: ThreadingHTTPServer | None = None
    proxy_thread: threading.Thread | None = None
    context: BrowserContext | None = None
    recorder: PublicCompileRecorder | None = None
    try:
        report["preflight"] = validate_preflight_evidence()
        stage = "local_runtime"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "human_mode.api:app", "--host", "127.0.0.1", "--port", str(PUBLIC_UPSTREAM_PORT)],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_for_server(server, UPSTREAM)
        recorder = PublicCompileRecorder()
        proxy = ThreadingHTTPServer(("127.0.0.1", PUBLIC_PORT), recording_proxy(recorder, UPSTREAM))
        proxy_thread = threading.Thread(target=proxy.serve_forever, name="hm-public-extension-e2e-proxy", daemon=True)
        proxy_thread.start()
        with urlopen(f"{BACKEND}/api/health", timeout=5) as response:
            require(response.status == 200, "recording_proxy_not_ready")

        stage = "browser_launch"
        with tempfile.TemporaryDirectory(prefix="human-mode-hm046-") as profile, sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                profile,
                executable_path=bundled_chromium(playwright),
                headless=False,
                no_viewport=True,
                args=[
                    f"--disable-extensions-except={EXTENSION}",
                    f"--load-extension={EXTENSION}",
                    "--window-size=1600,720",
                    "--no-first-run",
                    "--no-default-browser-check",
                ],
            )
            error_counts = {"context_console": 0, "source_page": 0, "worker": 0}
            context.on(
                "console",
                lambda message: error_counts.__setitem__("context_console", error_counts["context_console"] + 1)
                if message.type == "error" else None,
            )
            context.on("weberror", lambda _error: error_counts.__setitem__("source_page", error_counts["source_page"] + 1))
            worker = extension_worker(context)
            worker.on(
                "console",
                lambda message: error_counts.__setitem__("worker", error_counts["worker"] + 1)
                if message.type == "error" else None,
            )
            worker.evaluate(
                """async ({backend, pattern, receiptKey}) => {
                  await chrome.storage.local.set({humanModeBackend: backend});
                  await chrome.storage.session.remove(receiptKey);
                  globalThis.__hmPublicPermissionAdds = 0;
                  chrome.permissions.onAdded.addListener((permissions) => {
                    if ((permissions.origins || []).includes(pattern)) globalThis.__hmPublicPermissionAdds += 1;
                  });
                }""",
                {"backend": BACKEND, "pattern": PUBLIC_PATTERN, "receiptKey": RENDER_RECEIPT_KEY},
            )
            permission_before = worker.evaluate(
                "pattern => chrome.permissions.contains({origins: [pattern]})",
                PUBLIC_PATTERN,
            )
            require(permission_before is False, "public_permission_present_before_action")

            stage = "public_page_load"
            page = context.pages[0] if context.pages else context.new_page()
            response = page.goto(PUBLIC_PAGE, wait_until="domcontentloaded", timeout=45_000)
            require(response is not None and 200 <= response.status < 400, "public_page_unavailable")
            page.wait_for_selector("main, [role='main']", state="visible", timeout=20_000)
            page.wait_for_timeout(2_000)
            require(normalized_public_page_url(page.url) == PUBLIC_PAGE, "public_page_redirected")
            page.evaluate(
                """() => {
                  globalThis.__hmPublicWebsiteActions = {click: 0, input: 0, change: 0, submit: 0};
                  for (const type of Object.keys(globalThis.__hmPublicWebsiteActions)) {
                    document.addEventListener(type, (event) => {
                      if (event.isTrusted) globalThis.__hmPublicWebsiteActions[type] += 1;
                    }, true);
                  }
                }"""
            )
            main_frame_navigations = {"count": 0}
            page.on(
                "framenavigated",
                lambda frame: main_frame_navigations.__setitem__("count", main_frame_navigations["count"] + 1)
                if frame == page.main_frame else None,
            )
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_viewport_before_toolbar")
            page.bring_to_front()

            report["browser"] = report["preflight"]["browser"]
            report["extension"] = {"version": "0.4.0", "manifest_version": 3}
            stage = "toolbar_action"
            print("HM-046 READY: The public source viewport is safe. Open Human Mode from the extension toolbar.", flush=True)
            wait_for(
                lambda: bool(worker.evaluate(
                    """async (origin) => {
                      const {humanModeActivePage} = await chrome.storage.session.get('humanModeActivePage');
                      return humanModeActivePage?.origin === origin && Number.isInteger(humanModeActivePage?.tabId);
                    }""",
                    PUBLIC_ORIGIN,
                )),
                MANUAL_TIMEOUT_SECONDS,
                "toolbar_action_not_observed",
                page,
            )
            active_page = worker.evaluate(
                "chrome.storage.session.get('humanModeActivePage').then(stored => stored.humanModeActivePage || null)"
            )
            require(isinstance(active_page, dict), "active_page_receipt_missing")
            source_tab_id = active_page.get("tabId")
            require(type(source_tab_id) is int, "active_page_tab_missing")
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_viewport_before_permission")

            stage = "clearstep_compile"
            print(
                "TOOLBAR OBSERVED: In the side panel choose Make my view, then allow only www.bankofcanada.ca.",
                flush=True,
            )
            wait_for(
                lambda: recorder.count >= 1 or recorder.error_code is not None,
                MANUAL_TIMEOUT_SECONDS,
                "clearstep_compile_not_observed",
                page,
            )
            require(recorder.error_code is None and recorder.count >= 1, "clearstep_compile_rejected")
            wait_for(
                lambda: recorder.delivered_count >= 1,
                30,
                "clearstep_response_not_forwarded",
                page,
            )
            require(recorder.count == 1 and recorder.delivered_count == 1, "clearstep_exchange_count_wrong")
            require(recorder.records[0]["mode"] == "clearstep", "first_compile_not_clearstep")
            wait_for(
                lambda: render_receipt_matches(
                    worker,
                    tab_id=source_tab_id,
                    mode="clearstep",
                    step_count=recorder.records[0]["step_count"],
                    render_count=1,
                ),
                30,
                "clearstep_result_not_rendered",
                page,
            )
            permission_after = worker.evaluate(
                "pattern => chrome.permissions.contains({origins: [pattern]})",
                PUBLIC_PATTERN,
            )
            require(permission_after is True, "public_permission_not_granted")
            granted = worker.evaluate("chrome.permissions.getAll()")
            require(isinstance(granted, dict) and isinstance(granted.get("origins"), list), "origin_grants_missing")
            require(set(granted["origins"]) == EXPECTED_GRANTED_ORIGINS, "unexpected_origin_grant")
            require(permission_add_count(worker) == 1, "unexpected_permission_add_count")
            require(normalized_public_page_url(page.url) == PUBLIC_PAGE, "page_changed_after_compile")
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_viewport_before_highlight")

            stage = "to_field_highlight"
            print(
                "CLEARSTEP READY: The source viewport is safe. In the To field card, click Show on original page. "
                "Do not capture the source page. Wait for TO HIGHLIGHT VERIFIED before using the same card again.",
                flush=True,
            )
            wait_for(
                lambda: page.locator(".human-mode-live-highlight").count() == 1,
                MANUAL_TIMEOUT_SECONDS,
                "to_highlight_not_observed",
                page,
            )
            to_selector = recorder.to_selector
            require(isinstance(to_selector, str), "to_selector_not_recorded")
            require(bool(page.evaluate(
                "selector => document.querySelector(selector)?.classList.contains('human-mode-live-highlight') === true",
                to_selector,
            )), "wrong_highlight_target")
            require(page.locator("#human-mode-live-highlight-style").count() == 1, "highlight_style_missing")
            outline = page.locator(".human-mode-live-highlight").evaluate("element => getComputedStyle(element).outlineStyle")
            require(outline != "none", "highlight_not_visible")
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_viewport_before_highlight_removal")
            print(
                "TO HIGHLIGHT VERIFIED AND SOURCE SAFE: Reuse the known side-panel card coordinate to remove the highlight. "
                "Do not request a full-window state first.",
                flush=True,
            )
            wait_for(
                lambda: page.locator(".human-mode-live-highlight").count() == 0,
                MANUAL_TIMEOUT_SECONDS,
                "highlight_not_removed",
                page,
            )
            require(page.locator("#human-mode-live-highlight-style").count() == 0, "highlight_style_not_removed")
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_viewport_before_trust")

            stage = "trust_compile"
            print(
                "SOURCE SAFE: Choose Trust in the same side panel, then choose Make my view again. "
                "There should be no second permission request.",
                flush=True,
            )
            wait_for(
                lambda: recorder.count >= 2 or recorder.error_code is not None,
                MANUAL_TIMEOUT_SECONDS,
                "trust_compile_not_observed",
                page,
            )
            require(recorder.error_code is None and recorder.count == 2, "trust_compile_rejected")
            wait_for(
                lambda: recorder.delivered_count >= 2,
                30,
                "trust_response_not_forwarded",
                page,
            )
            require(recorder.delivered_count == 2, "trust_exchange_count_wrong")
            require([item["mode"] for item in recorder.records] == ["clearstep", "trust"], "compile_mode_sequence_wrong")
            wait_for(
                lambda: render_receipt_matches(
                    worker,
                    tab_id=source_tab_id,
                    mode="trust",
                    step_count=recorder.records[1]["step_count"],
                    render_count=2,
                ),
                30,
                "trust_result_not_rendered",
                page,
            )
            require(permission_add_count(worker) == 1, "second_permission_was_added")
            permission_after_trust = worker.evaluate(
                "pattern => chrome.permissions.contains({origins: [pattern]})",
                PUBLIC_PATTERN,
            )
            require(permission_after_trust is True, "permission_not_reused")
            final_grants = worker.evaluate("chrome.permissions.getAll()")
            require(
                isinstance(final_grants, dict)
                and isinstance(final_grants.get("origins"), list)
                and set(final_grants["origins"]) == EXPECTED_GRANTED_ORIGINS,
                "origin_grants_changed_after_trust",
            )
            require(normalized_public_page_url(page.url) == PUBLIC_PAGE, "page_changed_after_trust")
            require(main_frame_navigations["count"] == 0, "source_page_navigated_after_instrumentation")
            actions = website_action_counts(page)
            require(sum(actions.values()) == 0, "source_website_action_observed")
            scroll_to_safe_viewport(page)
            require(visible_viewport_control_count(page) == 0, "unsafe_final_viewport")
            require(error_counts["worker"] == 0, "extension_worker_error")

            report.update({
                "permission": {
                    "before_user_action": False,
                    "after_user_action": True,
                    "exact_origin_pattern": PUBLIC_PATTERN,
                    "only_exact_origin_added": True,
                    "permission_add_events": 1,
                    "completed_without_second_permission_gesture": True,
                    "no_second_grant_event": True,
                },
                "compiles": recorder.records,
                "delivery_and_render": {
                    "compile_responses_forwarded": recorder.delivered_count,
                    "render_receipts_observed": 2,
                    "clearstep_ui_rendered_after_forward": True,
                    "trust_ui_rendered_after_forward": True,
                    "clearstep_step_count_matched": True,
                    "trust_step_count_matched": True,
                    "final_render_count": 2,
                },
                "tested_page_badge": {
                    "label": TESTED_LABEL,
                    "note": TESTED_NOTE,
                    "tested_on": TESTED_ON,
                    "expires_at": TESTED_EXPIRES_AT,
                    "scope_counts": EXPECTED_SCOPE_COUNTS,
                    "observed_on_both_renders": True,
                },
                "highlight": {
                    "to_field_match": True,
                    "extension_owned_style": True,
                    "visible_outline": True,
                    "user_removed": True,
                },
                "privacy": {
                    "field_values_read": 0,
                    "values_transmitted": False,
                    "raw_dom_retained": False,
                    "raw_labels_retained": False,
                    "public_page_screenshots_retained": False,
                    "safe_source_viewport_before_operator_prompts": True,
                },
                "authority": {
                    "website_actions_used": 0,
                    "source_click_events": actions["click"],
                    "source_input_events": actions["input"],
                    "source_change_events": actions["change"],
                    "source_submit_events": actions["submit"],
                    "main_frame_navigations_after_instrumentation": main_frame_navigations["count"],
                },
                "browser_error_counts": error_counts,
                "claim_boundary": {
                    "website_approved": False,
                    "partner_or_endorsement_claim": False,
                    "arbitrary_web_reliability_claim": False,
                },
                "errors": [],
                "status": "pass",
            })
    except Exception:
        failed = True
        report["failure_stage"] = stage
        if recorder is not None and recorder.error_code is not None:
            report["compile_error_code"] = recorder.error_code
            report["failure_code"] = recorder.error_code
        else:
            report["failure_code"] = f"{stage}_failed"
        report["errors"] = ["fail_closed"]
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass
        if proxy is not None:
            proxy.shutdown()
            proxy.server_close()
        if proxy_thread is not None:
            proxy_thread.join(timeout=5)
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
        REPORT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if failed:
        raise SystemExit(f"FAIL: approved public extension journey stopped at {stage}")
    print(
        "PASS: exact public page toolbar, permission, ClearStep, To-field highlight, removal, and same-page Trust journey; "
        "0 field values read and 0 website actions used",
        flush=True,
    )


if __name__ == "__main__":
    if "--check-evidence" in sys.argv[1:]:
        check_existing_evidence()
    else:
        main()
