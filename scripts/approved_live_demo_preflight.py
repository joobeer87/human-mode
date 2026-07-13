from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from playwright.sync_api import APIRequestContext, Browser, Error, Page, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CONTENT_SCRIPT = ROOT / "browser_extension" / "content.js"
DEFAULT_REPORT = ROOT / "evidence" / "approved_live_demo_preflight.json"


@dataclass(frozen=True)
class PublicDemoTarget:
    key: str
    page_url: str
    expected_origin: str
    terms_url: str
    robots_url: str
    expected_labels: tuple[str, ...]


TARGETS = {
    "bank-of-canada": PublicDemoTarget(
        key="bank_of_canada_currency_converter",
        page_url="https://www.bankofcanada.ca/rates/exchange/currency-converter/",
        expected_origin="https://www.bankofcanada.ca",
        terms_url="https://www.bankofcanada.ca/terms/",
        robots_url="https://www.bankofcanada.ca/robots.txt",
        expected_labels=("Amount", "From", "To", "Convert"),
    ),
}

SENSITIVE_INPUT_TYPES = ("password", "file", "email", "tel")
PERSONAL_OR_CONSEQUENTIAL_LABEL_TERMS = (
    "account number",
    "address",
    "card number",
    "email",
    "password",
    "payment",
    "phone",
    "purchase",
    "sign in",
    "submit application",
)


