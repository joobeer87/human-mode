from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Mode(str, Enum):
    CLEARSTEP = "clearstep"
    PICTUREPATH = "picturepath"
    FOCUS = "focus"
    TRUST = "trust"


class NodeKind(str, Enum):
    GOAL = "goal"
    INFORMATION = "information"
    DECISION = "decision"
    DOCUMENT = "document"
    VALIDATION = "validation"
    DISCLOSURE = "disclosure"
    ACTION = "action"
    SUPPORT = "support"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCKED = "blocked"


class SupportPermissions(StrictModel):
    default: Literal["none", "ask_each_time"] = "none"
    allow_single_question_share: bool = True
    allow_single_field_share: bool = True
    allow_document_excerpt_share: bool = False
    allowed_contacts: list[str] = Field(default_factory=lambda: ["Trusted person", "Trusted supporter"])


class InteractionPassport(StrictModel):
    language: Literal["en-CA", "fr-CA"] = "en-CA"
    instruction_density: Literal["low", "standard"] = "low"
    steps_visible: int = Field(default=1, ge=1, le=5)
    audio_support: bool = True
    symbol_support: Literal["on", "optional", "off"] = "optional"
    confirmation_level: Literal["standard", "explicit"] = "explicit"
    reduced_motion: bool = False
    support_permissions: SupportPermissions = Field(default_factory=SupportPermissions)


class SourceRef(StrictModel):
    id: str
    label: str
    source_type: Literal["page", "document", "user", "manifest", "policy", "product"]
    locator: str
    excerpt: str | None = None


class Choice(StrictModel):
    id: str
    label: str
    label_fr: str | None = None
    icon: str | None = None
    image: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ActionNode(StrictModel):
    id: str
    kind: NodeKind
    title: str
    title_fr: str | None = None
    description: str = ""
    description_fr: str | None = None
    required: bool = False
    source_refs: list[SourceRef] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    risk: RiskLevel = RiskLevel.LOW
    reversible: bool = True
    consequence: str | None = None
    consequence_fr: str | None = None
    data_disclosed: list[str] = Field(default_factory=list)
    ui_component: str = "info"
    choices: list[Choice] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class ActionEdge(StrictModel):
    source: str
    target: str
    relation: Literal["requires", "leads_to", "validates", "discloses", "supports"]


class ActionGraph(StrictModel):
    id: str
    scenario_id: str
    goal: str
    goal_fr: str | None = None
    source_site: str
    source_url: str
    nodes: list[ActionNode]
    edges: list[ActionEdge]
    consequential_actions: list[str]
    compiler: str = "fixture"
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VerificationCheck(StrictModel):
    id: str
    label: str
    passed: bool
    detail: str


class VerificationResult(StrictModel):
    passed: bool
    checks: list[VerificationCheck]
    warnings: list[str] = Field(default_factory=list)


class CompiledStep(StrictModel):
    id: str
    step_number: int
    title: str
    prompt: str
    help_text: str | None = None
    icon: str = "•"
    input_type: Literal[
        "text", "date", "choice", "document", "product_grid", "review", "trust_review", "summary"
    ] = "summary"
    choices: list[Choice] = Field(default_factory=list)
    required: bool = False
    source_node_ids: list[str]
    source_refs: list[SourceRef] = Field(default_factory=list)
    consequence: str | None = None
    risk: RiskLevel = RiskLevel.LOW
    action_id: str | None = None
    data_disclosed: list[str] = Field(default_factory=list)
    audio_text: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Guardrail(StrictModel):
    action_id: str
    label: str
    risk: RiskLevel
    required_confirmations: list[str]
    blocked_for_modes: list[Mode] = Field(default_factory=list)
    reason: str | None = None


class CompiledExperience(StrictModel):
    experience_id: str
    scenario_id: str
    scenario_label: str
    mode: Mode
    goal: str
    steps: list[CompiledStep]
    graph: ActionGraph
    passport: InteractionPassport
    guardrails: list[Guardrail]
    verification: VerificationResult
    compiler: Literal["fixture", "gpt-5.6", "gpt-5.6-fallback"] = "fixture"


class CompileRequest(StrictModel):
    scenario_id: Literal["transit", "toy"]
    mode: Mode
    passport: InteractionPassport = Field(default_factory=InteractionPassport)
    prefer_live_ai: bool = False


class GuardRequest(StrictModel):
    scenario_id: Literal["transit", "toy"]
    mode: Mode
    action_id: str
    review_complete: bool = False
    user_acknowledged: bool = False
    supervisor_approved: bool = False


class GuardResponse(StrictModel):
    allowed: bool
    action_id: str
    risk: RiskLevel
    reasons: list[str]
    required_confirmations: list[str]


class SupportShareRequest(StrictModel):
    scenario_id: Literal["transit", "toy"]
    contact: str
    share_type: Literal["single_question", "single_field", "document_excerpt"]
    node_ids: list[str] = Field(min_length=1, max_length=1)
    note: str = Field(min_length=1, max_length=280)
    consent_confirmed: bool = False

    @field_validator("node_ids")
    @classmethod
    def exactly_one_node(cls, value: list[str]) -> list[str]:
        if len(value) != 1:
            raise ValueError("Support sharing is deliberately scoped to exactly one node.")
        return value


class SupportShareResponse(StrictModel):
    accepted: bool
    share_id: str | None = None
    visible_scope: list[str] = Field(default_factory=list)
    expires_in_minutes: int = 30
    reasons: list[str] = Field(default_factory=list)


class ReceiptRequest(StrictModel):
    scenario_id: Literal["transit", "toy"]
    mode: Mode
    action_id: str
    outcome: Literal["simulated_submitted", "request_sent", "parent_approved", "cancelled"]
    values: dict[str, Any] = Field(default_factory=dict)
    disclosures: list[str] = Field(default_factory=list)
    supporter_shares: list[dict[str, Any]] = Field(default_factory=list)
    source_node_ids: list[str] = Field(default_factory=list)


class ActionReceipt(StrictModel):
    receipt_id: str
    created_at: str
    scenario_id: str
    mode: Mode
    action_id: str
    outcome: str
    values: dict[str, Any]
    disclosures: list[str]
    supporter_shares: list[dict[str, Any]]
    source_node_ids: list[str]
    statement: str
    integrity_sha256: str


class CapabilityEnvelope(StrictModel):
    live_ai_available: bool
    model: str
    compiler_mode: Literal["fixture", "optional-live"]
    guard_mode: Literal["deterministic"] = "deterministic"
    supported_modes: list[Mode]
    scenarios: list[str]
