from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from .compiler import apply_live_wording
from .live_models import (
    LiveCompileRequest,
    LiveCompileResult,
    LiveControlGroup,
    LiveElement,
    LiveExtractionSummary,
    LivePageSnapshot,
)
from .openai_adapter import OpenAIAdapterError, compile_adaptation_plan, live_ai_enabled
from .plain_language import PlainLanguageError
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


@dataclass(frozen=True)
class _LiveBinding:
    semantic_id: str
    label: str
    selector: str
    members: tuple[LiveElement, ...]
    original_order: int
    group: LiveControlGroup | None = None

    @property
    def required(self) -> bool:
        if self.group is None:
            return self.members[0].required
        if self.group.kind == "radio":
            return self.group.required
        return self.group.required or any(member.required for member in self.members)

    @property
    def minimum_selections(self) -> int:
        if self.group is None:
            return 1 if self.required else 0
        if self.group.kind == "radio":
            return 1 if self.group.required else 0
        required_members = sum(1 for member in self.members if member.required)
        return max(1 if self.group.required else 0, required_members)


def _slug(value: str, *, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return (cleaned or fallback)[:52]


def _contains_any(label: str, words: set[str]) -> bool:
    tokens = set(re.findall(r"[a-z]+", label.casefold()))
    return bool(tokens & words)


def _canonical_digest(value: object, *, length: int) -> str:
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:length]


def _stable_source_ref_id(
    namespace: str,
    raw_id: str,
    selector: str,
    *,
    readable_id: str | None = None,
) -> str:
    digest = _canonical_digest(
        {"namespace": namespace, "raw_id": raw_id, "selector": selector},
        length=16,
    )
    readable = _slug(readable_id or raw_id, fallback=namespace)
    return f"source.{namespace}.{readable}.{digest}"


def _combined_label(element: LiveElement) -> str:
    """Keep distinct label evidence without repeating identical accessible text."""
    parts: list[str] = []
    seen: set[str] = set()
    for value in (element.label, element.accessible_name):
        cleaned = re.sub(r"\s+", " ", value).strip()
        key = cleaned.casefold()
        if cleaned and key not in seen:
            parts.append(cleaned)
            seen.add(key)
    return " ".join(parts)


def _display_status_label(label: str, required: bool) -> str:
    """Remove a duplicated trailing status word that the UI shows separately."""
    label = label.rstrip(" .:?")
    status = "required" if required else "optional"
    return re.sub(rf"\s+{status}$", "", label, flags=re.IGNORECASE).strip()


def _display_label(element: LiveElement) -> str:
    return _display_status_label(element.label, element.required)


def _source_ref(element: LiveElement, page: LivePageSnapshot) -> SourceRef:
    return SourceRef(
        id=_stable_source_ref_id("element", element.element_id, element.selector),
        label=element.label,
        source_type="page",
        locator=element.selector,
        excerpt=element.accessible_name or element.label,
    )


def _group_source_ref(group: LiveControlGroup) -> SourceRef:
    return SourceRef(
        id=_stable_source_ref_id("group", group.group_id, group.selector),
        label=group.label,
        source_type="page",
        locator=group.selector,
        excerpt=group.label,
    )


def _binding_source_refs(binding: _LiveBinding, page: LivePageSnapshot) -> list[SourceRef]:
    member_refs = [_source_ref(member, page) for member in binding.members]
    if binding.group is None:
        return member_refs
    return [_group_source_ref(binding.group), *member_refs]


