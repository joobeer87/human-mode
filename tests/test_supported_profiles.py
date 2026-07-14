from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import human_mode.supported_profiles as profile_registry
from human_mode.supported_profiles import (
    MAX_PROFILE_FILE_BYTES,
    PROFILE_DIRECTORY,
    PROFILE_EXTENSION_REQUIRED_SEQUENCE,
    ProfileRegistryError,
    SupportedSiteProfile,
    load_supported_profiles,
    profile_semantic_contract_digest,
    profile_source_revision_digest,
)

PROFILE_PATH = PROFILE_DIRECTORY / "bank-of-canada-currency-converter.json"
TO_OPTION_LABELS = [
    "Australian dollar",
    "Brazilian real",
    "Chinese renminbi",
    "European euro",
    "Hong Kong dollar",
    "Indian rupee",
    "Indonesian rupiah",
    "Japanese yen",
    "Malaysian ringgit",
    "Mexican peso",
    "New Zealand dollar",
    "Norwegian krone",
    "Peruvian new sol",
    "Polish zloty",
    "Russian ruble",
    "Saudi riyal",
    "Singapore dollar",
    "South African rand",
    "South Korean won",
    "Swedish krona",
    "Swiss franc",
    "Taiwanese dollar",
    "Thai baht",
    "Turkish lira",
    "UK pound sterling",
    "US dollar",
    "Vietnamese dong",
]
DATE_RANGE_OPTION_LABELS = [
    "1 week",
    "2 weeks",
    "1 month",
    "3 months",
    "6 months",
    "1 year",
    "Custom dates",
]


def canonical_payload() -> dict[str, object]:
    return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))


def write_profile(directory: Path, payload: dict[str, object], *, name: str | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    profile_id = str(payload["profile_id"])
    path = directory / (name or f"{profile_id}.json")
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def verified_evidence_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[
    dict[str, object],
    dict[str, dict[str, object]],
    dict[str, Path],
    Path,
]:
    payload = canonical_payload()
    payload["verification_status"] = "verified"
    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    verification_refs = [
        "evidence/profile_preflight.json",
        "evidence/profile_extension_e2e.json",
    ]
    provenance["derivation"] = "profile-aware-preflight-and-extension"
    provenance["verification_evidence_refs"] = verification_refs
    profile = SupportedSiteProfile.model_validate(payload, strict=True)
    digest = profile_semantic_contract_digest(profile)
    common: dict[str, object] = {
        "status": "pass",
        "profile_aware": True,
        "profile_id": profile.profile_id,
        "profile_version": profile.profile_version,
        "verifier_version": profile.verifier_version,
        "fingerprint_id": profile.fingerprint_id,
        "page": {
            "origin": profile.page.origin,
            "path": profile.page.path,
        },
        "checked_at": profile.checked_at,
        "run_at": profile.checked_at,
        "semantic_contract_sha256": digest,
        "source_revision_sha256": profile_source_revision_digest(),
        "profile_match": True,
        "field_values_read": 0,
        "website_actions_used": 0,
        "browser_errors": 0,
    }
    evidence_payloads = {
        verification_refs[0]: {
            **copy.deepcopy(common),
            "schema_version": "human-mode-supported-profile-preflight/1",
            "robots_allows_exact_page": True,
            "final_page_matches_profile": True,
            "public_no_login": True,
            "controls_checked": profile.expected.scope_counts.controls_checked,
            "sensitive_controls_found": 0,
        },
        verification_refs[1]: {
            **copy.deepcopy(common),
            "schema_version": "human-mode-supported-profile-extension-e2e/1",
            "extension_context": "true-unpacked-mv3",
            "content_protocol": "human-mode-content/2",
            "exact_origin_permission": True,
            "required_sequence": list(PROFILE_EXTENSION_REQUIRED_SEQUENCE),
            "visible_render_receipts": 2,
            "post_compile_profile_recheck": True,
            "source_highlight_reversible": True,
        },
    }
    evidence_paths: dict[str, Path] = {}
    for index, (reference, evidence_payload) in enumerate(evidence_payloads.items()):
        path = tmp_path / f"verification-{index}.json"
        path.write_text(json.dumps(evidence_payload), encoding="utf-8")
        evidence_paths[reference] = path
    provenance_stub = tmp_path / "existing-provenance.json"
    provenance_stub.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        profile_registry,
        "_resolve_provenance_file",
        lambda reference: evidence_paths.get(reference, provenance_stub),
    )
    return payload, evidence_payloads, evidence_paths, tmp_path / "profiles"


