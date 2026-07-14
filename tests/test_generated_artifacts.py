from __future__ import annotations

import copy
import hashlib
import json
import time

from jsonschema import Draft202012Validator

from human_mode.compiler import compile_experience
from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import CompileRequest, Mode, ReceiptRequest
from human_mode.receipts import create_receipt
from human_mode.supported_profiles import SupportedProfileList, load_supported_profiles
from scripts.generate_artifacts import ROOT, SAMPLE_GENERATED_AT, render_artifacts, stale_artifacts


def _receipt_request() -> ReceiptRequest:
    return ReceiptRequest(
        scenario_id="toy",
        mode=Mode.PICTUREPATH,
        action_id="action.send_parent_request",
        outcome="parent_approved",
        values={"selected_product": "moon_rocket", "price": 24.99},
        disclosures=["selected product", "grown-up's rules"],
        source_node_ids=["action.send_parent_request"],
    )


def _live_request() -> LiveCompileRequest:
    fixture = ROOT / "tests" / "fixtures" / "live_page_snapshot.json"
    snapshot = LivePageSnapshot.model_validate_json(fixture.read_text(encoding="utf-8"))
    return LiveCompileRequest(
        page=snapshot,
        mode=Mode.CLEARSTEP,
        user_goal="Apply for a reduced-fee recreation pass",
        prefer_live_ai=False,
    )


def test_rendered_artifacts_are_byte_reproducible() -> None:
    first = render_artifacts()
    second = render_artifacts()

    assert first == second


def test_checked_in_artifacts_match_the_generator() -> None:
    assert stale_artifacts(render_artifacts()) == []


def test_generated_artifacts_are_utf8_with_lf_endings() -> None:
    for path, data in render_artifacts().items():
        data.decode("utf-8")
        assert data.endswith(b"\n"), path.relative_to(ROOT)
        assert b"\r" not in data, path.relative_to(ROOT)


def test_generated_profile_registry_strictly_matches_runtime_data() -> None:
    sample = ROOT / "evidence" / "samples" / "supported_site_profiles.json"
    generated = SupportedProfileList.model_validate_json(sample.read_text(encoding="utf-8"), strict=True)
    runtime = SupportedProfileList(profiles=list(load_supported_profiles()))

    assert generated == runtime
    assert generated.profiles[0].verification_status == "migration-pending"


def test_published_profile_schema_enforces_status_provenance_and_fixed_fields() -> None:
    schema = json.loads((ROOT / "schemas" / "supported_site_profiles.schema.json").read_text(encoding="utf-8"))
    sample = json.loads((ROOT / "evidence" / "samples" / "supported_site_profiles.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    assert list(validator.iter_errors(sample)) == []

    verified_without_proof = copy.deepcopy(sample)
    verified_without_proof["profiles"][0]["verification_status"] = "verified"
    assert list(validator.iter_errors(verified_without_proof))

    for field_path in (
        ("schema_version",),
        ("page", "public_no_login"),
        ("capture_plan", "container", "kind"),
        ("capture_plan", "anchors", 0, "match"),
        ("expected", "controls", 0, "input_type"),
        ("expected", "grouped_decisions"),
    ):
        missing_fixed_field = copy.deepcopy(sample)
        target = missing_fixed_field["profiles"][0]
        for key in field_path[:-1]:
            target = target[key]
        del target[field_path[-1]]
        assert list(validator.iter_errors(missing_fixed_field)), field_path

    pending_with_verified_derivation = copy.deepcopy(sample)
    pending_with_verified_derivation["profiles"][0]["provenance"]["derivation"] = (
        "profile-aware-preflight-and-extension"
    )
    assert list(validator.iter_errors(pending_with_verified_derivation))


def test_fixed_receipt_is_stable_and_has_a_valid_hash() -> None:
    request = _receipt_request()
    first = create_receipt(request, created_at=SAMPLE_GENERATED_AT)
    second = create_receipt(request, created_at=SAMPLE_GENERATED_AT)
    canonical = {"created_at": SAMPLE_GENERATED_AT, **request.model_dump(mode="json")}
    expected_digest = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    assert first == second
    assert first.integrity_sha256 == expected_digest
    assert first.receipt_id == f"hmr-{expected_digest[:16]}"


def test_runtime_defaults_still_create_fresh_metadata() -> None:
    compile_request = CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP)
    first_experience = compile_experience(compile_request)
    first_live = compile_live_page(_live_request())
    first_receipt = create_receipt(_receipt_request())
    time.sleep(0.02)
    second_experience = compile_experience(compile_request)
    second_live = compile_live_page(_live_request())
    second_receipt = create_receipt(_receipt_request())

    assert first_experience.experience_id != second_experience.experience_id
    assert first_experience.graph.generated_at != second_experience.graph.generated_at
    assert first_live.compilation_id != second_live.compilation_id
    assert first_live.graph.generated_at != second_live.graph.generated_at
    assert first_receipt.receipt_id != second_receipt.receipt_id
    assert first_receipt.created_at != second_receipt.created_at