class PreflightStopped(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def browser_path(playwright: Playwright) -> Path:
    bundled = Path(playwright.chromium.executable_path)
    if bundled.exists():
        return bundled
    cache = Path(os.getenv("LOCALAPPDATA", "")) / "ms-playwright"
    installed = sorted(cache.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True)
    if installed:
        return installed[0]
    raise PreflightStopped("browser_unavailable")


def normalized_public_page_url(url: str) -> str:
    parsed = urlsplit(url)
    path = parsed.path.rstrip("/") + "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def status_only_get(request: APIRequestContext, url: str) -> int:
    response = request.get(url, timeout=30_000, fail_on_status_code=False)
    try:
        return response.status
    finally:
        response.dispose()


def robots_status_and_allows(request: APIRequestContext, robots_url: str, page_url: str) -> tuple[int, bool]:
    response = request.get(robots_url, timeout=30_000, fail_on_status_code=False)
    try:
        status = response.status
        public_policy = response.text()
        has_user_agent_rule = any(
            line.strip().casefold().startswith("user-agent:") for line in public_policy.splitlines()
        )
        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(public_policy.splitlines())
        return status, has_user_agent_rule and parser.can_fetch("HumanModePublicDemoPreflight", page_url)
    finally:
        response.dispose()


def capture_count_summary(page: Page, target: PublicDemoTarget) -> dict[str, Any]:
    content_script = CONTENT_SCRIPT.read_text(encoding="utf-8")
    page.evaluate(
        """() => {
          globalThis.chrome = {runtime: {onMessage: {addListener: () => {}}}};
        }"""
    )
    page.evaluate(content_script)
    return page.evaluate(
        """({expectedLabels, sensitiveInputTypes, forbiddenLabelTerms}) => {
          const captured = globalThis.__HumanModeLiveTest?.captureTaskRegion();
          if (!captured || captured.ok !== true) {
            return {ok: false, stop_code: captured?.code || "capture_unavailable"};
          }

          const snapshot = captured.snapshot;
          const scope = captured.scope;
          const labels = snapshot.elements.map((element) => String(element.label || "").trim());
          const foldedLabels = labels.map((label) => label.toLocaleLowerCase("en"));
          const expectedLabelsFound = expectedLabels.filter((expected) => {
            const folded = expected.toLocaleLowerCase("en");
            return foldedLabels.some((label) => label === folded);
          }).length;
          const sensitiveControlCount = snapshot.elements.filter((element) => (
            sensitiveInputTypes.includes(String(element.input_type || "").toLocaleLowerCase("en"))
          )).length;
          const forbiddenLabelCount = foldedLabels.filter((label) => (
            forbiddenLabelTerms.some((term) => label.includes(term.toLocaleLowerCase("en")))
          )).length;
          const exactSourceLinkCount = snapshot.elements.filter((element) => {
            try {
              return document.querySelectorAll(element.selector).length === 1;
            } catch {
              return false;
            }
          }).length;
          const safeValueStateCount = snapshot.elements.filter((element) => (
            ["not-inspected", "not-applicable"].includes(element.value_state)
          )).length;

          return {
            ok: true,
            regions_checked: scope.regions_checked,
            main_areas_seen: scope.main_areas_seen,
            region_candidates_considered: scope.region_candidates_considered,
            controls_checked: scope.controls_checked,
            controls_left_out: scope.controls_left_out,
            expected_labels: expectedLabels.length,
            expected_labels_found: expectedLabelsFound,
            sensitive_control_count: sensitiveControlCount,
            forbidden_label_count: forbiddenLabelCount,
            source_link_count: snapshot.elements.length,
            exact_source_link_count: exactSourceLinkCount,
            safe_value_state_count: safeValueStateCount,
            values_transmitted: snapshot.privacy.values_transmitted,
            query_parameters_removed: snapshot.privacy.query_parameters_removed,
            fragment_removed: snapshot.privacy.fragment_removed,
          };
        }""",
        {
            "expectedLabels": list(target.expected_labels),
            "sensitiveInputTypes": list(SENSITIVE_INPUT_TYPES),
            "forbiddenLabelTerms": list(PERSONAL_OR_CONSEQUENTIAL_LABEL_TERMS),
        },
    )


def validate_summary(summary: dict[str, Any], target: PublicDemoTarget) -> None:
    if not summary.get("ok"):
        raise PreflightStopped(str(summary.get("stop_code") or "capture_stopped"))
    checks = {
        "one_task_region": summary.get("regions_checked") == 1,
        "main_task_present": int(summary.get("main_areas_seen", 0)) >= 1,
        "one_or_more_candidates": int(summary.get("region_candidates_considered", 0)) >= 1,
        "expected_labels_present": summary.get("expected_labels_found") == len(target.expected_labels),
        "no_sensitive_controls": summary.get("sensitive_control_count") == 0,
        "no_personal_or_consequential_labels": summary.get("forbidden_label_count") == 0,
        "all_source_links_exact": summary.get("exact_source_link_count") == summary.get("source_link_count"),
        "all_value_states_safe": summary.get("safe_value_state_count") == summary.get("controls_checked"),
        "values_not_transmitted": summary.get("values_transmitted") is False,
        "query_removed": summary.get("query_parameters_removed") is True,
        "fragment_removed": summary.get("fragment_removed") is True,
        "control_limit_kept": 0 < int(summary.get("controls_checked", 0)) <= 40,
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise PreflightStopped("failed_" + failed[0])


def run_preflight(browser: Browser, target: PublicDemoTarget) -> dict[str, Any]:
    context = browser.new_context(viewport={"width": 1365, "height": 900})
    page = context.new_page()
    try:
        response = page.goto(target.page_url, wait_until="domcontentloaded", timeout=45_000)
        if response is None:
            raise PreflightStopped("page_status_unavailable")
        page_status = response.status
        page.wait_for_selector("main, [role='main']", state="visible", timeout=20_000)
        page.wait_for_timeout(2_000)
        parsed = urlsplit(page.url)
        final_origin_matches = f"{parsed.scheme}://{parsed.netloc}" == target.expected_origin
        final_page_matches = normalized_public_page_url(page.url) == normalized_public_page_url(target.page_url)
        summary = capture_count_summary(page, target)
        validate_summary(summary, target)

        terms_status = status_only_get(context.request, target.terms_url)
        robots_status, robots_allows_page = robots_status_and_allows(
            context.request,
            target.robots_url,
            target.page_url,
        )
        if not final_origin_matches:
            raise PreflightStopped("unexpected_final_origin")
        if not final_page_matches:
            raise PreflightStopped("unexpected_final_page")
        if not 200 <= page_status < 400:
            raise PreflightStopped("public_page_unavailable")
        if not 200 <= terms_status < 400:
            raise PreflightStopped("terms_unavailable")
        if not 200 <= robots_status < 400:
            raise PreflightStopped("robots_unavailable")
        if not robots_allows_page:
            raise PreflightStopped("robots_disallows_page")

        return {
            "schema_version": "human-mode-public-demo-preflight/1.0",
            "task": "HM-046",
            "status": "pass",
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "target": target.key,
            "trust_label": "Tested on July 13, 2026 — draft to check",
            "browser": {
                "distribution": "Playwright Chromium",
                "version": browser.version,
            },
            "public_access": {
                "page_url": target.page_url,
                "terms_url": target.terms_url,
                "robots_url": target.robots_url,
                "page_status": page_status,
                "terms_status": terms_status,
                "robots_status": robots_status,
                "robots_allows_page": True,
                "final_origin_matches": True,
                "final_page_matches": True,
            },
            "task_scope": {
                "regions_checked": summary["regions_checked"],
                "main_areas_seen": summary["main_areas_seen"],
                "region_candidates_considered": summary["region_candidates_considered"],
                "controls_checked": summary["controls_checked"],
                "controls_left_out": summary["controls_left_out"],
                "expected_labels": summary["expected_labels"],
                "expected_labels_found": summary["expected_labels_found"],
                "exact_source_links": summary["exact_source_link_count"],
            },
            "privacy": {
                "field_values_read": 0,
                "values_transmitted": False,
                "sensitive_controls_found": summary["sensitive_control_count"],
                "personal_or_consequential_labels_found": summary["forbidden_label_count"],
                "raw_dom_retained": False,
                "raw_labels_retained": False,
                "screenshots_retained": False,
                "query_or_fragment_retained": False,
            },
            "authority": {
                "website_actions_used": 0,
                "clicks_used": 0,
                "fields_changed": 0,
                "forms_submitted": 0,
                "source_highlight_used": False,
            },
            "claim_boundary": {
                "owner_approved_integration": False,
                "partner_or_endorsement_claim": False,
                "arbitrary_web_reliability_claim": False,
            },
            "retained_evidence": "public_provenance_counts_and_status_only",
            "errors": [],
        }
    finally:
        context.close()


def failure_report(target: PublicDemoTarget, code: str) -> dict[str, Any]:
    return {
        "schema_version": "human-mode-public-demo-preflight/1.0",
        "task": "HM-046",
        "status": "fail_closed",
        "target": target.key,
        "retained_evidence": "status_only",
        "privacy": {
            "raw_dom_retained": False,
            "raw_labels_retained": False,
            "screenshots_retained": False,
        },
        "authority": {"website_actions_used": 0},
        "stop_code": code,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Read-only preflight for the approved Human Mode public demo page")
    parser.add_argument("--target", choices=sorted(TARGETS), default="bank-of-canada")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    target = TARGETS[args.target]
    output = args.output.resolve()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, executable_path=browser_path(playwright))
            try:
                report = run_preflight(browser, target)
            finally:
                browser.close()
    except PreflightStopped as exc:
        report = failure_report(target, exc.code)
    except Error:
        report = failure_report(target, "browser_or_network_error")
    except Exception:
        report = failure_report(target, "unexpected_preflight_error")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if report["status"] != "pass":
        raise SystemExit(f"FAIL: public demo preflight stopped ({report['stop_code']})")
    print(
        "PASS: approved public demo page retained count/status evidence only; "
        "0 field values read and 0 website actions used"
    )


if __name__ == "__main__":
    main()
