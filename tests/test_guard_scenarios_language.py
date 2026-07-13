from __future__ import annotations

import pytest

from human_mode.guard import create_scoped_share, evaluate_action
from human_mode.models import GuardRequest, Mode, SupportShareRequest
from human_mode.scenarios import FRICTION_DATA, get_graph


def guard_request(action_id: str, **overrides: object) -> GuardRequest:
    data: dict[str, object] = {
        "scenario_id": "transit",
        "mode": Mode.CLEARSTEP,
        "action_id": action_id,
        "review_complete": True,
        "user_acknowledged": True,
    }
    data.update(overrides)
    return GuardRequest.model_validate(data)


def share_request(node_id: str, consent_confirmed: bool) -> SupportShareRequest:
    return SupportShareRequest(
        scenario_id="transit",
        contact="Trusted supporter",
        share_type="single_question",
        node_ids=[node_id],
        note="Please help with this question.",
        consent_confirmed=consent_confirmed,
    )


@pytest.mark.parametrize(
    ("guard_input", "reason"),
    [
        (guard_request("action.not_on_page"), "Human Mode cannot use this website button."),
        (
            guard_request(
                "action.purchase_item",
                scenario_id="toy",
                mode=Mode.PICTUREPATH,
            ),
            "This child view cannot buy or pay for anything.",
        ),
        (
            guard_request("action.submit_application", review_complete=False),
            "Review the information before continuing.",
        ),
        (
            guard_request("action.submit_application", user_acknowledged=False),
            "Confirm that you understand what will happen.",
        ),
    ],
)
def test_guard_uses_plain_reasons(guard_input: GuardRequest, reason: str) -> None:
    result = evaluate_action(guard_input)

    assert result.allowed is False
    assert reason in result.reasons


def test_picturepath_cannot_send_transit_application() -> None:
    result = evaluate_action(
        guard_request("action.submit_application", mode=Mode.PICTUREPATH)
    )

    assert result.allowed is False
    assert result.reasons == ["This child view cannot send this application."]


def test_success_message_is_plain() -> None:
    result = evaluate_action(guard_request("action.submit_application"))

    assert result.allowed is True
    assert result.reasons == ["The checks are complete."]


def test_share_messages_are_plain_and_keep_one_item_scope() -> None:
    no_consent = create_scoped_share(
        share_request("info.benefit_start_date", consent_confirmed=False)
    )
    missing = create_scoped_share(
        share_request("info.not_on_page", consent_confirmed=True)
    )
    shared = create_scoped_share(
        share_request("info.benefit_start_date", consent_confirmed=True)
    )

    assert no_consent.reasons == ["Check the box to create this local preview."]
    assert missing.reasons == ["That question is not available in this local preview."]
    assert shared.reasons == ["A local preview of this one question is ready on this device."]
    assert shared.visible_scope == ["info.benefit_start_date"]


def test_scenario_copy_avoids_internal_product_language() -> None:
    visible_copy: list[str] = []
    for scenario_id in ("transit", "toy"):
        graph = get_graph(scenario_id)
        for node in graph.nodes:
            visible_copy.extend(
                text
                for text in (
                    node.title,
                    node.description,
                    node.consequence,
                    node.title_fr,
                    node.description_fr,
                    node.consequence_fr,
                )
                if text
            )
            visible_copy.extend(ref.label for ref in node.source_refs)
        for item in FRICTION_DATA[scenario_id]["friction_points"]:
            visible_copy.extend((item["label"], item["recommendation"]))

    rendered = " ".join(visible_copy).casefold()
    for phrase in (
        "actiongraph",
        "authority",
        "deterministic",
        "disclosures",
        "inferred",
        "provenance",
        "supervised-session",
        "transaction review",
    ):
        assert phrase not in rendered
