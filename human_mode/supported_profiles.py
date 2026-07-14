from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

PROFILE_SCHEMA_VERSION = "human-mode-supported-site-profile/1"
PROFILE_LIST_VERSION = "human-mode-supported-profiles/1"
PROFILE_VERIFIER_VERSION = "human-mode-supported-profile-verifier/1"
PROFILE_PREFLIGHT_EVIDENCE_VERSION = "human-mode-supported-profile-preflight/1"
PROFILE_EXTENSION_EVIDENCE_VERSION = "human-mode-supported-profile-extension-e2e/1"

MAX_PROFILE_COUNT = 16
MAX_PROFILE_FILE_BYTES = 32 * 1024
MAX_PROFILE_REGISTRY_BYTES = 256 * 1024
MAX_PROFILE_CONTROLS = 40
MAX_PROVENANCE_FILE_BYTES = 512 * 1024
MAX_PROFILE_SOURCE_BYTES = 2 * 1024 * 1024
PROFILE_EVIDENCE_LOOKBACK = timedelta(hours=24)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIRECTORY = REPOSITORY_ROOT / "static" / "profiles"
PROFILE_SOURCE_REVISION_FILES = (
    "browser_extension/background.js",
    "browser_extension/content.js",
    "browser_extension/manifest.json",
    "browser_extension/sidepanel.css",
    "browser_extension/sidepanel.html",
    "browser_extension/sidepanel.js",
    "human_mode/compiler.py",
    "human_mode/live_adapter.py",
    "human_mode/live_models.py",
    "human_mode/live_service.py",
    "human_mode/models.py",
    "human_mode/openai_adapter.py",
    "human_mode/plain_language.py",
    "human_mode/scenarios.py",
    "human_mode/supported_profiles.py",
    "human_mode/verifier.py",
    "scripts/approved_live_demo_preflight.py",
    "scripts/approved_live_extension_e2e.py",
    "scripts/extension_e2e.py",
)
PROFILE_EXTENSION_REQUIRED_SEQUENCE = (
    "toolbar",
    "exact-origin-permission",
    "clearstep",
    "profile-capture",
    "compile",
    "profile-recheck",
    "source-highlight",
    "highlight-removal",
)

SupportedMode = Literal["clearstep", "focus", "trust"]
AllowedTextKind = Literal["paragraph", "list-item", "notice", "legend", "label"]
ProfileControlTag = Literal["input", "select", "textarea", "button"]
ProfileOptionLabel = Annotated[str, Field(min_length=1, max_length=240)]
ProfileInputType = Literal[
    "text",
    "button",
    "submit",
    "reset",
    "date",
    "number",
    "checkbox",
    "radio",
    "email",
    "tel",
    "url",
    "search",
]
ProfileSourceKind = Literal[
    "information",
    "decision",
    "document",
    "validation",
    "disclosure",
    "action",
    "support",
]
ProfileRisk = Literal["low", "medium", "high", "blocked"]

_PROFILE_ID = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$")
_PROFILE_VERSION = re.compile(r"^[1-9][0-9]*\.[0-9]+\.[0-9]+$")
_ELEMENT_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]{0,119}$")
_UTC_TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
_FINGERPRINT_ID = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?$")
_MIGRATION_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_NON_PUBLIC_HOSTS = frozenset(
    {
        "localhost",
        "example.com",
        "example.net",
        "example.org",
        "example.edu",
    }
)
_NON_PUBLIC_SUFFIXES = (
    ".localhost",
    ".local",
    ".test",
    ".example",
    ".invalid",
    ".example.com",
    ".example.net",
    ".example.org",
    ".example.edu",
)


class ProfileContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


def _require_compact_text(value: str) -> str:
    if value != " ".join(value.split()) or any(ord(character) < 32 for character in value):
        raise ValueError("profile text must be compact plain text")
    return value


