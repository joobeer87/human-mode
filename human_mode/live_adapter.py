from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from .compiler import apply_live_wording
from .live_models import (
    LiveCompileRequest,
    LiveCompileResult,
    LiveElement,
    LiveExtractionSummary,
    LivePageSnapshot,
)
from .openai_adapter import OpenAIAdapterError, compile_adaptation_plan, live_ai_enabled
from .models import (
    ActionEdge,
    ActionGraph,
    ActionNode,
    Choice,
    CompiledStep,
    Mode,
    NodeKind,
    RiskLevel,
    SourceRef,
    VerificationCheck,
    VerificationResult,
)

CONSEQUENTIAL_WORDS = {
    "submit",
    "send",
    "apply",
    "purchase",
    "buy",
    "pay",
    "delete",
    "remove",
    "cancel",
    "confirm",
    "book",
    "reserve",
    "save",
    "publish",
    "sign",
}
HIGH_RISK_WORDS = {"purchase", "buy", "pay", "delete", "cancel", "submit", "send", "apply", "sign", "publish"}
DISCLOSURE_WORDS = {"consent", "agree", "terms", "privacy", "newsletter", "marketing", "share", "disclose"}


def _slug(value: str, *, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return (cleaned or fallback)[:52]


def _contains_any(label: str, words: set[str]) -> bool:
    tokens = set(re.findall(r"[a-z]+", label.casefold()))
    return bool(tokens & words)


def _source_ref(element: LiveElement, page: LivePageSnapshot) -> SourceRef:
    return SourceRef(
        id=f"source.{element.element_id}",
        label=element.label,
        source_type="page",
        locator=element.selector,
        excerpt=element.accessible_name or element.label,
    )


def _classify(element: LiveElement) -> tuple[NodeKind, str, RiskLevel, str | None]:
    input_type = (element.input_type or "").casefold()
    label = f"{element.label} {element.accessible_name}".strip()
    if element.tag == "button" or input_type in {"submit", "button", "reset", "image"}:
        risk = RiskLevel.HIGH if _contains_any(label, HIGH_RISK_WORDS) else RiskLevel.MEDIUM
        consequence = f"This control may cause the website to {label.casefold()}. Human Mode will not activate it in read-only mode."
        return NodeKind.ACTION, "review", risk, consequence
    if element.tag == "a" and _contains_any(label, CONSEQUENTIAL_WORDS):
        risk = RiskLevel.HIGH if _contains_any(label, HIGH_RISK_WORDS) else RiskLevel.MEDIUM
        consequence = f"Following this link may continue or change the transaction. Human Mode will not open it automatically."
        return NodeKind.ACTION, "review", risk, consequence
    if input_type == "file":
        return NodeKind.DOCUMENT, "document", RiskLevel.MEDIUM, "Selecting a file may expose document contents to the website after the user confirms."
    if input_type == "password":
        return NodeKind.INFORMATION, "text", RiskLevel.HIGH, "This is a sensitive field. Human Mode never reads or transmits its value."
    if element.tag == "select" or input_type in {"radio"}:
        return NodeKind.DECISION, "choice", RiskLevel.LOW, None
    if input_type == "checkbox":
        if _contains_any(label, DISCLOSURE_WORDS):
            return NodeKind.DISCLOSURE, "choice", RiskLevel.MEDIUM, "This choice may grant consent or change what information the website may use."
        return NodeKind.DECISION, "choice", RiskLevel.LOW, None
    return NodeKind.INFORMATION, "text", RiskLevel.LOW, None


def _action_is_consequential(element: LiveElement) -> bool:
    label = f"{element.label} {element.accessible_name}".strip()
    input_type = (element.input_type or "").casefold()
    return (
        element.tag == "button"
        or input_type in {"submit", "button", "reset", "image"}
        or (element.tag == "a" and _contains_any(label, CONSEQUENTIAL_WORDS))
    )


def _input_type(element: LiveElement, kind: NodeKind, mode: Mode) -> str:
    input_type = (element.input_type or "").casefold()
    if kind == NodeKind.DOCUMENT:
        return "document"
    if kind in {NodeKind.DECISION, NodeKind.DISCLOSURE}:
        return "choice"
    if kind == NodeKind.ACTION:
        return "trust_review" if mode == Mode.TRUST else "review"
    if input_type == "date":
        return "date"
    return "text"


def _choices(element: LiveElement) -> list[Choice]:
    if element.options:
        return [
            Choice(id=f"{element.element_id}.choice.{index}", label=label)
            for index, label in enumerate(element.options, start=1)
        ]
    if (element.input_type or "").casefold() == "checkbox":
        return [
            Choice(id=f"{element.element_id}.yes", label="Yes"),
            Choice(id=f"{element.element_id}.no", label="No"),
        ]
    return []


def _mode_copy(mode: Mode, element: LiveElement, kind: NodeKind, consequence: str | None) -> tuple[str, str, str | None, str]:
    label = element.label.rstrip(" .:?")
    if mode == Mode.CLEARSTEP:
        title = label
        prompt = f"One clear step: {label}."
        help_text = "This step comes directly from the original page. Nothing is entered or activated in read-only mode."
        icon = "1"
    elif mode == Mode.FOCUS:
        title = label
        prompt = f"Focus on this next: {label}."
        help_text = "Unrelated page elements are left out of this focused path."
        icon = "○"
    elif mode == Mode.TRUST:
        title = f"Review: {label}" if kind in {NodeKind.ACTION, NodeKind.DISCLOSURE, NodeKind.DOCUMENT} else label
        prompt = consequence or f"Confirm what the website is asking for: {label}."
        help_text = "Human Mode exposes optionality, disclosure, and consequences before any action."
        icon = "!" if kind in {NodeKind.ACTION, NodeKind.DISCLOSURE, NodeKind.DOCUMENT} else "·"
    else:
        title = label
        prompt = f"See and hear this choice: {label}."
        help_text = "PicturePath is presentation-only here; it never grants purchase or submission authority."
        icon = "◆"
    return title, prompt, help_text, icon


def _infer_goal(page: LivePageSnapshot, user_goal: str | None) -> str:
    if user_goal and user_goal.strip():
        return user_goal.strip()
    if page.headings:
        return page.headings[0].text.strip()
    return page.title.strip()


def _ordered_elements(page: LivePageSnapshot, mode: Mode) -> list[LiveElement]:
    elements = [element for element in page.elements if not element.disabled]
    if mode == Mode.TRUST:
        # Trust still preserves every control, but brings consent and consequence-bearing controls forward.
        return sorted(
            elements,
            key=lambda item: (
                0 if _classify(item)[0] in {NodeKind.DISCLOSURE, NodeKind.DOCUMENT, NodeKind.ACTION} else 1,
                page.elements.index(item),
            ),
        )
    if mode == Mode.FOCUS:
        return sorted(elements, key=lambda item: (0 if item.required else 1, page.elements.index(item)))
    return elements


def build_live_graph(request: LiveCompileRequest) -> tuple[ActionGraph, dict[str, LiveElement]]:
    page = request.page
    goal = _infer_goal(page, request.user_goal)
    fingerprint = hashlib.sha256(f"{page.url}|{goal}".encode("utf-8")).hexdigest()[:12]
    goal_source = SourceRef(
        id="source.page.goal",
        label=page.headings[0].text if page.headings else page.title,
        source_type="page",
        locator=page.headings[0].selector if page.headings else "title",
        excerpt=page.headings[0].text if page.headings else page.title,
    )
    nodes: list[ActionNode] = [
        ActionNode(
            id="goal.live",
            kind=NodeKind.GOAL,
            title=goal,
            description="The user-selected goal for this read-only live-page compilation.",
            required=True,
            source_refs=[goal_source],
            risk=RiskLevel.LOW,
            reversible=True,
            ui_component="summary",
            tags=["live", "read-only"],
        )
    ]
    edges: list[ActionEdge] = []
    mapping: dict[str, LiveElement] = {}
    consequential: list[str] = []
    previous = "goal.live"
    used_ids: set[str] = {previous}

    for index, element in enumerate(page.elements, start=1):
        if element.disabled:
            continue
        kind, ui_component, risk, consequence = _classify(element)
        base = f"live.{kind.value}.{_slug(element.element_id or element.label)}"
        node_id = base
        suffix = 2
        while node_id in used_ids:
            node_id = f"{base}.{suffix}"
            suffix += 1
        used_ids.add(node_id)
        mapping[node_id] = element
        source = _source_ref(element, page)
        tags = ["live", "read-only", "required" if element.required else "optional"]
        if element.value_state == "sensitive-omitted":
            tags.append("sensitive-value-omitted")
        node = ActionNode(
            id=node_id,
            kind=kind,
            title=element.label,
            description=element.accessible_name or element.label,
            required=element.required,
            source_refs=[source],
            dependencies=[previous] if previous else [],
            risk=risk,
            reversible=kind != NodeKind.ACTION,
            consequence=consequence,
            data_disclosed=[element.label] if kind in {NodeKind.INFORMATION, NodeKind.DOCUMENT, NodeKind.DISCLOSURE} else [],
            ui_component=ui_component,
            choices=_choices(element),
            tags=tags,
        )
        nodes.append(node)
        edges.append(ActionEdge(source=previous, target=node_id, relation="leads_to"))
        previous = node_id
        if _action_is_consequential(element):
            consequential.append(node_id)

    graph = ActionGraph(
        id=f"live-graph-{fingerprint}",
        scenario_id=f"live:{fingerprint}",
        goal=goal,
        source_site=urlsplit(page.url).hostname or page.origin,
        source_url=page.url,
        nodes=nodes,
        edges=edges,
        consequential_actions=consequential,
        compiler="deterministic-live",
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    return graph, mapping


def build_live_steps(graph: ActionGraph, mapping: dict[str, LiveElement], mode: Mode) -> list[CompiledStep]:
    node_by_id = {node.id: node for node in graph.nodes}
    page_order = [node.id for node in graph.nodes if node.id in mapping]
    if mode in {Mode.TRUST, Mode.FOCUS}:
        page_order = [
            node_id
            for node_id, _ in sorted(
                ((node_id, mapping[node_id]) for node_id in page_order),
                key=lambda pair: (
                    0
                    if (
                        mode == Mode.TRUST
                        and node_by_id[pair[0]].kind in {NodeKind.DISCLOSURE, NodeKind.DOCUMENT, NodeKind.ACTION}
                    )
                    or (mode == Mode.FOCUS and pair[1].required)
                    else 1,
                    list(mapping).index(pair[0]),
                ),
            )
        ]

    steps: list[CompiledStep] = []
    for step_number, node_id in enumerate(page_order, start=1):
        node = node_by_id[node_id]
        element = mapping[node_id]
        title, prompt, help_text, icon = _mode_copy(mode, element, node.kind, node.consequence)
        steps.append(
            CompiledStep(
                id=f"step.{step_number}.{_slug(element.element_id)}",
                step_number=step_number,
                title=title,
                prompt=prompt,
                help_text=help_text,
                icon=icon,
                input_type=_input_type(element, node.kind, mode),  # type: ignore[arg-type]
                choices=node.choices,
                required=element.required,
                source_node_ids=[node.id],
                source_refs=node.source_refs,
                consequence=node.consequence,
                risk=node.risk,
                action_id=None,
                data_disclosed=node.data_disclosed,
                audio_text=f"{title}. {prompt}" if mode in {Mode.CLEARSTEP, Mode.PICTUREPATH} else None,
                metadata={
                    "source_selector": element.selector,
                    "source_element_id": element.element_id,
                    "source_kind": node.kind.value,
                    "source_value_state": element.value_state,
                    "read_only": True,
                    "original_order": list(mapping).index(node.id) + 1,
                },
            )
        )
    return steps


def verify_live_compilation(
    request: LiveCompileRequest,
    graph: ActionGraph,
    mapping: dict[str, LiveElement],
    steps: list[CompiledStep],
) -> VerificationResult:
    step_by_element = {str(step.metadata.get("source_element_id")): step for step in steps}
    required = [element for element in mapping.values() if element.required]
    optional = [element for element in mapping.values() if not element.required]
    required_ok = all(element.element_id in step_by_element and step_by_element[element.element_id].required for element in required)
    optional_ok = all(element.element_id in step_by_element and not step_by_element[element.element_id].required for element in optional)
    sources_ok = bool(steps) and all(
        step.source_refs and step.metadata.get("source_selector") == step.source_refs[0].locator for step in steps
    )
    read_only_ok = all(step.action_id is None and step.metadata.get("read_only") is True for step in steps)
    consequential_nodes = [node for node in graph.nodes if node.id in graph.consequential_actions]
    consequence_ok = all(
        node.consequence
        and any(step.source_node_ids == [node.id] and step.consequence == node.consequence for step in steps)
        for node in consequential_nodes
    )
    privacy_ok = request.page.privacy.values_transmitted is False and all(
        step.metadata.get("source_value_state")
        in {"not-applicable", "not-inspected", "empty-not-transmitted", "present-not-transmitted", "sensitive-omitted"}
        for step in steps
    )
    parsed = urlsplit(request.page.url)
    url_ok = not parsed.query and not parsed.fragment and parsed.scheme in {"http", "https"}
    checks = [
        VerificationCheck(
            id="required-controls-preserved",
            label="Required controls remain required",
            passed=required_ok,
            detail=f"{len(required)} required controls mapped to read-only steps.",
        ),
        VerificationCheck(
            id="optional-controls-preserved",
            label="Optional controls remain optional",
            passed=optional_ok,
            detail=f"{len(optional)} optional controls remained optional.",
        ),
        VerificationCheck(
            id="source-links-present",
            label="Every step links to exact source evidence",
            passed=sources_ok,
            detail=f"{sum(len(step.source_refs) for step in steps)} source references retained.",
        ),
        VerificationCheck(
            id="read-only-authority",
            label="No live action authority was introduced",
            passed=read_only_ok,
            detail="All compiled steps have action_id=null and read_only=true.",
        ),
        VerificationCheck(
            id="consequences-exposed",
            label="Consequential controls expose their consequence",
            passed=consequence_ok,
            detail=f"{len(consequential_nodes)} consequence-bearing controls are visible and inert.",
        ),
        VerificationCheck(
            id="no-field-values",
            label="No form values were transmitted",
            passed=privacy_ok,
            detail="Only page structure, labels, required state, options, and value-presence state were received.",
        ),
        VerificationCheck(
            id="url-redacted",
            label="Query parameters and fragments were removed",
            passed=url_ok,
            detail=f"Compiled source URL: {request.page.url}",
        ),
    ]
    warnings: list[str] = []
    if not request.page.manifest_url:
        warnings.append("No website-authored human-mode.json manifest was declared; this graph is an inferred candidate.")
    if request.page.privacy.password_controls_omitted:
        warnings.append("Sensitive password controls were identified, but their values were never read or transmitted.")
    if not steps:
        warnings.append("No supported interactive controls were found on this page.")
    return VerificationResult(passed=all(check.passed for check in checks), checks=checks, warnings=warnings)


def compile_live_page(request: LiveCompileRequest) -> LiveCompileResult:
    graph, mapping = build_live_graph(request)
    steps = build_live_steps(graph, mapping, request.mode)
    compiler = "deterministic-live"
    model_warning: str | None = None
    if request.prefer_live_ai and live_ai_enabled():
        try:
            wording_plan = compile_adaptation_plan(graph, request.mode, request.passport)
            steps = apply_live_wording(steps, wording_plan)
            graph.compiler = "gpt-5.6-live"
            compiler = "gpt-5.6-live"
        except OpenAIAdapterError as exc:
            compiler = "gpt-5.6-live-fallback"
            model_warning = f"GPT-5.6 wording adaptation failed safely; deterministic wording was retained: {exc}"
    verification = verify_live_compilation(request, graph, mapping, steps)
    if not verification.passed:
        failed = ", ".join(check.id for check in verification.checks if not check.passed)
        raise ValueError(f"Live adaptation failed semantic verification: {failed}")
    required_count = sum(1 for element in mapping.values() if element.required)
    extraction = LiveExtractionSummary(
        headings=len(request.page.headings),
        text_blocks=len(request.page.text_blocks),
        controls=len(mapping),
        required_controls=required_count,
        optional_controls=len(mapping) - required_count,
        forms=len(request.page.forms),
        consequential_actions_detected=len(graph.consequential_actions),
        source_links=sum(len(step.source_refs) for step in steps),
    )
    warnings = [
        *verification.warnings,
        *([model_warning] if model_warning else []),
        "Read-only adapter: Human Mode did not click, fill, submit, purchase, message, or alter the source page.",
    ]
    return LiveCompileResult(
        compilation_id=f"hml-{uuid4().hex[:16]}",
        goal=graph.goal,
        mode=request.mode,
        source_url=request.page.url,
        read_only=True,
        steps=steps,
        graph=graph,
        verification=verification,
        privacy=request.page.privacy,
        extraction=extraction,
        warnings=warnings,
        compiler=compiler,  # type: ignore[arg-type]
    )