def rewrite_evidence(
    evidence_payloads: dict[str, dict[str, object]],
    evidence_paths: dict[str, Path],
) -> None:
    for reference, evidence_payload in evidence_payloads.items():
        evidence_paths[reference].write_text(json.dumps(evidence_payload), encoding="utf-8")


def test_canonical_pending_profile_is_strict_bounded_and_non_authoritative() -> None:
    profiles = load_supported_profiles()
    assert len(profiles) == 1
    profile = profiles[0]
    assert profile.profile_id == "bank-of-canada-currency-converter"
    assert profile.verification_status == "migration-pending"
    assert profile.page.origin == "https://www.bankofcanada.ca"
    assert profile.page.path == "/rates/exchange/currency-converter/"
    assert profile.page.public_no_login is True
    assert profile.capture_plan.container.value == "lookupForm"
    assert profile.capture_plan.max_controls == 6
    assert len(profile.expected.controls) == 6
    controls_by_name = {control.accessible_name: control for control in profile.expected.controls}
    assert controls_by_name["To"].option_count == len(TO_OPTION_LABELS)
    assert controls_by_name["To"].option_labels == TO_OPTION_LABELS
    assert controls_by_name["Select date range"].option_count == len(DATE_RANGE_OPTION_LABELS)
    assert controls_by_name["Select date range"].option_labels == DATE_RANGE_OPTION_LABELS
    assert all(
        control.option_labels == []
        for name, control in controls_by_name.items()
        if name not in {"To", "Select date range"}
    )
    assert profile.expected.scope_counts.controls_left_out == 4
    assert profile.supported_modes == ["clearstep", "focus", "trust"]
    assert profile.checked_at == "2026-07-13T08:53:24Z"
    assert profile.expires_at == "2026-07-27T07:05:12Z"
    assert profile.provenance.verification_evidence_refs == []
    assert profile.claims.website_approved is False
    assert profile.claims.website_endorsed is False
    assert profile.claims.website_manifest_backed is False
    serialized = profile.model_dump(mode="json")
    assert not ({"actions", "authority", "script", "selector"} & set(serialized))


@pytest.mark.parametrize(
    ("field_path", "unsafe_value"),
    [
        (("page", "origin"), "https://example.test"),
        (("page", "origin"), "https://127.0.0.1"),
        (("page", "origin"), "https://user:secret@www.bankofcanada.ca"),
        (("page", "origin"), "https://www.bankofcanada.ca:443"),
        (("page", "origin"), "https://www.bànkofcanada.ca"),
        (("page", "path"), "/rates//exchange/currency-converter/"),
        (("page", "path"), "/rates/%2e%2e/private/"),
        (("page", "path"), "/rates/exchange/currency-converter/?private=yes"),
        (("page", "path"), "/rates/exchange/currency converter/"),
        (("page", "path"), "/rates/exchange/devise-étrangère/"),
        (("profile_version",), f"1.{'0' * 29}.0"),
        (("schema_version",), "human-mode-supported-site-profile/2"),
        (("verifier_version",), "human-mode-supported-profile-verifier/2"),
    ],
)
def test_profile_contract_rejects_unsafe_targets_and_unsupported_versions(
    field_path: tuple[str, ...],
    unsafe_value: str,
) -> None:
    payload = canonical_payload()
    target: object = payload
    for key in field_path[:-1]:
        assert isinstance(target, dict)
        target = target[key]
    assert isinstance(target, dict)
    target[field_path[-1]] = unsafe_value
    with pytest.raises(ValidationError):
        SupportedSiteProfile.model_validate(payload, strict=True)


def test_profile_contract_rejects_coercion_extras_and_semantic_drift() -> None:
    for mutate in (
        lambda payload: payload["page"].__setitem__("public_no_login", "true"),  # type: ignore[union-attr]
        lambda payload: payload["capture_plan"].__setitem__("max_controls", 6.0),  # type: ignore[union-attr]
        lambda payload: payload["capture_plan"]["container"].__setitem__(  # type: ignore[index,union-attr]
            "selector", "#private-canary"
        ),
        lambda payload: payload.__setitem__("authority", {"click": False}),
        lambda payload: payload["expected"]["controls"][3].__setitem__(  # type: ignore[index,union-attr]
            "option_count", 26
        ),
        lambda payload: payload["expected"]["controls"][0].__setitem__(  # type: ignore[index,union-attr]
            "required", True
        ),
    ):
        payload = canonical_payload()
        mutate(payload)
        with pytest.raises(ValidationError):
            SupportedSiteProfile.model_validate(payload, strict=True)


