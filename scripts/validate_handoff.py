from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STATUS_LABELS = {
    "ready": "Ready",
    "in_progress": "In progress",
    "planned": "Planned",
    "blocked_dependency": "Blocked by dependency",
    "blocked_authorization": "Authorization blocked",
    "completed": "Completed",
}
TASK_TABLE_ROW = re.compile(
    r"^\|\s*(HM-\d{3})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|$"
)


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def validate_task_board_markdown(board: dict) -> None:
    rows: dict[str, dict[str, str]] = {}
    markdown = (ROOT / "codex/TASK_BOARD.md").read_text(encoding="utf-8")
    for line in markdown.splitlines():
        match = TASK_TABLE_ROW.match(line)
        if not match:
            continue
        task_id, priority, status, lane, outcome = (part.strip() for part in match.groups())
        require(task_id not in rows, f"Duplicate Markdown task row: {task_id}")
        rows[task_id] = {
            "priority": priority,
            "status": status,
            "lane": lane,
            "outcome": outcome,
        }

    tasks = board.get("tasks", [])
    expected_ids = [task["id"] for task in tasks]
    require(list(rows) == expected_ids, "Markdown task IDs/order must mirror TASK_BOARD.json")
    for task in tasks:
        task_id = task["id"]
        status = task.get("status")
        require(status in STATUS_LABELS, f"Unsupported task status: {task_id}={status}")
        row = rows[task_id]
        require(row["priority"] == task["priority"], f"Markdown priority drift: {task_id}")
        require(row["status"] == STATUS_LABELS[status], f"Markdown status drift: {task_id}")
        require(row["lane"] == task["lane"], f"Markdown lane drift: {task_id}")
        require(row["outcome"] == task["title"], f"Markdown outcome drift: {task_id}")