def _parse_utc_timestamp(value: str) -> datetime:
    if not _UTC_TIMESTAMP.fullmatch(value):
        raise ValueError("profile timestamps must be UTC to the second")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class ProfilePage(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={"required": ["origin", "path", "public_no_login"]},
    )

    origin: str = Field(min_length=9, max_length=253)
    path: str = Field(min_length=1, max_length=500)
    public_no_login: Literal[True] = True

    @field_validator("origin")
    @classmethod
    def exact_https_origin(cls, value: str) -> str:
        if not value.isascii():
            raise ValueError("profile origin must use ASCII characters")
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("profile origin must be an exact HTTPS origin")
        if parsed.port is not None:
            raise ValueError("profile origin cannot declare a port")
        host = parsed.hostname
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError("public profiles cannot use IP-literal origins")
        if (
            "." not in host
            or host.endswith(".")
            or ".." in host
            or any(not label or label.startswith("-") or label.endswith("-") for label in host.split("."))
            or host in _NON_PUBLIC_HOSTS
            or host.endswith(_NON_PUBLIC_SUFFIXES)
        ):
            raise ValueError("profile origin must use a public host")
        if value != f"https://{host}":
            raise ValueError("profile origin must be canonical")
        return value

    @field_validator("path")
    @classmethod
    def exact_public_path(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            not value.isascii()
            or not value.startswith("/")
            or value.startswith("//")
            or "//" in value
            or "\\" in value
            or "%" in value
            or any(character.isspace() or ord(character) < 33 for character in value)
            or parsed.scheme
            or parsed.netloc
            or parsed.query
            or parsed.fragment
            or any(part in {".", ".."} for part in value.split("/"))
        ):
            raise ValueError("profile path must be exact and unambiguous")
        return value


class ProfileContainerAnchor(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={"required": ["kind", "value", "within", "match"]},
    )

    kind: Literal["element-id"] = "element-id"
    value: str = Field(min_length=1, max_length=120)
    within: Literal["main"] = "main"
    match: Literal["exactly-one"] = "exactly-one"

    @field_validator("value")
    @classmethod
    def safe_element_id(cls, value: str) -> str:
        if not _ELEMENT_ID.fullmatch(value):
            raise ValueError("profile container must use one literal element ID")
        return value


class ProfileSemanticAnchor(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={"required": ["kind", "value", "match"]},
    )

    kind: Literal["accessible-name"] = "accessible-name"
    value: str = Field(min_length=1, max_length=240)
    match: Literal["exactly-one"] = "exactly-one"

    @field_validator("value")
    @classmethod
    def compact_value(cls, value: str) -> str:
        return _require_compact_text(value)


class ProfileCapturePlan(ProfileContractModel):
    container: ProfileContainerAnchor
    anchors: list[ProfileSemanticAnchor] = Field(min_length=1, max_length=16)
    allowed_text_kinds: list[AllowedTextKind] = Field(min_length=1, max_length=5)
    max_controls: int = Field(ge=1, le=MAX_PROFILE_CONTROLS)

    @model_validator(mode="after")
    def unique_bounded_capture_fields(self) -> "ProfileCapturePlan":
        anchor_keys = [(anchor.kind, anchor.value) for anchor in self.anchors]
        if len(anchor_keys) != len(set(anchor_keys)):
            raise ValueError("profile anchors must be unique")
        if len(self.allowed_text_kinds) != len(set(self.allowed_text_kinds)):
            raise ValueError("allowed text kinds must be unique")
        return self


class ProfileExpectedControl(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={
            "required": [
                "accessible_name",
                "tag",
                "input_type",
                "required",
                "disabled",
                "option_count",
                "option_labels",
            ]
        },
    )

    accessible_name: str = Field(min_length=1, max_length=240)
    tag: ProfileControlTag
    input_type: ProfileInputType | None = None
    required: bool
    disabled: bool
    option_count: int = Field(ge=0, le=80)
    option_labels: list[ProfileOptionLabel] = Field(max_length=80)

    @field_validator("accessible_name")
    @classmethod
    def compact_accessible_name(cls, value: str) -> str:
        return _require_compact_text(value)

    @field_validator("option_labels")
    @classmethod
    def compact_unique_option_labels(cls, values: list[str]) -> list[str]:
        for value in values:
            _require_compact_text(value)
        if len(values) != len(set(values)):
            raise ValueError("expected option labels must be unique")
        return values

    @model_validator(mode="after")
    def coherent_control_type(self) -> "ProfileExpectedControl":
        if self.disabled:
            raise ValueError("v1 profiles cannot fingerprint disabled controls")
        if self.tag == "input" and self.input_type is None:
            raise ValueError("input controls need an input type")
        if self.tag in {"select", "textarea"} and self.input_type is not None:
            raise ValueError("this control tag cannot declare an input type")
        if self.tag == "button" and self.input_type not in {"button", "submit", "reset"}:
            raise ValueError("button controls need a safe button type")
        if self.tag != "select" and self.input_type not in {"radio", "checkbox"} and self.option_count:
            raise ValueError("only choice controls can declare options")
        if len(self.option_labels) != self.option_count:
            raise ValueError("expected option labels must exactly match the option count")
        return self