def test_option_labels_are_bounded_ordered_and_data_coherent() -> None:
    payload = canonical_payload()
    expected = payload["expected"]
    assert isinstance(expected, dict)
    controls = expected["controls"]
    assert isinstance(controls, list)
    to_control = controls[3]
    date_control = controls[4]
    assert isinstance(to_control, dict)
    assert isinstance(date_control, dict)
    assert to_control["option_labels"] == TO_OPTION_LABELS
    assert date_control["option_labels"] == DATE_RANGE_OPTION_LABELS

    reversed_labels = list(reversed(TO_OPTION_LABELS))
    to_control["option_labels"] = reversed_labels
    profile = SupportedSiteProfile.model_validate(payload, strict=True)
    assert profile.expected.controls[3].option_labels == reversed_labels

    for invalid_labels in (
        TO_OPTION_LABELS[:-1],
        [*TO_OPTION_LABELS[:-1], TO_OPTION_LABELS[0]],
        [*TO_OPTION_LABELS[:-1], f"{TO_OPTION_LABELS[-1]} "],
        [*TO_OPTION_LABELS[:-1], "x" * 241],
    ):
        payload = canonical_payload()
        expected = payload["expected"]
        assert isinstance(expected, dict)
        controls = expected["controls"]
        assert isinstance(controls, list)
        to_control = controls[3]
        assert isinstance(to_control, dict)
        to_control["option_labels"] = invalid_labels
        with pytest.raises(ValidationError):
            SupportedSiteProfile.model_validate(payload, strict=True)


def test_v1_rejects_uncaptured_links_disabled_controls_and_grouped_decisions() -> None:
    for change in ("link", "disabled", "group"):
        payload = canonical_payload()
        expected = payload["expected"]
        assert isinstance(expected, dict)
        controls = expected["controls"]
        assert isinstance(controls, list)
        first_control = controls[0]
        assert isinstance(first_control, dict)
        if change == "link":
            first_control["tag"] = "a"
            first_control["input_type"] = None
        elif change == "disabled":
            first_control["disabled"] = True
        else:
            expected["grouped_decisions"] = [
                {
                    "accessible_name": "Currency choice",
                    "kind": "radio",
                    "required": False,
                    "choice_count": 2,
                }
            ]
        with pytest.raises(ValidationError):
            SupportedSiteProfile.model_validate(payload, strict=True)


def test_accessible_name_identity_is_exact_and_remains_unicode_capable() -> None:
    payload = canonical_payload()
    expected = payload["expected"]
    capture_plan = payload["capture_plan"]
    assert isinstance(expected, dict)
    assert isinstance(capture_plan, dict)
    controls = expected["controls"]
    anchors = capture_plan["anchors"]
    semantics_by_mode = expected["step_semantics_by_mode"]
    assert isinstance(controls, list)
    assert isinstance(anchors, list)
    assert isinstance(semantics_by_mode, dict)
    renames = {"Amount": "Écart", "From": "écart"}
    for control in controls:
        assert isinstance(control, dict)
        name = control["accessible_name"]
        if name in renames:
            control["accessible_name"] = renames[name]
    for anchor in anchors:
        assert isinstance(anchor, dict)
        name = anchor["value"]
        if name in renames:
            anchor["value"] = renames[name]
    for semantics in semantics_by_mode.values():
        assert isinstance(semantics, list)
        for step in semantics:
            assert isinstance(step, dict)
            name = step["source_accessible_name"]
            if name in renames:
                step["source_accessible_name"] = renames[name]

    profile = SupportedSiteProfile.model_validate(payload, strict=True)
    assert [control.accessible_name for control in profile.expected.controls[:2]] == ["Écart", "écart"]

    payload = canonical_payload()
    capture_plan = payload["capture_plan"]
    assert isinstance(capture_plan, dict)
    anchors = capture_plan["anchors"]
    assert isinstance(anchors, list)
    first_anchor = anchors[0]
    assert isinstance(first_anchor, dict)
    first_anchor["value"] = "amount"
    with pytest.raises(ValidationError):
        SupportedSiteProfile.model_validate(payload, strict=True)