def main() -> None:
    required = [
        "AGENTS.md",
        "human_mode/AGENTS.md",
        "browser_extension/AGENTS.md",
        "static/AGENTS.md",
        "tests/AGENTS.md",
        ".codex/setup.sh",
        ".codex/setup.ps1",
        ".codex/validate_fast.sh",
        ".codex/validate_fast.ps1",
        ".codex/validate_full.sh",
        ".codex/validate_full.ps1",
        "codex/START_HERE.md",
        "codex/TASK_BOARD.json",
        "codex/TASK_BOARD.md",
        "codex/CURRENT_STATE.json",
        "codex/KNOWN_LIMITATIONS.md",
        "codex/DEFINITION_OF_DONE.md",
        "codex/REPO_MAP.md",
        "codex/ARCHITECTURE_DECISIONS.md",
        "codex/WORKTREE_PLAN.md",
        "codex/AUTONOMOUS_ROADMAP.md",
        "codex/PROMPT_PACK.md",
        "codex/VALIDATION_MATRIX.json",
        "codex/HANDOFF_MANIFEST.json",
        "codex/PR_CHECKLIST.md",
        "codex/HM-058_EVIDENCE.md",
        "codex/HM-059_EVIDENCE.md",
        "codex/HM-060_EVIDENCE.md",
        "docs/TARGET_ARCHITECTURE.md",
        "docs/THREAT_MODEL.md",
        "docs/READ_ONLY_PRESENTATION.md",
        "docs/SUPPORTED_SITE_PROFILE.md",
        "docs/DOCUMENTATION_MAP.md",
        "docs/ROADMAP.md",
    ]
    missing = [name for name in required if not (ROOT / name).is_file()]
    require(not missing, f"Missing Codex handoff files: {missing}")
    for script in (".codex/setup.sh", ".codex/validate_fast.sh", ".codex/validate_full.sh"):
        script_path = ROOT / script
        require(os.access(script_path, os.R_OK), f"{script} must be readable")
        require(script_path.read_text(encoding="utf-8").startswith("#!/usr/bin/env bash"), f"{script} must declare a bash shebang")

    board = load("codex/TASK_BOARD.json")
    require(board["release"] == "0.4.0", "Task board release mismatch")
    tasks = board.get("tasks", [])
    ids = [task["id"] for task in tasks]
    require(len(tasks) >= 7 and len(ids) == len(set(ids)), "Task IDs must be unique and complete")
    require({"HM-041", "HM-042", "HM-043", "HM-044"}.issubset(ids), "Required P0 tasks missing")
    for task in tasks:
        require(task.get("acceptance") and task.get("tests") and task.get("rollback"), f"Incomplete task contract: {task['id']}")
        require(task.get("allowed_paths"), f"Task has no allowed_paths: {task['id']}")
    validate_task_board_markdown(board)
    tasks_by_id = {task["id"]: task for task in tasks}
    for task in tasks:
        if task["status"] not in {"ready", "in_progress"}:
            continue
        incomplete_dependencies = [
            dependency
            for dependency in task.get("dependencies", [])
            if dependency in tasks_by_id and tasks_by_id[dependency]["status"] != "completed"
        ]
        require(
            not incomplete_dependencies,
            f"Selectable task {task['id']} has incomplete dependencies: {incomplete_dependencies}",
        )
    blocked = next(task for task in tasks if task["id"] == "HM-044")
    require(blocked["status"] == "blocked_authorization", "Live API task must remain authorization blocked")

    state = load("codex/CURRENT_STATE.json")
    require(state["version"] == "0.4.0", "Current state version mismatch")
    require(state["validation"]["unit_and_api_tests"]["count"] == 234, "Current-state test count mismatch")
    require(state["validation"]["json_schemas"]["count"] == 8, "Current-state schema count mismatch")
    require(state["validation"]["generated_artifact_freshness"]["count"] == 26, "Current-state artifact count mismatch")
    hm043 = tasks_by_id["HM-043"]
    hm058 = tasks_by_id["HM-058"]
    hm059 = tasks_by_id["HM-059"]
    hm060 = tasks_by_id["HM-060"]
    hm061 = tasks_by_id["HM-061"]
    hm062 = tasks_by_id["HM-062"]
    hm063 = tasks_by_id["HM-063"]
    release_fallbacks = [
        task["id"]
        for task in tasks
        if task["id"] not in {"HM-062", "HM-063"} and task["status"] in {"in_progress", "ready"}
    ]
    if hm043["status"] == "completed":
        require(hm058["status"] in {"ready", "in_progress", "completed"}, "Completed HM-043 must unlock HM-058")
        if hm058["status"] == "completed":
            require(hm059["status"] in {"ready", "in_progress", "completed"}, "Completed HM-058 must unlock HM-059")
            if hm059["status"] == "completed":
                require(hm060["status"] in {"ready", "in_progress", "completed"}, "Completed HM-059 must unlock HM-060")
                if hm060["status"] == "completed":
                    require(hm061["status"] in {"ready", "in_progress", "completed"}, "Completed HM-060 must unlock HM-061")
                    if hm061["status"] == "completed":
                        require(hm062["status"] in {"ready", "in_progress", "completed"}, "Completed HM-061 must unlock HM-062")
                        if hm062["status"] == "completed":
                            if hm063["status"] in {"ready", "in_progress"}:
                                require(state["recommended_next_task"] == "HM-063", "Active HM-063 must remain the recommended task")
                            else:
                                require(hm063["status"] in {"planned", "completed"}, "HM-063 has an unsupported state")
                                require(release_fallbacks, "A planned or completed HM-063 requires another selectable task")
                                require(state["recommended_next_task"] == release_fallbacks[0], "A planned or completed HM-063 must recommend the first selectable fallback")
                        else:
                            require(state["recommended_next_task"] == "HM-062", "Completed HM-061 must recommend HM-062")
                    else:
                        require(state["recommended_next_task"] == "HM-061", "Active HM-061 must remain the recommended task")
                else:
                    require(state["recommended_next_task"] == "HM-060", "Active HM-060 must remain the recommended task")
            else:
                require(state["recommended_next_task"] == "HM-059", "Active HM-059 must remain the recommended task")
        else:
            require(state["recommended_next_task"] == "HM-058", "Active HM-058 must remain the recommended task")
        require(
            state["validation"]["live_browser_harness"]["task_scope_cases"] == (33 if hm059["status"] == "completed" else 32),
            "HM-043 browser-case count mismatch",
        )
        require(
            state["validation"]["live_browser_harness"]["html_fixture_files"] == (30 if hm059["status"] == "completed" else 29),
            "HM-043 HTML-fixture count mismatch",
        )
        require(
            state["validation"]["live_task_area_gate"]["api_schema_changed"] is True,
            "HM-043 must record its additive live schema change",
        )
        hm043_evidence = load("evidence/live_adapter_smoke.json")
        require(
            hm043_evidence.get("schema_version") in {"human-mode-live-adapter-smoke/1.1", "human-mode-live-adapter-smoke/1.2", "human-mode-live-adapter-smoke/1.3", "human-mode-live-adapter-smoke/1.4"},
            "Live-adapter evidence schema mismatch",
        )
        require(hm043_evidence.get("task") in {"HM-043", "HM-058", "HM-059", "HM-060"}, "Live-adapter evidence task mismatch")
        require(hm043_evidence.get("status") == "pass", "Completed HM-043 requires passing browser evidence")
        require(hm043_evidence.get("browser_error_total") == 0, "Completed HM-043 requires zero browser errors")
        require(hm043_evidence.get("errors") == [], "Completed HM-043 evidence must have no errors")
        hm043_cases = hm043_evidence.get("adversarial_scope_fixtures", [])
        require(len(hm043_cases) == (33 if hm059["status"] == "completed" else 32), "Live-adapter evidence case count mismatch")
        require(
            {
                "stable_radio_group_identity_and_choice_sources",
                "stable_checkbox_group_identity_and_choice_sources",
                "ambiguous_control_identity",
                "multiple_radio_groups_fail_closed",
                "composite_radio_fieldset_fails_closed",
                "long_prefix_radio_names_fail_closed",
                "whitespace_distinct_radio_names_fail_closed",
                "external_native_radio_peer_fails_closed",
                "radio_form_override_fails_closed",
                "captured_highlight_replacement_drift",
                "captured_highlight_duplicate_selector_drift",
            }.issubset(hm043_cases),
            "HM-043 evidence is missing a required identity or grouping case",
        )
        if hm059["status"] == "completed":
            require(
                "supported_profile_descendant_narrowing_and_drift" in hm043_cases,
                "HM-059 evidence is missing the supported-profile browser case",
            )
    if hm058["status"] == "completed":
        hm058_evidence = load("evidence/live_adapter_smoke.json")
        require(hm058_evidence.get("schema_version") in {"human-mode-live-adapter-smoke/1.2", "human-mode-live-adapter-smoke/1.3", "human-mode-live-adapter-smoke/1.4"}, "HM-058 regression evidence schema mismatch")
        require(hm058_evidence.get("task") in {"HM-058", "HM-059", "HM-060"}, "HM-058 regression evidence task mismatch")
        require(hm058_evidence.get("status") == "pass", "Completed HM-058 requires passing browser evidence")
        require(hm058_evidence.get("browser_error_total") == 0, "Completed HM-058 requires zero browser errors")
        for field in (
            "loopback_service_address",
            "runtime_negotiation",
            "content_protocol",
            "isolated_compile_contract",
            "version_mismatch_handling",
            "unsafe_result_handling",
            "result_binding",
            "legacy_service_address",
            "raw_service_error_text",
        ):
            require(str(hm058_evidence.get(field, "")).startswith("pass"), f"HM-058 evidence missing passing {field}")
        runtime_state = state["validation"]["extension_runtime_boundary"]
        require(runtime_state["status"] in {"pass_hm058", "pass_hm059_profiles"}, "HM-058 runtime state mismatch")
        require(runtime_state["product_route_count"] == 4, "HM-058 extension service must expose four product routes")
        require(runtime_state["model_wording"] is False, "HM-058 extension service must disable model wording")
        require(runtime_state["remote_addresses"] is False, "HM-058 extension service must reject remote addresses")
        require(runtime_state["manifest_permissions_changed"] is False, "HM-058 must not change extension permissions")
    if hm059["status"] == "completed":
        hm059_evidence = load("evidence/live_adapter_smoke.json")
        require(hm059_evidence.get("schema_version") in {"human-mode-live-adapter-smoke/1.3", "human-mode-live-adapter-smoke/1.4"}, "HM-059 evidence schema mismatch")
        require(hm059_evidence.get("task") in {"HM-059", "HM-060"}, "HM-059 evidence task mismatch")
        require(hm059_evidence.get("status") == "pass", "Completed HM-059 requires passing browser evidence")
        require(hm059_evidence.get("browser_error_total") == 0, "Completed HM-059 requires zero browser errors")
        for field in (
            "profile_registry",
            "profile_descendant_narrowing",
            "profile_option_fingerprint",
            "profile_pending_suppression",
            "profile_post_compile_recheck",
            "redirect_handling",
        ):
            require(str(hm059_evidence.get(field, "")).startswith("pass"), f"HM-059 evidence missing passing {field}")
        profile = load("static/profiles/bank-of-canada-currency-converter.json")
        require(profile.get("verification_status") == "migration-pending", "Migrated public profile must remain pending")
        require(profile.get("claims") == {
            "website_approved": False,
            "website_endorsed": False,
            "website_manifest_backed": False,
        }, "Supported profile must not claim website authority")
        require(all(
            len(control.get("option_labels", [])) == control.get("option_count")
            for control in profile.get("expected", {}).get("controls", [])
        ), "Supported profile option labels must exactly match declared counts")
        profile_state = state["validation"]["supported_site_profiles"]
        require(profile_state["status"] == "pass_hm059_strict_registry_and_browser_gates", "HM-059 state mismatch")
        require(profile_state["verified_profiles"] == 0, "Migration must not invent a verified profile")
        require(profile_state["migration_pending_profiles"] == 1, "HM-059 pending-profile count mismatch")
        require(profile_state["profile_data_in_compile_request"] is False, "Profiles must remain outside compile requests")
    if hm060["status"] == "completed":
        hm060_evidence = load("evidence/live_adapter_smoke.json")
        require(hm060_evidence.get("schema_version") == "human-mode-live-adapter-smoke/1.4", "HM-060 evidence schema mismatch")
        require(hm060_evidence.get("task") == "HM-060", "HM-060 evidence task mismatch")
        require(hm060_evidence.get("status") == "pass", "Completed HM-060 requires passing browser evidence")
        require(hm060_evidence.get("browser_error_total") == 0, "Completed HM-060 requires zero browser errors")
        for field in (
            "clearstep_step_review",
            "clearstep_keyboard_navigation",
            "clearstep_visible_help",
            "clearstep_navigation_authority",
            "local_step_narration",
            "focus_hierarchy",
            "trust_hierarchy",
            "panel_text_floor",
            "panel_narrow_reflow",
            "panel_reduced_motion",
        ):
            require(str(hm060_evidence.get(field, "")).startswith("pass"), f"HM-060 evidence missing passing {field}")
        presentation_state = state["validation"]["extension_presentation"]
        require(presentation_state["status"] == "pass_hm060_automated_normal_chrome_review_pending", "HM-060 state mismatch")
        require(presentation_state["website_actions_used"] == 0, "HM-060 presentation must retain zero website actions")
        require(presentation_state["normal_chrome_visual_and_audible_review"] == "pending", "HM-060 normal-Chrome review must remain pending")
    extension_task = next(task for task in tasks if task["id"] == "HM-041")
    extension_runtime = state["working_product"]["true_unpacked_mv3_runtime"]
    if extension_task["status"] == "completed":
        require(extension_runtime.startswith("pass_"), "Completed HM-041 must name a passing unpacked runtime")
        extension_evidence = load("evidence/extension_e2e.json")
        require(extension_evidence.get("task") == "HM-041", "True-extension evidence task mismatch")
        require(extension_evidence.get("status") == "pass", "Completed HM-041 requires passing true-extension evidence")
        require(extension_evidence.get("errors") == [], "Completed HM-041 evidence must have no browser errors")
    else:
        require(extension_runtime == "not_run", "Do not overclaim unpacked runtime before HM-041 completes")

    demo_task = next(task for task in tasks if task["id"] == "HM-046")
    if demo_task["status"] == "completed":
        demo_evidence = load("evidence/approved_live_demo_preflight.json")
        require(demo_evidence.get("task") == "HM-046", "Public-demo evidence task mismatch")
        require(demo_evidence.get("status") == "pass", "Completed HM-046 requires a passing public preflight")
        require(demo_evidence.get("public_access", {}).get("robots_allows_page") is True, "Public demo page must be allowed by robots.txt")
        require(demo_evidence.get("public_access", {}).get("final_page_matches") is True, "Public demo must finish on the exact tested page")
        require(demo_evidence.get("privacy", {}).get("field_values_read") == 0, "Public preflight must read zero field values")
        require(demo_evidence.get("authority", {}).get("website_actions_used") == 0, "Public preflight must use zero website actions")
        installed_demo_evidence = load("evidence/approved_live_extension_e2e.json")
        require(installed_demo_evidence.get("status") == "pass", "Completed HM-046 requires a passing installed public-page journey")
        require(installed_demo_evidence.get("permission", {}).get("only_exact_origin_added") is True, "Public-page permission must stay on the exact origin")
        require(installed_demo_evidence.get("permission", {}).get("completed_without_second_permission_gesture") is True, "Trust mode must complete without a second permission gesture")
        require(installed_demo_evidence.get("permission", {}).get("no_second_grant_event") is True, "Trust mode must not add another permission grant")
        require(installed_demo_evidence.get("delivery_and_render", {}).get("compile_responses_forwarded") == 2, "Both public-page compile responses must be forwarded")
        require(installed_demo_evidence.get("delivery_and_render", {}).get("trust_ui_rendered_after_forward") is True, "Trust mode must render after its compile response is forwarded")
        require(installed_demo_evidence.get("privacy", {}).get("field_values_read") == 0, "Installed public journey must read zero field values")
        require(installed_demo_evidence.get("authority", {}).get("website_actions_used") == 0, "Installed public journey must use zero website actions")

    handoff = load("codex/HANDOFF_MANIFEST.json")
    require(handoff["start_file"] == "AGENTS.md", "Codex must start from AGENTS.md")
    ready_ids = {task["id"] for task in tasks if task["status"] == "ready"}
    in_progress_ids = {task["id"] for task in tasks if task["status"] == "in_progress"}
    require(len(in_progress_ids) <= 1, "Only one task may be in progress in the primary handoff")
    selectable_ids = in_progress_ids or ready_ids
    require(
        handoff["next_task"] in selectable_ids,
        "Handoff next task must name the active task, or an existing ready task when none is active",
    )
    if hm061["status"] == "completed":
        if hm062["status"] != "completed":
            expected_handoff = "HM-062"
        elif hm063["status"] in {"ready", "in_progress"}:
            expected_handoff = "HM-063"
        else:
            require(release_fallbacks, "A planned or completed HM-063 requires another handoff task")
            expected_handoff = release_fallbacks[0]
        require(handoff["next_task"] == expected_handoff, "Completed HM-061 must hand off to the active release, feasibility, or partner task")
    elif hm060["status"] == "completed":
        require(handoff["next_task"] == "HM-061", "Completed HM-060 must hand off to HM-061")
    elif hm059["status"] == "completed":
        require(handoff["next_task"] == "HM-060", "Completed HM-059 must hand off to HM-060")
    elif hm058["status"] == "completed":
        require(handoff["next_task"] == "HM-059", "Completed HM-058 must hand off to HM-059")
    elif hm043["status"] == "completed":
        require(handoff["next_task"] == "HM-058", "Completed HM-043 must hand off to HM-058")
    for path in handoff["required_reading"] + handoff["machine_contracts"]:
        require((ROOT / path).exists(), f"Handoff references missing path: {path}")

    matrix = load("codex/VALIDATION_MATRIX.json")
    invariant_ids = {item["id"] for item in matrix.get("invariants", [])}
    require({"INV-PRIV-001", "INV-AUTH-001", "INV-SEM-001", "INV-EXT-001"}.issubset(invariant_ids), "Core validation invariants missing")
    if hm043["status"] == "completed":
        require({"INV-ID-001", "INV-GROUP-001"}.issubset(invariant_ids), "HM-043 identity/group invariants missing")
    if hm058["status"] == "completed":
        require("INV-RUNTIME-001" in invariant_ids, "HM-058 runtime invariant missing")
    if hm059["status"] == "completed":
        require("INV-PROFILE-001" in invariant_ids, "HM-059 profile invariant missing")
    if hm060["status"] == "completed":
        require("INV-PRES-001" in invariant_ids, "HM-060 presentation invariant missing")

    # Basic secret-pattern scan over handoff text. Placeholder values are allowed.
    joined = "\n".join((ROOT / name).read_text(encoding="utf-8", errors="ignore") for name in required if (ROOT / name).suffix in {".md", ".json", ".sh"})
    require(not re.search(r"sk-[A-Za-z0-9]{20,}", joined), "Potential API key found in handoff")
    print(f"PASS: {len(required)} handoff files, {len(tasks)} task contracts, validation matrix, and no secret patterns")


if __name__ == "__main__":
    main()