def _classify(element: LiveElement) -> tuple[NodeKind, str, RiskLevel, str | None]:
    input_type = (element.input_type or "").casefold()
    label = _combined_label(element)
    action_label = _display_label(element).casefold()
    if element.tag == "button" or input_type in {"submit", "button", "reset", "image"}:
        risk = RiskLevel.HIGH if _contains_any(label, HIGH_RISK_WORDS) else RiskLevel.MEDIUM
        consequence = f"Using this website button may {action_label}. Human Mode will not use it."
        return NodeKind.ACTION, "review", risk, consequence
    if element.tag == "a" and _contains_any(label, CONSEQUENTIAL_WORDS):
        risk = RiskLevel.HIGH if _contains_any(label, HIGH_RISK_WORDS) else RiskLevel.MEDIUM
        consequence = "Opening this link may continue or change the task. Human Mode will not open it."
        return NodeKind.ACTION, "review", risk, consequence
    if input_type == "file":
        return NodeKind.DOCUMENT, "document", RiskLevel.MEDIUM, "If you choose this file on the website, the website may receive it. Human Mode will not read or upload it."
    if input_type == "password":
        return NodeKind.INFORMATION, "text", RiskLevel.HIGH, "This is private information. Human Mode never reads or sends what you type."
    if element.tag == "select" or input_type in {"radio"}:
        return NodeKind.DECISION, "choice", RiskLevel.LOW, None
    if input_type == "checkbox":
        if _contains_any(label, DISCLOSURE_WORDS):
            return NodeKind.DISCLOSURE, "choice", RiskLevel.MEDIUM, "This choice may allow the website to use or share information. Check the original page before choosing."
        return NodeKind.DECISION, "choice", RiskLevel.LOW, None
    return NodeKind.INFORMATION, "text", RiskLevel.LOW, None


def _classify_binding(binding: _LiveBinding) -> tuple[NodeKind, str, RiskLevel, str | None]:
    if binding.group is None:
        return _classify(binding.members[0])
    group_evidence = " ".join(
        [binding.label, *(_combined_label(member) for member in binding.members)]
    )
    if _contains_any(group_evidence, DISCLOSURE_WORDS):
        return (
            NodeKind.DISCLOSURE,
            "choice",
            RiskLevel.MEDIUM,
            "One or more of these choices may allow the website to use or share information. Check the original page before choosing.",
        )
    return NodeKind.DECISION, "choice", RiskLevel.LOW, None


def _action_is_consequential(element: LiveElement) -> bool:
    label = _combined_label(element)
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


def _group_choices(binding: _LiveBinding) -> list[Choice]:
    if binding.group is None:
        return []
    choices: list[Choice] = []
    used_ids: set[str] = set()
    for member in binding.members:
        base = f"{binding.group.group_id}.choice.{_slug(member.element_id)}"
        digest = _canonical_digest(
            {"element_id": member.element_id, "selector": member.selector},
            length=32,
        )
        choice_id = f"{base}.{digest}"
        if choice_id in used_ids:
            raise ValueError("Grouped source identities must produce unique choice IDs")
        used_ids.add(choice_id)
        choices.append(
            Choice(
                id=choice_id,
                label=_display_label(member),
                metadata={
                    "source_selector": member.selector,
                    "source_element_id": member.element_id,
                    "source_ref_id": _stable_source_ref_id(
                        "element", member.element_id, member.selector
                    ),
                    "read_only": True,
                    "source_required": member.required,
                    "required": member.required if binding.group.kind == "checkbox" else False,
                },
            )
        )
    return choices