def test_verified_status_cannot_be_claimed_without_new_profile_aware_evidence() -> None:
    payload = canonical_payload()
    payload["verification_status"] = "verified"
    with pytest.raises(ValidationError):
        SupportedSiteProfile.model_validate(payload, strict=True)

    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    provenance["derivation"] = "profile-aware-preflight-and-extension"
    provenance["verification_evidence_refs"] = [
        "evidence/profile_preflight.json",
        "evidence/profile_extension_e2e.json",
    ]
    verified = SupportedSiteProfile.model_validate(payload, strict=True)
    assert verified.verification_status == "verified"


def test_loader_rejects_invented_profile_verification_evidence(tmp_path: Path) -> None:
    payload = canonical_payload()
    payload["verification_status"] = "verified"
    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    provenance["derivation"] = "profile-aware-preflight-and-extension"
    provenance["verification_evidence_refs"] = [
        "evidence/invented_profile_preflight.json",
        "evidence/invented_profile_extension_e2e.json",
    ]
    profile_dir = tmp_path / "profiles"
    write_profile(profile_dir, payload)
    with pytest.raises(ProfileRegistryError, match="^invalid_profile_provenance$"):
        load_supported_profiles(profile_dir)


def test_loader_accepts_exact_typed_profile_aware_verification_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload, _evidence_payloads, _evidence_paths, profile_dir = verified_evidence_fixture(
        tmp_path,
        monkeypatch,
    )
    write_profile(profile_dir, payload)
    profiles = load_supported_profiles(profile_dir)
    assert len(profiles) == 1
    assert profiles[0].verification_status == "verified"
    assert len(profiles[0].provenance.verification_evidence_refs) == 2


def test_loader_rejects_pending_sample_and_browser_smoke_as_verification_evidence(
    tmp_path: Path,
) -> None:
    payload = canonical_payload()
    payload["verification_status"] = "verified"
    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    provenance["derivation"] = "profile-aware-preflight-and-extension"
    provenance["verification_evidence_refs"] = [
        "evidence/samples/supported_site_profiles.json",
        "evidence/live_adapter_smoke.json",
    ]
    profile_dir = tmp_path / "profiles"
    write_profile(profile_dir, payload)
    with pytest.raises(ProfileRegistryError, match="^unverified_profile_evidence$"):
        load_supported_profiles(profile_dir)


