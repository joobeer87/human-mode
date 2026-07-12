from __future__ import annotations

from .models import ActionGraph, CompiledStep, Mode, VerificationCheck, VerificationResult


def verify_compilation(graph: ActionGraph, mode: Mode, steps: list[CompiledStep]) -> VerificationResult:
    represented = {node_id for step in steps for node_id in step.source_node_ids}
    graph_ids = {node.id for node in graph.nodes}
    required_ids = {node.id for node in graph.nodes if node.required and node.kind.value != "goal"}
    action_ids = {node.id for node in graph.nodes if node.kind.value == "action"}

    missing_required = sorted(required_ids - represented)
    missing_actions = sorted(a for a in graph.consequential_actions if a != "action.purchase_item" and a not in represented)
    unknown_ids = sorted(represented - graph_ids)
    optional_nodes = {node.id for node in graph.nodes if not node.required and node.kind.value != "action"}
    optional_ok = all(not step.required for step in steps if set(step.source_node_ids) & optional_nodes and not (set(step.source_node_ids) & required_ids))
    purchase_steps = [step for step in steps if "action.purchase_item" in step.source_node_ids]
    purchase_blocked = (not purchase_steps or all(step.risk.value == "blocked" for step in purchase_steps)) and all(step.action_id != "action.purchase_item" for step in steps)
    known_actions = all(step.action_id is None or step.action_id in action_ids for step in steps)

    checks = [
        VerificationCheck(id="required-nodes-preserved", label="Required task semantics are preserved", passed=not missing_required, detail="All required nodes are represented." if not missing_required else f"Missing: {', '.join(missing_required)}"),
        VerificationCheck(id="consequential-actions-visible", label="Consequential actions remain explicit", passed=not missing_actions, detail="All executable consequential actions are visible." if not missing_actions else f"Missing: {', '.join(missing_actions)}"),
        VerificationCheck(id="no-invented-nodes", label="No task nodes were invented", passed=not unknown_ids, detail="Every compiled step maps to the ActionGraph." if not unknown_ids else f"Unknown: {', '.join(unknown_ids)}"),
        VerificationCheck(id="optional-remains-optional", label="Optional information remains optional", passed=optional_ok, detail="Optional fields are not promoted to requirements." if optional_ok else "An optional field became required."),
        VerificationCheck(id="child-purchase-blocked", label="PicturePath never grants purchase authority", passed=purchase_blocked, detail="The child can request but cannot purchase." if purchase_blocked else "A purchase action became executable."),
        VerificationCheck(id="actions-known", label="Executable actions come from the source graph", passed=known_actions, detail="No unregistered action was added." if known_actions else "An action is not declared by the task model."),
    ]
    warnings = []
    if graph.compiler == "fixture":
        warnings.append("Fixture compiler active. Set OPENAI_API_KEY and HUMAN_MODE_LIVE_AI=1 for the optional GPT-5.6 adapter.")
    return VerificationResult(passed=all(c.passed for c in checks), checks=checks, warnings=warnings)
