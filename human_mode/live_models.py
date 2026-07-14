from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from pydantic import Field, field_validator, model_validator

from .models import (
    ActionGraph,
    CompiledStep,
    InteractionPassport,
    Mode,
    StrictModel,
    VerificationResult,
)


def sanitize_public_url(value: str) -> str:
    """Keep only a public http(s) origin and path; never retain credentials, query, or fragment."""
    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Live-page URLs must use http or https.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials must never be embedded in a live-page URL.")
    host = parsed.hostname
    if parsed.port:
        host = f"{host}:{parsed.port}"
    return urlunsplit((parsed.scheme, host, parsed.path or "/", "", ""))


class LiveHeading(StrictModel):
    level: int = Field(ge=1, le=6)
    text: str = Field(min_length=1, max_length=280)
    selector: str = Field(min_length=1, max_length=500)


class LiveTextBlock(StrictModel):
    kind: Literal["paragraph", "list-item", "notice", "legend", "label", "other"] = "paragraph"
    text: str = Field(min_length=1, max_length=1000)
    selector: str = Field(min_length=1, max_length=500)


class LiveElement(StrictModel):
    element_id: str = Field(min_length=1, max_length=120)
    tag: Literal["input", "select", "textarea", "button", "a"]
    role: str | None = Field(default=None, max_length=80)
    input_type: str | None = Field(default=None, max_length=40)
    label: str = Field(min_length=1, max_length=400)
    accessible_name: str = Field(default="", max_length=400)
    selector: str = Field(min_length=1, max_length=500)
    required: bool = False
    disabled: bool = False
    options: list[str] = Field(default_factory=list, max_length=80)
    value_state: Literal[
        "not-applicable",
        "not-inspected",
        "empty-not-transmitted",
        "present-not-transmitted",
        "sensitive-omitted",
    ] = "not-applicable"
    autocomplete: str | None = Field(default=None, max_length=120)

    @field_validator("options")
    @classmethod
    def trim_options(cls, value: list[str]) -> list[str]:
        return [str(item).strip()[:240] for item in value if str(item).strip()]


class LiveControlGroup(StrictModel):
    group_id: str = Field(min_length=1, max_length=120)
    kind: Literal["radio", "checkbox"]
    label: str = Field(min_length=1, max_length=400)
    selector: str = Field(min_length=1, max_length=500)
    member_element_ids: list[str] = Field(min_length=2, max_length=80)
    required: bool = False

    @field_validator("member_element_ids")
    @classmethod
    def unique_member_element_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Live control-group members must be unique")
        return value


class LiveFormSummary(StrictModel):
    selector: str = Field(min_length=1, max_length=500)
    method: Literal["get", "post", "dialog", "unknown"] = "unknown"
    action_url: str | None = None
    control_count: int = Field(ge=0)

    @field_validator("action_url")
    @classmethod
    def strip_action_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        return sanitize_public_url(value)


class LivePrivacyReport(StrictModel):
    values_transmitted: Literal[False] = False
    query_parameters_removed: bool = True
    fragment_removed: bool = True
    hidden_controls_omitted: int = Field(default=0, ge=0)
    password_controls_omitted: int = Field(default=0, ge=0)
    sensitive_attributes_omitted: list[str] = Field(
        default_factory=lambda: ["value", "checked state", "files", "form data", "cookies", "local storage"]
    )