@pytest.mark.parametrize(
    "change",
    [
        "missing_schema",
        "unknown_schema",
        "duplicate_schema",
        "failed_status",
        "pending_status",
        "not_profile_aware",
        "integer_profile_aware",
        "wrong_profile_id",
        "wrong_profile_version",
        "wrong_verifier_version",
        "wrong_fingerprint_id",
        "wrong_origin",
        "wrong_path",
        "wrong_checked_at",
        "wrong_digest",
        "wrong_source_revision",
        "run_too_old",
        "run_after_checked",
        "profile_match_false",
        "field_value_read",
        "boolean_field_value_read",
        "website_action_used",
        "boolean_website_action_used",
        "browser_error",
        "preflight_proof_false",
        "preflight_control_count",
        "extension_context",
        "extension_sequence",
        "extension_recheck_false",
        "extension_render_bool",
        "identical_record_shapes",
        "extra_field",
    ],
)
def test_loader_rejects_unbound_or_unsafe_typed_verification_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    payload, evidence_payloads, evidence_paths, profile_dir = verified_evidence_fixture(
        tmp_path,
        monkeypatch,
    )
    references = list(evidence_payloads)
    preflight = evidence_payloads[references[0]]
    extension = evidence_payloads[references[1]]
    if change == "missing_schema":
        preflight.pop("schema_version")
    elif change == "unknown_schema":
        preflight["schema_version"] = "human-mode-supported-profile-other/1"
    elif change == "duplicate_schema":
        extension["schema_version"] = preflight["schema_version"]
    elif change == "failed_status":
        preflight["status"] = "fail"
    elif change == "pending_status":
        preflight["status"] = "pending"
    elif change == "not_profile_aware":
        preflight["profile_aware"] = False
    elif change == "integer_profile_aware":
        preflight["profile_aware"] = 1
    elif change == "wrong_profile_id":
        preflight["profile_id"] = "other-profile"
    elif change == "wrong_profile_version":
        preflight["profile_version"] = "2.0.0"
    elif change == "wrong_verifier_version":
        preflight["verifier_version"] = "human-mode-supported-profile-verifier/2"
    elif change == "wrong_fingerprint_id":
        preflight["fingerprint_id"] = "other-fingerprint"
    elif change == "wrong_origin":
        page = preflight["page"]
        assert isinstance(page, dict)
        page["origin"] = "https://other.example.org"
    elif change == "wrong_path":
        page = preflight["page"]
        assert isinstance(page, dict)
        page["path"] = "/other/"
    elif change == "wrong_checked_at":
        preflight["checked_at"] = "2026-07-14T08:53:24Z"
    elif change == "wrong_digest":
        preflight["semantic_contract_sha256"] = "0" * 64
    elif change == "wrong_source_revision":
        preflight["source_revision_sha256"] = "0" * 64
    elif change == "run_too_old":
        preflight["run_at"] = "2026-07-12T08:53:23Z"
    elif change == "run_after_checked":
        preflight["run_at"] = "2026-07-13T08:53:25Z"
    elif change == "profile_match_false":
        preflight["profile_match"] = False
    elif change == "field_value_read":
        preflight["field_values_read"] = 1
    elif change == "boolean_field_value_read":
        preflight["field_values_read"] = False
    elif change == "website_action_used":
        preflight["website_actions_used"] = 1
    elif change == "boolean_website_action_used":
        preflight["website_actions_used"] = False
    elif change == "browser_error":
        preflight["browser_errors"] = 1
    elif change == "preflight_proof_false":
        preflight["robots_allows_exact_page"] = False
    elif change == "preflight_control_count":
        preflight["controls_checked"] = 5
    elif change == "extension_context":
        extension["extension_context"] = "simulated-panel"
    elif change == "extension_sequence":
        sequence = extension["required_sequence"]
        assert isinstance(sequence, list)
        sequence.reverse()
    elif change == "extension_recheck_false":
        extension["post_compile_profile_recheck"] = False
    elif change == "extension_render_bool":
        extension["visible_render_receipts"] = True
    elif change == "identical_record_shapes":
        evidence_payloads[references[1]] = copy.deepcopy(preflight)
        evidence_payloads[references[1]]["schema_version"] = (
            "human-mode-supported-profile-extension-e2e/1"
        )
    else:
        preflight["unexpected"] = "not-allowed"
    rewrite_evidence(evidence_payloads, evidence_paths)
    write_profile(profile_dir, payload)
    with pytest.raises(ProfileRegistryError, match="^unverified_profile_evidence$"):
        load_supported_profiles(profile_dir)


def test_verified_profile_requires_exactly_two_evidence_refs_and_pending_requires_none() -> None:
    for reference_count in (1, 3):
        payload = canonical_payload()
        payload["verification_status"] = "verified"
        provenance = payload["provenance"]
        assert isinstance(provenance, dict)
        provenance["derivation"] = "profile-aware-preflight-and-extension"
        provenance["verification_evidence_refs"] = [
            f"evidence/profile-verification-{index}.json" for index in range(reference_count)
        ]
        with pytest.raises(ValidationError):
            SupportedSiteProfile.model_validate(payload, strict=True)

    payload = canonical_payload()
    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    provenance["verification_evidence_refs"] = [
        "evidence/profile_preflight.json",
        "evidence/profile_extension_e2e.json",
    ]
    with pytest.raises(ValidationError):
        SupportedSiteProfile.model_validate(payload, strict=True)


def test_semantic_digest_binds_ordered_choices_but_not_status_or_evidence_ref_order() -> None:
    pending_profile = SupportedSiteProfile.model_validate(canonical_payload(), strict=True)
    pending_digest = profile_semantic_contract_digest(pending_profile)
    payload = canonical_payload()
    payload["verification_status"] = "verified"
    provenance = payload["provenance"]
    assert isinstance(provenance, dict)
    provenance["derivation"] = "profile-aware-preflight-and-extension"
    provenance["verification_evidence_refs"] = [
        "evidence/profile_preflight.json",
        "evidence/profile_extension_e2e.json",
    ]
    profile = SupportedSiteProfile.model_validate(payload, strict=True)
    digest = profile_semantic_contract_digest(profile)
    assert digest == pending_digest

    reordered_refs = copy.deepcopy(payload)
    reordered_provenance = reordered_refs["provenance"]
    assert isinstance(reordered_provenance, dict)
    refs = reordered_provenance["verification_evidence_refs"]
    assert isinstance(refs, list)
    refs.reverse()
    assert profile_semantic_contract_digest(
        SupportedSiteProfile.model_validate(reordered_refs, strict=True)
    ) == digest

    changed_choices = copy.deepcopy(payload)
    expected = changed_choices["expected"]
    assert isinstance(expected, dict)
    controls = expected["controls"]
    assert isinstance(controls, list)
    to_control = controls[3]
    assert isinstance(to_control, dict)
    labels = to_control["option_labels"]
    assert isinstance(labels, list)
    labels.reverse()
    assert profile_semantic_contract_digest(
        SupportedSiteProfile.model_validate(changed_choices, strict=True)
    ) != digest