def _mode_copy(
    mode: Mode,
    label: str,
    required: bool,
    kind: NodeKind,
    consequence: str | None,
) -> tuple[str, str, str | None, str]:
    label = _display_status_label(label, required)
    if mode == Mode.CLEARSTEP:
        title = label
        prompts = {
            NodeKind.ACTION: "Review this website button. Human Mode will not use it.",
            NodeKind.DOCUMENT: "The website asks for this file. Human Mode will not open or upload it.",
            NodeKind.DISCLOSURE: "Check what this choice allows before you decide.",
            NodeKind.DECISION: "Choose on the original page when you are ready.",
        }
        prompt = prompts.get(kind, "Use the original page to complete this item.")
        help_text = "This item comes from the original page. Human Mode cannot type, choose, or send anything."
        icon = "1"
    elif mode == Mode.FOCUS:
        title = label
        prompt = "Start with this item on the original page."
        help_text = "Other page items are shown later so you can focus on one part at a time."
        icon = "○"
    elif mode == Mode.TRUST:
        title = f"Review: {label}" if kind in {NodeKind.ACTION, NodeKind.DISCLOSURE, NodeKind.DOCUMENT} else label
        prompt = consequence or "Check what the website is asking for before you continue."
        help_text = "Human Mode shows what is optional, what may be shared, and what a website button may do."
        icon = "!" if kind in {NodeKind.ACTION, NodeKind.DISCLOSURE, NodeKind.DOCUMENT} else "·"
    else:
        title = label
        prompt = "See or hear this choice, then decide on the original page."
        help_text = "PicturePath only changes how this item is shown. It cannot buy or send anything."
        icon = "◆"
    return title, prompt, help_text, icon


def _infer_goal(page: LivePageSnapshot, user_goal: str | None) -> str:
    if user_goal and user_goal.strip():
        return user_goal.strip()
    if page.headings:
        return page.headings[0].text.strip()
    return page.title.strip()


def _build_live_bindings(page: LivePageSnapshot) -> list[_LiveBinding]:
    elements_by_id = {element.element_id: element for element in page.elements}
    group_by_member = {
        member_id: group
        for group in page.control_groups
        for member_id in group.member_element_ids
    }
    emitted_groups: set[str] = set()
    bindings: list[_LiveBinding] = []
    for original_order, element in enumerate(page.elements):
        if element.disabled:
            continue
        group = group_by_member.get(element.element_id)
        if group is None:
            bindings.append(
                _LiveBinding(
                    semantic_id=element.element_id,
                    label=element.label,
                    selector=element.selector,
                    members=(element,),
                    original_order=original_order,
                )
            )
            continue
        if group.group_id in emitted_groups:
            continue
        emitted_groups.add(group.group_id)
        members = tuple(elements_by_id[member_id] for member_id in group.member_element_ids)
        bindings.append(
            _LiveBinding(
                semantic_id=group.group_id,
                label=group.label,
                selector=group.selector,
                members=members,
                original_order=original_order,
                group=group,
            )
        )
    return bindings


def _binding_source_identity(binding: _LiveBinding) -> dict[str, object]:
    return {
        "semantic_id": binding.semantic_id,
        "selector": binding.selector,
        "group_id": binding.group.group_id if binding.group else None,
        "members": sorted(
            ({"element_id": member.element_id, "selector": member.selector} for member in binding.members),
            key=lambda member: (str(member["element_id"]), str(member["selector"])),
        ),
    }


def _binding_node_id(binding: _LiveBinding, kind: NodeKind) -> str:
    digest = _canonical_digest(_binding_source_identity(binding), length=10)
    return f"live.{kind.value}.{_slug(binding.semantic_id)}.{digest}"


def _refresh_graph_identity(graph: ActionGraph, mapping: dict[str, _LiveBinding]) -> None:
    nodes = [node.model_dump(mode="json") for node in graph.nodes]
    edges = [edge.model_dump(mode="json") for edge in graph.edges]
    member_value_states = [
        {
            "node_id": node_id,
            "members": [
                {"element_id": member.element_id, "value_state": member.value_state}
                for member in binding.members
            ],
        }
        for node_id, binding in mapping.items()
    ]
    fingerprint = _canonical_digest(
        {
            "goal": graph.goal,
            "source_site": graph.source_site,
            "source_url": graph.source_url,
            "nodes": nodes,
            "edges": edges,
            "consequential_actions": graph.consequential_actions,
            "member_value_states": member_value_states,
        },
        length=12,
    )
    graph.id = f"live-graph-{fingerprint}"
    graph.scenario_id = f"live:{fingerprint}"