class LivePageSnapshot(StrictModel):
    schema_version: Literal["human-mode-live-page/0.4"] = "human-mode-live-page/0.4"
    page_id: str = Field(default_factory=lambda: f"live-{uuid4().hex[:12]}")
    url: str
    origin: str
    title: str = Field(min_length=1, max_length=500)
    language: str = Field(default="und", max_length=40)
    captured_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    headings: list[LiveHeading] = Field(default_factory=list, max_length=40)
    text_blocks: list[LiveTextBlock] = Field(default_factory=list, max_length=100)
    elements: list[LiveElement] = Field(default_factory=list, max_length=160)
    control_groups: list[LiveControlGroup] = Field(default_factory=list, max_length=40)
    forms: list[LiveFormSummary] = Field(default_factory=list, max_length=20)
    manifest_url: str | None = None
    privacy: LivePrivacyReport = Field(default_factory=LivePrivacyReport)

    @field_validator("url")
    @classmethod
    def sanitize_url(cls, value: str) -> str:
        return sanitize_public_url(value)

    @field_validator("origin")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        parsed = urlsplit(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("origin must use http or https")
        if parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError("origin must contain only scheme, host, and optional port")
        host = parsed.hostname
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return f"{parsed.scheme}://{host}"

    @field_validator("manifest_url")
    @classmethod
    def sanitize_manifest_url(cls, value: str | None) -> str | None:
        return sanitize_public_url(value) if value else None

    @model_validator(mode="after")
    def ensure_origin_matches_url(self) -> "LivePageSnapshot":
        parsed = urlsplit(self.url)
        expected = f"{parsed.scheme}://{parsed.hostname}"
        if parsed.port:
            expected += f":{parsed.port}"
        if self.origin != expected:
            raise ValueError("origin must match the sanitized page URL")
        if self.privacy.values_transmitted is not False:
            raise ValueError("Live capture must never transmit field values")
        element_ids = [element.element_id for element in self.elements]
        if len(element_ids) != len(set(element_ids)):
            raise ValueError("Live element IDs must be unique")
        element_selectors = [element.selector for element in self.elements]
        if len(element_selectors) != len(set(element_selectors)):
            raise ValueError("Live element selectors must be unique")
        elements_by_id = {element.element_id: element for element in self.elements}
        group_ids = [group.group_id for group in self.control_groups]
        if len(group_ids) != len(set(group_ids)):
            raise ValueError("Live control-group IDs must be unique")
        group_selectors = [group.selector for group in self.control_groups]
        if len(group_selectors) != len(set(group_selectors)):
            raise ValueError("Live control-group selectors must be unique")
        if set(group_selectors).intersection(element_selectors):
            raise ValueError("Live control-group selectors must differ from every captured element selector")
        grouped_member_ids: set[str] = set()
        for group in self.control_groups:
            unknown_members = [member_id for member_id in group.member_element_ids if member_id not in elements_by_id]
            if unknown_members:
                raise ValueError("Live control-group members must reference captured elements")
            overlapping_members = grouped_member_ids.intersection(group.member_element_ids)
            if overlapping_members:
                raise ValueError("A live element may belong to only one control group")
            grouped_member_ids.update(group.member_element_ids)
            members = [elements_by_id[member_id] for member_id in group.member_element_ids]
            if any(member.tag != "input" or (member.input_type or "").casefold() != group.kind for member in members):
                raise ValueError("Live control-group members must match the group kind")
            if any(member.disabled for member in members):
                raise ValueError("Live control-group members must be enabled")
            if group.kind == "radio" and any(member.required for member in members) and not group.required:
                raise ValueError("A required radio member requires a required radio group")
        return self


class LiveCompileRequest(StrictModel):
    page: LivePageSnapshot
    mode: Mode = Mode.CLEARSTEP
    user_goal: str | None = Field(default=None, max_length=500)
    passport: InteractionPassport = Field(default_factory=InteractionPassport)
    prefer_live_ai: bool = False


class LiveExtractionSummary(StrictModel):
    headings: int = Field(ge=0)
    text_blocks: int = Field(ge=0)
    controls: int = Field(ge=0)
    required_controls: int = Field(ge=0)
    optional_controls: int = Field(ge=0)
    forms: int = Field(ge=0)
    consequential_actions_detected: int = Field(ge=0)
    source_links: int = Field(ge=0)


class LiveCompileResult(StrictModel):
    compilation_id: str
    goal: str
    mode: Mode
    source_url: str
    read_only: Literal[True] = True
    steps: list[CompiledStep]
    graph: ActionGraph
    verification: VerificationResult
    privacy: LivePrivacyReport
    extraction: LiveExtractionSummary
    warnings: list[str] = Field(default_factory=list)
    compiler: Literal["deterministic-live", "gpt-5.6-live", "gpt-5.6-live-fallback"] = "deterministic-live"