class ProfileGroupedDecision(ProfileContractModel):
    accessible_name: str = Field(min_length=1, max_length=240)
    kind: Literal["radio", "checkbox"]
    required: bool
    choice_count: int = Field(ge=2, le=80)

    @field_validator("accessible_name")
    @classmethod
    def compact_accessible_name(cls, value: str) -> str:
        return _require_compact_text(value)


class ProfileScopeCounts(ProfileContractModel):
    regions_checked: int = Field(ge=1, le=4)
    main_areas_seen: int = Field(ge=1, le=20)
    region_candidates_considered: int = Field(ge=1, le=40)
    controls_checked: int = Field(ge=1, le=MAX_PROFILE_CONTROLS)
    controls_left_out: int = Field(ge=0, le=160)


class ProfileStepSemantic(ProfileContractModel):
    title: str = Field(min_length=1, max_length=240)
    source_accessible_name: str = Field(min_length=1, max_length=240)
    required: bool
    risk: ProfileRisk
    source_kind: ProfileSourceKind
    choice_count: int = Field(ge=0, le=80)

    @field_validator("title", "source_accessible_name")
    @classmethod
    def compact_text(cls, value: str) -> str:
        return _require_compact_text(value)


class ProfileExpectedFingerprint(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={
            "required": [
                "scope_counts",
                "controls",
                "grouped_decisions",
                "step_semantics_by_mode",
            ]
        },
    )

    scope_counts: ProfileScopeCounts
    controls: list[ProfileExpectedControl] = Field(min_length=1, max_length=MAX_PROFILE_CONTROLS)
    grouped_decisions: list[ProfileGroupedDecision] = Field(default_factory=list, max_length=16)
    step_semantics_by_mode: dict[SupportedMode, list[ProfileStepSemantic]] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def coherent_fingerprint(self) -> "ProfileExpectedFingerprint":
        if self.grouped_decisions:
            raise ValueError("v1 profiles cannot fingerprint grouped decisions")
        control_names = [control.accessible_name for control in self.controls]
        if len(control_names) != len(set(control_names)):
            raise ValueError("expected control names must be unique")
        if self.scope_counts.controls_checked != len(self.controls):
            raise ValueError("expected control count must match the control fingerprint")
        grouped_names = [group.accessible_name for group in self.grouped_decisions]
        if len(grouped_names) != len(set(grouped_names)):
            raise ValueError("expected grouped decisions must be unique")
        controls_by_name = {control.accessible_name: control for control in self.controls}
        for semantics in self.step_semantics_by_mode.values():
            if len(semantics) != len(self.controls):
                raise ValueError("every supported mode must preserve every expected control")
            source_names = [step.source_accessible_name for step in semantics]
            if len(source_names) != len(set(source_names)) or set(source_names) != set(controls_by_name):
                raise ValueError("step semantics must reference every expected control exactly once")
            titles = [step.title for step in semantics]
            if len(titles) != len(set(titles)):
                raise ValueError("expected step titles must be unique within a mode")
            for step in semantics:
                source = controls_by_name[step.source_accessible_name]
                if step.required != source.required or step.choice_count != source.option_count:
                    raise ValueError("step semantics must preserve required state and choice count")
        return self