def build_live_graph(request: LiveCompileRequest) -> tuple[ActionGraph, dict[str, _LiveBinding]]:
    page = request.page
    goal = _infer_goal(page, request.user_goal)
    bindings = _build_live_bindings(page)
    goal_label = page.headings[0].text if page.headings else page.title
    goal_selector = page.headings[0].selector if page.headings else "title"
    goal_source = SourceRef(
        id=_stable_source_ref_id(
            "goal",
            page.url,
            goal_selector,
            readable_id="page-goal",
        ),
        label=goal_label,
        source_type="page",
        locator=goal_selector,
        excerpt=goal_label,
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
    mapping: dict[str, _LiveBinding] = {}
    consequential: list[str] = []
    used_ids: set[str] = {"goal.live"}

    for binding in bindings:
        kind, ui_component, risk, consequence = _classify_binding(binding)
        node_id = _binding_node_id(binding, kind)
        if node_id in used_ids:
            raise ValueError("Live source identities must produce unique semantic node IDs")
        used_ids.add(node_id)
        mapping[node_id] = binding
        source_refs = _binding_source_refs(binding, page)
        tags = ["live", "read-only", "required" if binding.required else "optional"]
        if binding.group:
            tags.extend(["control-group", f"control-group-{binding.group.kind}"])
        if any(member.value_state == "sensitive-omitted" for member in binding.members):
            tags.append("sensitive-value-omitted")
        choices = _group_choices(binding) if binding.group else _choices(binding.members[0])
        node = ActionNode(
            id=node_id,
            kind=kind,
            title=binding.label,
            description=binding.label if binding.group else binding.members[0].accessible_name or binding.label,
            required=binding.required,
            source_refs=source_refs,
            dependencies=[],
            risk=risk,
            reversible=kind != NodeKind.ACTION,
            consequence=consequence,
            data_disclosed=(
                [member.label for member in binding.members]
                if kind in {NodeKind.INFORMATION, NodeKind.DOCUMENT, NodeKind.DISCLOSURE}
                else []
            ),
            ui_component=ui_component,
            choices=choices,
            tags=tags,
        )
        nodes.append(node)
        if any(_action_is_consequential(member) for member in binding.members):
            consequential.append(node_id)

    choice_ids = [choice.id for node in nodes for choice in node.choices]
    if len(choice_ids) != len(set(choice_ids)):
        raise ValueError("Live choice IDs must be unique")

    graph = ActionGraph(
        id="live-graph-pending",
        scenario_id="live:pending",
        goal=goal,
        source_site=urlsplit(page.url).hostname or page.origin,
        source_url=page.url,
        nodes=nodes,
        edges=edges,
        consequential_actions=consequential,
        compiler="deterministic-live",
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    _refresh_graph_identity(graph, mapping)
    return graph, mapping


def build_live_steps(graph: ActionGraph, mapping: dict[str, _LiveBinding], mode: Mode) -> list[CompiledStep]:
    node_by_id = {node.id: node for node in graph.nodes}
    page_order = [node.id for node in graph.nodes if node.id in mapping]
    source_order = {node_id: index for index, node_id in enumerate(mapping)}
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
                    source_order[pair[0]],
                ),
            )
        ]

    steps: list[CompiledStep] = []
    for step_number, node_id in enumerate(page_order, start=1):
        node = node_by_id[node_id]
        binding = mapping[node_id]
        title, prompt, help_text, icon = _mode_copy(
            mode,
            binding.label,
            binding.required,
            node.kind,
            node.consequence,
        )
        metadata: dict[str, object] = {
            "source_selector": binding.selector,
            "source_kind": node.kind.value,
            "source_value_state": binding.members[0].value_state,
            "read_only": True,
            "original_order": binding.original_order + 1,
            "source_order": binding.original_order + 1,
            "presentation_order": step_number,
        }
        if binding.group:
            metadata.update(
                {
                    "source_group_id": binding.group.group_id,
                    "source_element_ids": [member.element_id for member in binding.members],
                    "required_source_element_ids": [
                        member.element_id for member in binding.members if member.required
                    ],
                    "selection_mode": "one" if binding.group.kind == "radio" else "many",
                    "minimum_selections": binding.minimum_selections,
                }
            )
        else:
            metadata["source_element_id"] = binding.members[0].element_id
        steps.append(
            CompiledStep(
                id=f"step.{node.id}",
                step_number=step_number,
                title=title,
                prompt=prompt,
                help_text=help_text,
                icon=icon,
                input_type=_input_type(binding.members[0], node.kind, mode),  # type: ignore[arg-type]
                choices=node.choices,
                required=binding.required,
                source_node_ids=[node.id],
                source_refs=node.source_refs,
                consequence=node.consequence,
                risk=node.risk,
                action_id=None,
                data_disclosed=node.data_disclosed,
                audio_text=f"{title}. {prompt}" if mode in {Mode.CLEARSTEP, Mode.PICTUREPATH} else None,
                metadata=metadata,
            )
        )
    return steps


