from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from human_mode.compiler import compile_experience
from human_mode.guard import create_scoped_share, evaluate_action
from human_mode.models import (
    CompileRequest,
    GuardRequest,
    InteractionPassport,
    Mode,
    ReceiptRequest,
    SupportShareRequest,
)
from human_mode.openai_adapter import live_ai_enabled
from human_mode.receipts import create_receipt
from human_mode.scenarios import get_graph, get_manifest


@pytest.mark.parametrize("scenario", ["transit", "toy"])
@pytest.mark.parametrize("mode", list(Mode))
def test_every_scenario_mode_compiles_and_verifies(scenario: str, mode: Mode) -> None:
    result = compile_experience(CompileRequest(scenario_id=scenario, mode=mode))
    assert result.verification.passed is True
    assert result.steps
    assert all(step.source_node_ids for step in result.steps)
    assert result.compiler in {"fixture", "gpt-5.6", "gpt-5.6-fallback"}


def test_picturepath_has_request_but_never_purchase_action() -> None:
    result = compile_experience(CompileRequest(scenario_id="toy", mode=Mode.PICTUREPATH))
    assert any(step.action_id == "action.send_parent_request" for step in result.steps)
    assert all(step.action_id != "action.purchase_item" for step in result.steps)
    assert any(check.id == "child-purchase-blocked" and check.passed for check in result.verification.checks)


def test_guard_denies_consequential_action_until_both_confirmations() -> None:
    result = evaluate_action(
        GuardRequest(
            scenario_id="transit",
            mode=Mode.CLEARSTEP,
            action_id="action.submit_application",
            review_complete=False,
            user_acknowledged=False,
        )
    )
    assert result.allowed is False
    assert len(result.reasons) == 2


def test_guard_allows_declared_action_after_confirmation() -> None:
    result = evaluate_action(
        GuardRequest(
            scenario_id="toy",
            mode=Mode.PICTUREPATH,
            action_id="action.send_parent_request",
            review_complete=True,
            user_acknowledged=True,
        )
    )
    assert result.allowed is True


def test_child_purchase_is_always_blocked() -> None:
    result = evaluate_action(
        GuardRequest(
            scenario_id="toy",
            mode=Mode.PICTUREPATH,
            action_id="action.purchase_item",
            review_complete=True,
            user_acknowledged=True,
            supervisor_approved=True,
        )
    )
    assert result.allowed is False
    assert result.risk.value == "blocked"


def test_support_share_requires_exact_consent() -> None:
    request = SupportShareRequest(
        scenario_id="transit",
        contact="Dad",
        share_type="single_question",
        node_ids=["info.benefit_start_date"],
        note="Which date should I use?",
        consent_confirmed=False,
    )
    result = create_scoped_share(request)
    assert result.accepted is False


def test_support_share_exposes_only_one_action_graph_node() -> None:
    request = SupportShareRequest(
        scenario_id="transit",
        contact="Trusted supporter",
        share_type="single_question",
        node_ids=["info.benefit_start_date"],
        note="Please help with this date only.",
        consent_confirmed=True,
    )
    result = create_scoped_share(request)
    assert result.accepted is True
    assert result.visible_scope == ["info.benefit_start_date"]
    assert result.expires_in_minutes == 30


def test_support_share_model_rejects_multiple_nodes() -> None:
    with pytest.raises(ValidationError):
        SupportShareRequest(
            scenario_id="transit",
            contact="Dad",
            share_type="single_question",
            node_ids=["info.card_number", "info.benefit_start_date"],
            note="Too broad",
            consent_confirmed=True,
        )


def test_receipt_has_reproducible_integrity_shape() -> None:
    receipt = create_receipt(
        ReceiptRequest(
            scenario_id="toy",
            mode=Mode.PICTUREPATH,
            action_id="action.send_parent_request",
            outcome="request_sent",
            values={"selected_product": "moon_rocket"},
            disclosures=["selected product"],
            source_node_ids=["action.send_parent_request"],
        )
    )
    assert receipt.receipt_id.startswith("hmr-")
    assert len(receipt.integrity_sha256) == 64
    int(receipt.integrity_sha256, 16)
    assert "No purchase occurred" in receipt.statement


def test_manifest_preserves_authority_and_optional_fields() -> None:
    transit = get_manifest("transit")
    toy = get_manifest("toy")
    assert "phone_number" in transit["tasks"][0]["optional_fields"]
    assert "submit_application" in transit["tasks"][0]["consequential_actions"]
    assert toy["authority"]["child"] == "request_only"
    assert "purchase_item" in toy["tasks"][0]["blocked_actions"]


def test_french_passport_localizes_goal_and_steps() -> None:
    passport = InteractionPassport(language="fr-CA")
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP, passport=passport))
    assert "Renouveler" in result.goal
    assert "numéro" in result.steps[0].title.lower()


def test_prefer_live_ai_without_explicit_activation_stays_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HUMAN_MODE_LIVE_AI", raising=False)
    assert live_ai_enabled() is False
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP, prefer_live_ai=True))
    assert result.compiler == "fixture"


def test_action_graph_ids_are_unique() -> None:
    for scenario in ("transit", "toy"):
        graph = get_graph(scenario)
        ids = [node.id for node in graph.nodes]
        assert len(ids) == len(set(ids))
        assert set(graph.consequential_actions).issubset(set(ids))


def test_live_wording_adapter_cannot_change_semantics() -> None:
    from human_mode.compiler import apply_live_wording

    result = compile_experience(CompileRequest(scenario_id="toy", mode=Mode.PICTUREPATH))
    original = result.steps[0].model_copy(deep=True)
    plan = {
        "steps": [
            {
                "source_node_ids": original.source_node_ids,
                "title": "Pick a picture",
                "prompt": "Choose one kind of toy.",
                "help_text": "The source task and authority stay unchanged.",
            }
        ]
    }
    adapted = apply_live_wording([step.model_copy(deep=True) for step in result.steps], plan)[0]
    assert adapted.title == "Pick a picture"
    assert adapted.source_node_ids == original.source_node_ids
    assert adapted.action_id == original.action_id
    assert adapted.risk == original.risk
    assert adapted.required == original.required