class ProfileProvenance(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={
            "required": [
                "evidence_task_id",
                "migration_task_id",
                "retained_evidence",
                "evidence_refs",
                "verification_evidence_refs",
                "migration_sources",
                "derivation",
            ]
        },
    )

    evidence_task_id: str = Field(pattern=r"^HM-[0-9]{3}$")
    migration_task_id: str = Field(pattern=r"^HM-[0-9]{3}$")
    retained_evidence: Literal["public-counts-and-status-only"] = "public-counts-and-status-only"
    evidence_refs: list[str] = Field(min_length=1, max_length=8)
    verification_evidence_refs: list[str] = Field(default_factory=list, max_length=2)
    migration_sources: list["ProfileMigrationSource"] = Field(min_length=1, max_length=8)
    derivation: Literal[
        "historical-evidence-plus-unverified-structure-inspection",
        "profile-aware-preflight-and-extension",
    ]

    @field_validator("evidence_refs", "verification_evidence_refs")
    @classmethod
    def local_bounded_evidence_refs(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("profile evidence references must be unique")
        for value in values:
            path = PurePosixPath(value)
            if (
                path.is_absolute()
                or not path.parts
                or path.parts[0] != "evidence"
                or any(part in {"", ".", ".."} for part in path.parts)
                or path.suffix != ".json"
                or "?" in value
                or "#" in value
                or "\\" in value
                or "//" in value
                or "%" in value
                or any(character.isspace() or ord(character) < 33 for character in value)
                or len(value) > 240
            ):
                raise ValueError("profile evidence references must be local JSON paths")
        return values

    @model_validator(mode="after")
    def unique_provenance_sources(self) -> "ProfileProvenance":
        if set(self.evidence_refs).intersection(self.verification_evidence_refs):
            raise ValueError("historical and profile verification evidence must be separate")
        migration_keys = [(source.kind, source.reference) for source in self.migration_sources]
        if len(migration_keys) != len(set(migration_keys)):
            raise ValueError("profile migration sources must be unique")
        return self


class ProfileMigrationSource(ProfileContractModel):
    kind: Literal["repository-file", "read-only-structure-inspection"]
    reference: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def bounded_migration_reference(self) -> "ProfileMigrationSource":
        if self.kind == "read-only-structure-inspection":
            if not _MIGRATION_DATE.fullmatch(self.reference):
                raise ValueError("structure inspection references must be exact dates")
            return self
        path = PurePosixPath(self.reference)
        if (
            path.is_absolute()
            or not path.parts
            or path.parts[0] not in {"browser_extension", "human_mode", "scripts", "static"}
            or any(part in {"", ".", ".."} for part in path.parts)
            or "?" in self.reference
            or "#" in self.reference
            or "\\" in self.reference
            or "//" in self.reference
            or "%" in self.reference
            or any(character.isspace() or ord(character) < 33 for character in self.reference)
            or path.suffix not in {".js", ".py", ".json"}
        ):
            raise ValueError("migration sources must be bounded repository files")
        return self


class ProfileClaimBoundaries(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={
            "required": ["website_approved", "website_endorsed", "website_manifest_backed"]
        },
    )

    website_approved: Literal[False] = False
    website_endorsed: Literal[False] = False
    website_manifest_backed: Literal[False] = False


class ProfileVerificationEvidencePage(ProfileContractModel):
    origin: str = Field(min_length=9, max_length=253)
    path: str = Field(min_length=1, max_length=500)


class ProfileVerificationEvidenceBase(ProfileContractModel):
    status: Literal["pass"]
    profile_aware: Literal[True]
    profile_id: str = Field(min_length=1, max_length=80)
    profile_version: str = Field(min_length=5, max_length=32)
    verifier_version: Literal["human-mode-supported-profile-verifier/1"]
    fingerprint_id: str = Field(min_length=1, max_length=120)
    page: ProfileVerificationEvidencePage
    checked_at: str
    run_at: str
    semantic_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_revision_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile_match: Literal[True]
    field_values_read: Literal[0]
    website_actions_used: Literal[0]
    browser_errors: Literal[0]

    @field_validator("profile_aware", "profile_match", mode="before")
    @classmethod
    def exact_profile_aware_true(cls, value: object) -> object:
        if type(value) is not bool or value is not True:
            raise ValueError("profile verification evidence must be profile aware")
        return value

    @field_validator("field_values_read", "website_actions_used", "browser_errors", mode="before")
    @classmethod
    def exact_zero_integer(cls, value: object) -> object:
        if type(value) is not int or value != 0:
            raise ValueError("profile verification evidence must retain zero authority and values")
        return value

    @field_validator("checked_at", "run_at")
    @classmethod
    def utc_timestamp(cls, value: str) -> str:
        _parse_utc_timestamp(value)
        return value


class ProfilePreflightVerificationEvidence(ProfileVerificationEvidenceBase):
    schema_version: Literal["human-mode-supported-profile-preflight/1"]
    robots_allows_exact_page: Literal[True]
    final_page_matches_profile: Literal[True]
    public_no_login: Literal[True]
    controls_checked: int = Field(ge=1, le=MAX_PROFILE_CONTROLS)
    sensitive_controls_found: Literal[0]

    @field_validator(
        "robots_allows_exact_page",
        "final_page_matches_profile",
        "public_no_login",
        mode="before",
    )
    @classmethod
    def exact_true_proof(cls, value: object) -> object:
        if type(value) is not bool or value is not True:
            raise ValueError("preflight proof fields must be exact true values")
        return value

    @field_validator("controls_checked", mode="before")
    @classmethod
    def exact_control_count(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("preflight control count must be an integer")
        return value

    @field_validator("sensitive_controls_found", mode="before")
    @classmethod
    def exact_zero_sensitive_controls(cls, value: object) -> object:
        if type(value) is not int or value != 0:
            raise ValueError("preflight evidence cannot include sensitive controls")
        return value


class ProfileExtensionVerificationEvidence(ProfileVerificationEvidenceBase):
    schema_version: Literal["human-mode-supported-profile-extension-e2e/1"]
    extension_context: Literal["true-unpacked-mv3"]
    content_protocol: Literal["human-mode-content/2"]
    exact_origin_permission: Literal[True]
    required_sequence: list[str] = Field(min_length=8, max_length=8)
    visible_render_receipts: int = Field(ge=1, le=8)
    post_compile_profile_recheck: Literal[True]
    source_highlight_reversible: Literal[True]

    @field_validator(
        "exact_origin_permission",
        "post_compile_profile_recheck",
        "source_highlight_reversible",
        mode="before",
    )
    @classmethod
    def exact_true_proof(cls, value: object) -> object:
        if type(value) is not bool or value is not True:
            raise ValueError("extension proof fields must be exact true values")
        return value

    @field_validator("visible_render_receipts", mode="before")
    @classmethod
    def exact_render_count(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("extension render count must be an integer")
        return value

    @model_validator(mode="after")
    def exact_required_sequence(self) -> "ProfileExtensionVerificationEvidence":
        if tuple(self.required_sequence) != PROFILE_EXTENSION_REQUIRED_SEQUENCE:
            raise ValueError("extension evidence must retain the complete required sequence")
        return self


class SupportedSiteProfile(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={
            "required": [
                "schema_version",
                "profile_id",
                "profile_version",
                "verifier_version",
                "verification_status",
                "page",
                "capture_plan",
                "expected",
                "supported_modes",
                "checked_at",
                "expires_at",
                "fingerprint_id",
                "fallback_reason",
                "provenance",
                "claims",
            ],
            "allOf": [
                {
                    "if": {
                        "properties": {"verification_status": {"const": "verified"}},
                        "required": ["verification_status"],
                    },
                    "then": {
                        "properties": {
                            "provenance": {
                                "properties": {
                                    "derivation": {
                                        "const": "profile-aware-preflight-and-extension"
                                    },
                                    "verification_evidence_refs": {
                                        "minItems": 2,
                                        "maxItems": 2,
                                    },
                                },
                                "required": ["derivation", "verification_evidence_refs"],
                            }
                        },
                        "required": ["provenance"],
                    },
                    "else": {
                        "properties": {
                            "provenance": {
                                "properties": {
                                    "derivation": {
                                        "const": (
                                            "historical-evidence-plus-unverified-structure-inspection"
                                        )
                                    },
                                    "verification_evidence_refs": {"maxItems": 0},
                                },
                                "required": ["derivation", "verification_evidence_refs"],
                            }
                        },
                        "required": ["provenance"],
                    },
                }
            ],
        },
    )

    schema_version: Literal["human-mode-supported-site-profile/1"] = PROFILE_SCHEMA_VERSION
    profile_id: str = Field(min_length=1, max_length=80)
    profile_version: str = Field(min_length=5, max_length=32)
    verifier_version: Literal["human-mode-supported-profile-verifier/1"] = PROFILE_VERIFIER_VERSION
    verification_status: Literal["verified", "migration-pending"]
    page: ProfilePage
    capture_plan: ProfileCapturePlan
    expected: ProfileExpectedFingerprint
    supported_modes: list[SupportedMode] = Field(min_length=1, max_length=3)
    checked_at: str
    expires_at: str
    fingerprint_id: str = Field(min_length=1, max_length=120)
    fallback_reason: Literal[
        "This page changed or the test expired. Check the draft against the website."
    ]
    provenance: ProfileProvenance
    claims: ProfileClaimBoundaries = Field(default_factory=ProfileClaimBoundaries)

    @field_validator("profile_id")
    @classmethod
    def safe_profile_id(cls, value: str) -> str:
        if not _PROFILE_ID.fullmatch(value):
            raise ValueError("profile ID must be a bounded lowercase slug")
        return value

    @field_validator("profile_version")
    @classmethod
    def supported_profile_version(cls, value: str) -> str:
        if not _PROFILE_VERSION.fullmatch(value):
            raise ValueError("profile version must be semantic")
        return value

    @field_validator("checked_at", "expires_at")
    @classmethod
    def utc_timestamp(cls, value: str) -> str:
        _parse_utc_timestamp(value)
        return value

    @field_validator("fingerprint_id")
    @classmethod
    def bounded_fingerprint_id(cls, value: str) -> str:
        if not _FINGERPRINT_ID.fullmatch(value):
            raise ValueError("fingerprint ID must be a bounded lowercase slug")
        return value

    @model_validator(mode="after")
    def coherent_profile(self) -> "SupportedSiteProfile":
        checked = _parse_utc_timestamp(self.checked_at)
        expires = _parse_utc_timestamp(self.expires_at)
        duration = expires - checked
        if duration.total_seconds() <= 0 or duration.total_seconds() > 14 * 24 * 60 * 60:
            raise ValueError("profile evidence must expire within 14 days")
        if len(self.supported_modes) != len(set(self.supported_modes)):
            raise ValueError("supported profile modes must be unique")
        if set(self.supported_modes) != set(self.expected.step_semantics_by_mode):
            raise ValueError("supported modes must exactly match the semantic fingerprints")
        if self.capture_plan.max_controls != self.expected.scope_counts.controls_checked:
            raise ValueError("capture control limit must match the tested fingerprint")
        expected_names = {control.accessible_name for control in self.expected.controls}
        anchor_names = {anchor.value for anchor in self.capture_plan.anchors}
        if not anchor_names.issubset(expected_names):
            raise ValueError("capture anchors must reference expected controls")
        if self.verification_status == "verified":
            if (
                self.provenance.derivation != "profile-aware-preflight-and-extension"
                or len(self.provenance.verification_evidence_refs) != 2
            ):
                raise ValueError("verified profiles need profile-aware preflight and extension evidence")
        elif (
            self.provenance.derivation != "historical-evidence-plus-unverified-structure-inspection"
            or self.provenance.verification_evidence_refs
        ):
            raise ValueError("migration-pending profiles cannot claim profile verification evidence")
        return self


class SupportedProfileList(ProfileContractModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        json_schema_extra={"required": ["schema_version", "profiles"]},
    )

    schema_version: Literal["human-mode-supported-profiles/1"] = PROFILE_LIST_VERSION
    profiles: list[SupportedSiteProfile] = Field(default_factory=list, max_length=MAX_PROFILE_COUNT)


class ProfileRegistryError(RuntimeError):
    """A fixed-code registry failure that never includes source data."""


def _strict_json_object(raw: bytes) -> dict[str, object]:
    def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ProfileRegistryError("duplicate_profile_key")
            result[key] = value
        return result

    def reject_non_finite_number(_constant: str) -> object:
        raise ProfileRegistryError("invalid_profile_number")

    try:
        decoded = raw.decode("utf-8")
        value = json.loads(
            decoded,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_finite_number,
        )
    except ProfileRegistryError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProfileRegistryError("invalid_profile_json") from None
    if not isinstance(value, dict):
        raise ProfileRegistryError("invalid_profile_shape")
    return value


def _resolve_provenance_file(reference: str) -> Path:
    relative = PurePosixPath(reference)
    unresolved = REPOSITORY_ROOT.joinpath(*relative.parts)
    current = REPOSITORY_ROOT
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ProfileRegistryError("invalid_profile_provenance")
    try:
        resolved = unresolved.resolve(strict=True)
        resolved.relative_to(REPOSITORY_ROOT)
        size = resolved.stat().st_size
    except (OSError, ValueError):
        raise ProfileRegistryError("invalid_profile_provenance") from None
    if not resolved.is_file() or size <= 0 or size > MAX_PROVENANCE_FILE_BYTES:
        raise ProfileRegistryError("invalid_profile_provenance")
    return resolved


def profile_semantic_contract_digest(profile: SupportedSiteProfile) -> str:
    contract = {
        "schema_version": profile.schema_version,
        "profile_id": profile.profile_id,
        "profile_version": profile.profile_version,
        "verifier_version": profile.verifier_version,
        "page": profile.page.model_dump(mode="json"),
        "capture_plan": profile.capture_plan.model_dump(mode="json"),
        "expected": profile.expected.model_dump(mode="json"),
        "supported_modes": profile.supported_modes,
        "checked_at": profile.checked_at,
        "expires_at": profile.expires_at,
        "fingerprint_id": profile.fingerprint_id,
        "fallback_reason": profile.fallback_reason,
        "claims": profile.claims.model_dump(mode="json"),
    }
    canonical = json.dumps(
        contract,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def profile_source_revision_digest() -> str:
    digest = hashlib.sha256()
    total_bytes = 0
    for reference in PROFILE_SOURCE_REVISION_FILES:
        path = REPOSITORY_ROOT.joinpath(*PurePosixPath(reference).parts)
        try:
            if path.is_symlink() or not path.is_file():
                raise OSError
            data = path.read_bytes()
        except OSError:
            raise ProfileRegistryError("invalid_profile_source_revision") from None
        total_bytes += len(data)
        if total_bytes > MAX_PROFILE_SOURCE_BYTES:
            raise ProfileRegistryError("invalid_profile_source_revision")
        digest.update(reference.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(len(data)).encode("ascii"))
        digest.update(b"\0")
        digest.update(data)
        digest.update(b"\0")
    return digest.hexdigest()


def _validate_verification_evidence_binding(
    profile: SupportedSiteProfile,
    evidence: ProfileVerificationEvidenceBase,
    source_revision_sha256: str,
) -> None:
    if (
        evidence.profile_id != profile.profile_id
        or evidence.profile_version != profile.profile_version
        or evidence.verifier_version != profile.verifier_version
        or evidence.fingerprint_id != profile.fingerprint_id
        or evidence.page.origin != profile.page.origin
        or evidence.page.path != profile.page.path
        or evidence.checked_at != profile.checked_at
        or evidence.semantic_contract_sha256 != profile_semantic_contract_digest(profile)
        or evidence.source_revision_sha256 != source_revision_sha256
    ):
        raise ProfileRegistryError("unverified_profile_evidence")
    run_at = _parse_utc_timestamp(evidence.run_at)
    checked_at = _parse_utc_timestamp(profile.checked_at)
    if not (checked_at - PROFILE_EVIDENCE_LOOKBACK <= run_at <= checked_at):
        raise ProfileRegistryError("unverified_profile_evidence")
    if (
        isinstance(evidence, ProfilePreflightVerificationEvidence)
        and evidence.controls_checked != profile.expected.scope_counts.controls_checked
    ):
        raise ProfileRegistryError("unverified_profile_evidence")


def _validate_profile_provenance(profile: SupportedSiteProfile) -> None:
    for reference in profile.provenance.evidence_refs:
        _resolve_provenance_file(reference)
    for source in profile.provenance.migration_sources:
        if source.kind == "repository-file":
            _resolve_provenance_file(source.reference)
    if profile.verification_status != "verified":
        return
    if len(profile.provenance.verification_evidence_refs) != 2:
        raise ProfileRegistryError("unverified_profile_evidence")
    evidence_by_schema: dict[str, ProfileVerificationEvidenceBase] = {}
    source_revision_sha256 = profile_source_revision_digest()
    evidence_models = {
        PROFILE_PREFLIGHT_EVIDENCE_VERSION: ProfilePreflightVerificationEvidence,
        PROFILE_EXTENSION_EVIDENCE_VERSION: ProfileExtensionVerificationEvidence,
    }
    for reference in profile.provenance.verification_evidence_refs:
        path = _resolve_provenance_file(reference)
        try:
            raw = path.read_bytes()
        except OSError:
            raise ProfileRegistryError("invalid_profile_provenance") from None
        if len(raw) > MAX_PROVENANCE_FILE_BYTES:
            raise ProfileRegistryError("invalid_profile_provenance")
        payload = _strict_json_object(raw)
        schema_version = payload.get("schema_version")
        evidence_model = evidence_models.get(schema_version) if isinstance(schema_version, str) else None
        if evidence_model is None or schema_version in evidence_by_schema:
            raise ProfileRegistryError("unverified_profile_evidence")
        try:
            evidence = evidence_model.model_validate(payload, strict=True)
        except ValidationError:
            raise ProfileRegistryError("unverified_profile_evidence") from None
        _validate_verification_evidence_binding(profile, evidence, source_revision_sha256)
        evidence_by_schema[schema_version] = evidence
    if set(evidence_by_schema) != set(evidence_models):
        raise ProfileRegistryError("unverified_profile_evidence")


def load_supported_profiles(directory: Path | None = None) -> tuple[SupportedSiteProfile, ...]:
    root = PROFILE_DIRECTORY if directory is None else Path(directory)
    if not root.exists() or root.is_symlink() or not root.is_dir():
        raise ProfileRegistryError("invalid_profile_directory")

    try:
        entries = sorted(root.iterdir(), key=lambda entry: entry.name)
    except OSError:
        raise ProfileRegistryError("invalid_profile_directory") from None
    if len(entries) > MAX_PROFILE_COUNT:
        raise ProfileRegistryError("too_many_profiles")

    profiles: list[SupportedSiteProfile] = []
    total_bytes = 0
    for path in entries:
        if path.is_symlink() or not path.is_file() or path.suffix != ".json" or len(path.name) > 100:
            raise ProfileRegistryError("invalid_profile_entry")
        try:
            size = path.stat().st_size
        except OSError:
            raise ProfileRegistryError("profile_read_failed") from None
        if size <= 0 or size > MAX_PROFILE_FILE_BYTES:
            raise ProfileRegistryError("invalid_profile_size")
        total_bytes += size
        if total_bytes > MAX_PROFILE_REGISTRY_BYTES:
            raise ProfileRegistryError("profile_registry_too_large")
        try:
            raw = path.read_bytes()
        except OSError:
            raise ProfileRegistryError("profile_read_failed") from None
        if len(raw) != size:
            raise ProfileRegistryError("profile_changed_while_reading")
        payload = _strict_json_object(raw)
        try:
            profile = SupportedSiteProfile.model_validate(payload, strict=True)
        except ValidationError:
            raise ProfileRegistryError("invalid_profile_contract") from None
        if path.stem != profile.profile_id:
            raise ProfileRegistryError("profile_filename_mismatch")
        _validate_profile_provenance(profile)
        profiles.append(profile)

    ids = [profile.profile_id for profile in profiles]
    targets = [(profile.page.origin, profile.page.path) for profile in profiles]
    fingerprint_ids = [profile.fingerprint_id for profile in profiles]
    if len(ids) != len(set(ids)):
        raise ProfileRegistryError("duplicate_profile_id")
    if len(targets) != len(set(targets)):
        raise ProfileRegistryError("duplicate_profile_target")
    if len(fingerprint_ids) != len(set(fingerprint_ids)):
        raise ProfileRegistryError("duplicate_profile_fingerprint")
    return tuple(profiles)