def verify_live_compilation(
    request: LiveCompileRequest,
    graph: ActionGraph,
    mapping: dict[str, _LiveBinding],
    steps: list[CompiledStep],
) -> VerificationResult:
    node_by_id = {node.id: node for node in graph.nodes}
    step_by_node = {
        step.source_node_ids[0]: step
        for step in steps
        if len(step.source_node_ids) == 1
    }
    required = [(node_id, binding) for node_id, binding in mapping.items() if binding.required]
    optional = [(node_id, binding) for node_id, binding in mapping.items() if not binding.required]

    def required_state_preserved(node_id: str, binding: _LiveBinding) -> bool:
        step = step_by_node.get(node_id)
        if step is None or step.required != binding.required:
            return False
        if (
            step.metadata.get("source_order") != binding.original_order + 1
            or step.metadata.get("presentation_order") != step.step_number
        ):
            return False
        if binding.group is None:
            return step.metadata.get("source_element_id") == binding.members[0].element_id
        expected_required_members = [member.element_id for member in binding.members if member.required]
        if (
            step.metadata.get("source_group_id") != binding.group.group_id
            or step.metadata.get("source_element_ids") != [member.element_id for member in binding.members]
            or step.metadata.get("required_source_element_ids") != expected_required_members
            or step.metadata.get("selection_mode") != ("one" if binding.group.kind == "radio" else "many")
            or step.metadata.get("minimum_selections") != binding.minimum_selections
        ):
            return False
        choices_by_element = {
            str(choice.metadata.get("source_element_id")): choice
            for choice in step.choices
        }
        for member in binding.members:
            choice = choices_by_element.get(member.element_id)
            if choice is None:
                return False
            if choice.metadata.get("source_required") != member.required:
                return False
            expected_choice_required = member.required if binding.group.kind == "checkbox" else False
            if choice.metadata.get("required") != expected_choice_required:
                return False
        return True

    required_ok = all(required_state_preserved(node_id, binding) for node_id, binding in required)
    optional_ok = all(required_state_preserved(node_id, binding) for node_id, binding in optional)

    def source_links_preserved(node_id: str, binding: _LiveBinding) -> bool:
        step = step_by_node.get(node_id)
        node = node_by_id.get(node_id)
        if step is None or node is None or not step.source_refs:
            return False
        if step.metadata.get("source_selector") != binding.selector:
            return False
        if step.source_refs != node.source_refs or step.source_refs[0].locator != binding.selector:
            return False
        expected_refs = _binding_source_refs(binding, request.page)
        if step.source_refs != expected_refs:
            return False
        if binding.group is None:
            return True
        refs_by_id = {source.id: source for source in step.source_refs}
        choices_by_element = {
            str(choice.metadata.get("source_element_id")): choice
            for choice in step.choices
        }
        for member in binding.members:
            choice = choices_by_element.get(member.element_id)
            source_ref_id = _stable_source_ref_id("element", member.element_id, member.selector)
            if choice is None or source_ref_id not in refs_by_id:
                return False
            if (
                choice.metadata.get("source_selector") != member.selector
                or choice.metadata.get("source_ref_id") != source_ref_id
                or choice.metadata.get("read_only") is not True
                or refs_by_id[source_ref_id].locator != member.selector
            ):
                return False
        return len(choices_by_element) == len(binding.members)

    sources_ok = bool(steps) and all(
        source_links_preserved(node_id, binding) for node_id, binding in mapping.items()
    )
    read_only_ok = all(step.action_id is None and step.metadata.get("read_only") is True for step in steps)
    consequential_nodes = [node for node in graph.nodes if node.id in graph.consequential_actions]
    consequence_ok = all(
        node.consequence
        and any(step.source_node_ids == [node.id] and step.consequence == node.consequence for step in steps)
        for node in consequential_nodes
    )
    safe_value_states = {
        "not-applicable",
        "not-inspected",
        "empty-not-transmitted",
        "present-not-transmitted",
        "sensitive-omitted",
    }
    privacy_ok = request.page.privacy.values_transmitted is False and all(
        member.value_state in safe_value_states
        for binding in mapping.values()
        for member in binding.members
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
    warnings = ["This is a draft based on the page. Check every step against the original website."]
    if request.page.manifest_url:
        warnings.append("The website lists a Human Mode instructions file, but this version has not checked it yet.")
    if request.page.privacy.password_controls_omitted:
        warnings.append("The page has a password box. Human Mode found the box but never read or sent what was typed in it.")
    grouped_member_ids = {
        member_id
        for group in request.page.control_groups
        for member_id in group.member_element_ids
    }
    radio_controls = sum(
        1
        for element in request.page.elements
        if (element.input_type or "").casefold() == "radio"
        and not element.disabled
        and element.element_id not in grouped_member_ids
    )
    if radio_controls > 1:
        warnings.append(
            "This page has related choices. This version shows each choice separately, so check the original group before choosing."
        )
    if not steps:
        warnings.append("Human Mode could not find any page controls it can show safely.")
    return VerificationResult(passed=all(check.passed for check in checks), checks=checks, warnings=warnings)


def compile_live_page(
    request: LiveCompileRequest,
    *,
    generated_at: str | None = None,
    compilation_id: str | None = None,
) -> LiveCompileResult:
    graph, mapping = build_live_graph(request)
    graph.generated_at = generated_at if generated_at is not None else datetime.now(timezone.utc).isoformat()
    steps = build_live_steps(graph, mapping, request.mode)
    compiler = "deterministic-live"
    model_warning: str | None = None
    if request.prefer_live_ai and live_ai_enabled():
        try:
            wording_plan = compile_adaptation_plan(graph, request.mode, request.passport)
            steps = apply_live_wording(steps, wording_plan, request.mode)
            graph.compiler = "gpt-5.6-live"
            compiler = "gpt-5.6-live"
        except (OpenAIAdapterError, PlainLanguageError):
            compiler = "gpt-5.6-live-fallback"
            model_warning = "AI wording was not used, so Human Mode kept its built-in wording."
    _refresh_graph_identity(graph, mapping)
    verification = verify_live_compilation(request, graph, mapping, steps)
    if not verification.passed:
        failed = ", ".join(check.id for check in verification.checks if not check.passed)
        raise ValueError(f"Live adaptation failed semantic verification: {failed}")
    required_count = sum(1 for binding in mapping.values() if binding.required)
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
        "Human Mode only made a view of this page. It did not click, type, submit, buy, send, or change the original page.",
    ]
    return LiveCompileResult(
        compilation_id=compilation_id if compilation_id is not None else f"hml-{uuid4().hex[:16]}",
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