def test_loader_rejects_evidence_after_semantic_contract_changes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload, _evidence_payloads, _evidence_paths, profile_dir = verified_evidence_fixture(
        tmp_path,
        monkeypatch,
    )
    capture_plan = payload["capture_plan"]
    assert isinstance(capture_plan, dict)
    allowed_text_kinds = capture_plan["allowed_text_kinds"]
    assert isinstance(allowed_text_kinds, list)
    allowed_text_kinds.reverse()
    write_profile(profile_dir, payload)
    with pytest.raises(ProfileRegistryError, match="^unverified_profile_evidence$"):
        load_supported_profiles(profile_dir)


def test_historical_expiry_is_build_valid_but_interval_is_strict() -> None:
    payload = canonical_payload()
    payload["checked_at"] = "2020-01-01T00:00:00Z"
    payload["expires_at"] = "2020-01-14T23:59:59Z"
    assert SupportedSiteProfile.model_validate(payload, strict=True).expires_at.startswith("2020-")

    payload["expires_at"] = "2020-01-15T00:00:01Z"
    with pytest.raises(ValidationError):
        SupportedSiteProfile.model_validate(payload, strict=True)


def test_loader_rejects_duplicate_keys_non_finite_numbers_and_oversized_data(tmp_path: Path) -> None:
    profile_dir = tmp_path / "profiles"
    profile_dir.mkdir()
    raw = PROFILE_PATH.read_text(encoding="utf-8")
    duplicate = raw.replace(
        '"profile_id": "bank-of-canada-currency-converter",',
        '"profile_id": "bank-of-canada-currency-converter",\n  "profile_id": "private-canary",',
        1,
    )
    (profile_dir / PROFILE_PATH.name).write_text(duplicate, encoding="utf-8")
    with pytest.raises(ProfileRegistryError, match="^duplicate_profile_key$") as duplicate_error:
        load_supported_profiles(profile_dir)
    assert "private-canary" not in str(duplicate_error.value)

    non_finite = raw.replace('"max_controls": 6', '"max_controls": NaN')
    (profile_dir / PROFILE_PATH.name).write_text(non_finite, encoding="utf-8")
    with pytest.raises(ProfileRegistryError, match="^invalid_profile_number$"):
        load_supported_profiles(profile_dir)

    (profile_dir / PROFILE_PATH.name).write_bytes(b"{" + (b" " * MAX_PROFILE_FILE_BYTES))
    with pytest.raises(ProfileRegistryError, match="^invalid_profile_size$"):
        load_supported_profiles(profile_dir)


def test_loader_rejects_missing_registry_duplicate_targets_and_filename_ambiguity(tmp_path: Path) -> None:
    with pytest.raises(ProfileRegistryError, match="^invalid_profile_directory$"):
        load_supported_profiles(tmp_path / "missing")

    profile_dir = tmp_path / "profiles"
    profile_dir.mkdir()
    assert load_supported_profiles(profile_dir) == ()

    canonical = canonical_payload()
    write_profile(profile_dir, canonical)
    second = copy.deepcopy(canonical)
    second["profile_id"] = "second-currency-converter"
    write_profile(profile_dir, second)
    with pytest.raises(ProfileRegistryError, match="^duplicate_profile_target$"):
        load_supported_profiles(profile_dir)

    for child in profile_dir.iterdir():
        child.unlink()
    write_profile(profile_dir, canonical, name="wrong-name.json")
    with pytest.raises(ProfileRegistryError, match="^profile_filename_mismatch$"):
        load_supported_profiles(profile_dir)
