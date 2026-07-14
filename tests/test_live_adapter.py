from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from human_mode.api import app

from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import Mode

FIXTURE = Path(__file__).parent / "fixtures" / "live_page_snapshot.json"
client = TestClient(app)
DRAFT_WARNING = "This is a draft based on the page. Check every step against the original website."


def sample() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_live_page_compiles_read_only_and_source_linked() -> None:
    request = LiveCompileRequest(page=LivePageSnapshot.model_validate(sample()), mode=Mode.CLEARSTEP)
    result = compile_live_page(request)
    assert result.read_only is True
    assert result.verification.passed is True
    assert result.steps
    assert all(step.action_id is None for step in result.steps)
    assert all(step.metadata["read_only"] is True for step in result.steps)
    assert all(step.metadata["source_selector"] == step.source_refs[0].locator for step in result.steps)
    assert result.extraction.consequential_actions_detected == 2
    assert result.privacy.values_transmitted is False
    assert DRAFT_WARNING in result.warnings


def test_live_copy_removes_duplicate_labels_and_status_words() -> None:
    result = compile_live_page(
        LiveCompileRequest(page=LivePageSnapshot.model_validate(sample()), mode=Mode.CLEARSTEP)
    )
    by_selector = {step.metadata["source_selector"]: step for step in result.steps}
    assert by_selector["#legalName"].title == "Legal name"
    assert by_selector["#phone"].title == "Telephone number"
    save_consequence = by_selector["#saveProgress"].consequence
    assert save_consequence is not None
    assert save_consequence.casefold().count("save progress") == 1


def test_manifest_declaration_does_not_upgrade_candidate_trust() -> None:
    data = sample()
    data["manifest_url"] = "https://services.example.test/.well-known/human-mode.json"
    result = compile_live_page(
        LiveCompileRequest(page=LivePageSnapshot.model_validate(data), mode=Mode.TRUST)
    )
    assert DRAFT_WARNING in result.warnings
    assert any("has not checked it yet" in warning for warning in result.warnings)


def test_user_goal_overrides_page_heading_without_changing_source_graph() -> None:
    request = LiveCompileRequest(
        page=LivePageSnapshot.model_validate(sample()),
        mode=Mode.FOCUS,
        user_goal="Get a recreation pass for swimming",
    )
    result = compile_live_page(request)
    assert result.goal == "Get a recreation pass for swimming"
    assert result.graph.source_url == "https://services.example.test/access-pass"
    assert result.verification.passed


def test_live_snapshot_strips_query_and_fragment() -> None:
    data = sample()
    data["url"] = "https://services.example.test/access-pass?session=private#document"
    snapshot = LivePageSnapshot.model_validate(data)
    assert snapshot.url == "https://services.example.test/access-pass"


def test_live_snapshot_rejects_values_transmitted_true() -> None:
    data = sample()
    data["privacy"]["values_transmitted"] = True
    with pytest.raises(ValidationError):
        LivePageSnapshot.model_validate(data)


def test_live_element_rejects_raw_value_property() -> None:
    data = sample()
    data["elements"][0]["value"] = "must not enter the contract"
    with pytest.raises(ValidationError):
        LivePageSnapshot.model_validate(data)


def test_live_snapshot_rejects_duplicate_element_ids() -> None:
    data = sample()
    data["elements"][1]["element_id"] = data["elements"][0]["element_id"]
    with pytest.raises(ValidationError, match="Live element IDs must be unique"):
        LivePageSnapshot.model_validate(data)


def test_live_compile_api() -> None:
    response = client.post(
        "/api/live/compile",
        json={"page": sample(), "mode": "trust", "user_goal": "Review this application safely", "prefer_live_ai": False},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["read_only"] is True
    assert result["verification"]["passed"] is True
    assert result["privacy"]["values_transmitted"] is False
    assert all(step["action_id"] is None for step in result["steps"])


def test_live_compile_validation_response_does_not_reflect_forbidden_values() -> None:
    canary = "private-value-must-not-return-91d7"
    page = sample()
    page["elements"][0]["value"] = canary

    response = client.post(
        "/api/live/compile",
        json={"page": page, "mode": "clearstep", "prefer_live_ai": False},
    )

    assert response.status_code == 422
    assert canary not in response.text
    detail = response.json()["detail"]
    assert detail == [
        {
            "type": "extra_forbidden",
            "loc": ["body", "page", "elements", 0, "<unsupported-field>"],
            "msg": "Input does not match the live-page contract.",
        }
    ]
    assert set(detail[0]) == {"type", "loc", "msg"}


def test_live_capabilities_are_explicitly_non_agentic() -> None:
    response = client.get("/api/live/capabilities")
    assert response.status_code == 200
    result = response.json()
    assert result["capture"]["field_values"] is False
    assert result["authority"]["read_only"] is True
    assert result["authority"]["click"] is False
    assert result["authority"]["submit"] is False
    assert result["authority"]["purchase"] is False
