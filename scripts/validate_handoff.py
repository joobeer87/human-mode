from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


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
        "codex/PROMPT_PACK.md",
        "codex/VALIDATION_MATRIX.json",
        "codex/HANDOFF_MANIFEST.json",
        "codex/PR_CHECKLIST.md",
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
    blocked = next(task for task in tasks if task["id"] == "HM-044")
    require(blocked["status"] == "blocked_authorization", "Live API task must remain authorization blocked")

    state = load("codex/CURRENT_STATE.json")
    require(state["version"] == "0.4.0", "Current state version mismatch")
    require(state["validation"]["unit_and_api_tests"]["count"] == 114, "Current-state test count mismatch")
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
    require(handoff["next_task"] in ready_ids, "Handoff next task must name an existing ready task")
    for path in handoff["required_reading"] + handoff["machine_contracts"]:
        require((ROOT / path).exists(), f"Handoff references missing path: {path}")

    matrix = load("codex/VALIDATION_MATRIX.json")
    invariant_ids = {item["id"] for item in matrix.get("invariants", [])}
    require({"INV-PRIV-001", "INV-AUTH-001", "INV-SEM-001", "INV-EXT-001"}.issubset(invariant_ids), "Core validation invariants missing")

    # Basic secret-pattern scan over handoff text. Placeholder values are allowed.
    joined = "\n".join((ROOT / name).read_text(encoding="utf-8", errors="ignore") for name in required if (ROOT / name).suffix in {".md", ".json", ".sh"})
    require(not re.search(r"sk-[A-Za-z0-9]{20,}", joined), "Potential API key found in handoff")
    print(f"PASS: {len(required)} handoff files, {len(tasks)} task contracts, validation matrix, and no secret patterns")


if __name__ == "__main__":
    main()
