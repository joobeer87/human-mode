from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from human_mode.compiler import apply_live_wording, compile_experience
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
from human_mode.plain_language import PlainLanguageError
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
    guard_copy = " ".join(
        [guard.label for guard in result.guardrails]
        + [guard.reason or "" for guard in result.guardrails]
        + [item for guard in result.guardrails for item in guard.required_confirmations]
    ).casefold()
    for misleading in ("sending the transit form", "same-device request", "parent-only checkout", "child can ask for"):
        assert misleading not in guard_copy


def test_picturepath_has_request_but_never_purchase_action() -> None:
    result = compile_experience(CompileRequest(scenario_id="toy", mode=Mode.PICTUREPATH))
    assert any(step.action_id == "action.send_parent_request" for step in result.steps)
    assert all(step.action_id != "action.purchase_item" for step in result.steps)
    assert any(check.id == "child-purchase-blocked" and check.passed for check in result.verification.checks)


@pytest.mark.parametrize(
    ("language", "first_prompt", "last_prompt"),
    [
        ("en-CA", "Choose one. Tap Hear it to listen.", "Show your choice to your grown-up on this device."),
        ("fr-CA", "Choisis-en un. Appuie sur Écouter.", "Montre ton choix à ton adulte sur cet appareil."),
    ],
)
def test_picturepath_uses_short_direct_language(language: str, first_prompt: str, last_prompt: str) -> None:
    result = compile_experience(
        CompileRequest(
            scenario_id="toy",
            mode=Mode.PICTUREPATH,
            passport=InteractionPassport(language=language),
        )
    )
    assert result.steps[0].prompt == first_prompt
    assert result.steps[-1].prompt == last_prompt
    assert all(len(step.prompt.split()) <= 16 for step in result.steps)
    assert len(result.steps) == 3
    assert all("Dad" not in step.prompt and "papa" not in step.prompt.lower() for step in result.steps)


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("language", ["en-CA", "fr-CA"])
def test_every_toy_mode_keeps_the_grown_up_review_on_this_device(mode: Mode, language: str) -> None:
    result = compile_experience(
        CompileRequest(
            scenario_id="toy",
            mode=mode,
            passport=InteractionPassport(language=language),
        )
    )
    action_step = next(step for step in result.steps if step.action_id == "action.send_parent_request")
    combined_copy = " ".join(f"{step.title} {step.prompt}" for step in result.steps).casefold()
    assert "dad" not in combined_copy
    assert "papa" not in combined_copy
    assert "on this device" in action_step.prompt or "sur cet appareil" in action_step.prompt
    assert "send a request" not in action_step.prompt.casefold()
    assert "envoyez une demande" not in action_step.prompt.casefold()
    assert "this can ask" not in combined_copy


@pytest.mark.parametrize("mode", list(Mode))
@pytest.mark.parametrize("language", ["en-CA", "fr-CA"])
def test_every_transit_mode_says_the_demo_sends_nothing(mode: Mode, language: str) -> None:
    result = compile_experience(
        CompileRequest(
            scenario_id="transit",
            mode=mode,
            passport=InteractionPassport(language=language),
        )
    )
    visible_copy = " ".join(
        text
        for step in result.steps
        for text in (step.title, step.prompt, step.help_text, step.consequence)
        if text
    ).casefold()
    if language == "en-CA":
        assert "this demo sends nothing" in visible_copy
        assert "metrolink receives" not in visible_copy
        assert "nothing is sent until" not in visible_copy
        assert "before you send" not in visible_copy
    else:
        assert "cette démo n'envoie rien" in visible_copy
        assert "metrolink reçoit" not in visible_copy
        assert "rien n'est envoyé avant" not in visible_copy
        assert "avant d'envoyer" not in visible_copy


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
    assert "Nothing was sent or bought" in receipt.statement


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


@pytest.mark.parametrize(
    ("scenario", "mode", "language"),
    [
        ("transit", Mode.CLEARSTEP, "en-CA"),
        ("transit", Mode.TRUST, "fr-CA"),
        ("toy", Mode.PICTUREPATH, "en-CA"),
    ],
)
def test_fixture_wording_uses_public_language(scenario: str, mode: Mode, language: str) -> None:
    passport = InteractionPassport(language=language)
    result = compile_experience(CompileRequest(scenario_id=scenario, mode=mode, passport=passport))
    visible_wording = " ".join(
        text
        for item in result.steps
        for text in (item.title, item.prompt, item.help_text)
        if text
    ).casefold()
    for jargon in (
        "actiongraph", "semantic", "compiler", "runtime", "fixture", "provenance", "authority",
        "disclosure", "transaction", "checkout", "supervised-session", "sponsored placement",
    ):
        assert jargon not in visible_wording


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
    result = compile_experience(CompileRequest(scenario_id="toy", mode=Mode.PICTUREPATH))
    original = result.steps[0].model_copy(deep=True)
    plan = {
        "mode": Mode.PICTUREPATH.value,
        "summary": "Short, clear wording for this view.",
        "steps": [
            {
                "source_node_ids": original.source_node_ids,
                "title": "Pick a picture",
                "prompt": "Choose one kind of toy.",
                "help_text": "This only changes the words you see.",
            }
        ]
    }
    adapted = apply_live_wording([step.model_copy(deep=True) for step in result.steps], plan, Mode.PICTUREPATH)[0]
    assert adapted.title == "Pick a picture"
    assert adapted.audio_text == "Pick a picture. Choose one kind of toy."
    assert adapted.source_node_ids == original.source_node_ids
    assert adapted.action_id == original.action_id
    assert adapted.risk == original.risk
    assert adapted.required == original.required


def test_live_wording_accepts_plain_french() -> None:
    passport = InteractionPassport(language="fr-CA")
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP, passport=passport))
    original = result.steps[0]
    plan = {
        "mode": Mode.CLEARSTEP.value,
        "summary": "Des mots simples pour cette vue.",
        "steps": [
            {
                "source_node_ids": original.source_node_ids,
                "title": "Trouvez votre numéro",
                "prompt": "Regardez le devant de votre carte et entrez les dix chiffres.",
                "help_text": "Vous pouvez prendre votre temps.",
            }
        ],
    }
    adapted = apply_live_wording(result.steps, plan, Mode.CLEARSTEP)
    assert adapted[0].title == "Trouvez votre numéro"
    assert adapted[0].prompt.endswith("dix chiffres.")


@pytest.mark.parametrize(
    "safe_message",
    ["This demo sends nothing.", "Cette démo n'envoie rien."],
)
def test_live_wording_allows_clear_no_action_messages(safe_message: str) -> None:
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP))
    plan = {
        "mode": Mode.CLEARSTEP.value,
        "summary": "Clear wording.",
        "steps": [
            {
                "source_node_ids": result.steps[0].source_node_ids,
                "title": "Find your number",
                "prompt": "Enter the number printed on your card.",
                "help_text": safe_message,
            }
        ],
    }
    adapted = apply_live_wording(result.steps, plan, Mode.CLEARSTEP)
    assert adapted[0].help_text == safe_message


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("prompt", "The semantic compiler preserved the ActionGraph."),
        ("help_text", "Le compilateur vérifie la sémantique."),
        ("prompt", "Human Mode submitted your form."),
        ("help_text", "La demande est envoyée."),
        ("help_text", "Nothing is sent until you confirm."),
        ("help_text", "Rien n'est envoyé avant votre confirmation."),
        ("prompt", "The transaction authority remains in the deterministic runtime."),
        ("help_text", "Checkout uses a supervised-session disclosure."),
    ],
)
def test_live_wording_rejects_jargon_and_false_action_claims(field: str, value: str) -> None:
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP))
    original = result.steps[0]
    item = {
        "source_node_ids": original.source_node_ids,
        "title": "Find your number",
        "prompt": "Enter the number printed on your card.",
        "help_text": "This view does not send anything.",
    }
    item[field] = value
    plan = {"mode": Mode.CLEARSTEP.value, "summary": "Clear wording.", "steps": [item]}
    with pytest.raises(PlainLanguageError):
        apply_live_wording(result.steps, plan, Mode.CLEARSTEP)


@pytest.mark.parametrize(
    "extra_location",
    ["plan", "step"],
)
def test_live_wording_rejects_unknown_fields(extra_location: str) -> None:
    result = compile_experience(CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP))
    item = {
        "source_node_ids": result.steps[0].source_node_ids,
        "title": "Find your number",
        "prompt": "Enter the number printed on your card.",
    }
    plan = {"mode": Mode.CLEARSTEP.value, "summary": "Clear wording.", "steps": [item]}
    if extra_location == "plan":
        plan["confidence"] = 0.9
    else:
        item["required"] = False
    with pytest.raises(PlainLanguageError):
        apply_live_wording(result.steps, plan, Mode.CLEARSTEP)


def test_picturepath_wording_rejects_long_sentences() -> None:
    result = compile_experience(CompileRequest(scenario_id="toy", mode=Mode.PICTUREPATH))
    plan = {
        "mode": Mode.PICTUREPATH.value,
        "summary": "Clear wording for this view.",
        "steps": [
            {
                "source_node_ids": result.steps[0].source_node_ids,
                "title": "Choose a toy kind",
                "prompt": "Choose the toy kind you like after checking the price, seller, delivery time, ad label, and Dad's spending limit today.",
            }
        ],
    }
    with pytest.raises(PlainLanguageError, match="sentence that is too long"):
        apply_live_wording(result.steps, plan, Mode.PICTUREPATH)


def test_compile_falls_back_when_model_wording_is_not_plain(monkeypatch: pytest.MonkeyPatch) -> None:
    unsafe_plan = {
        "mode": Mode.CLEARSTEP.value,
        "summary": "Clear wording.",
        "steps": [
            {
                "source_node_ids": ["info.card_number"],
                "title": "Semantic result",
                "prompt": "Human Mode submitted your form.",
            }
        ],
    }
    monkeypatch.setattr("human_mode.compiler.live_ai_enabled", lambda: True)
    monkeypatch.setattr("human_mode.compiler.compile_adaptation_plan", lambda *_args, **_kwargs: unsafe_plan)

    result = compile_experience(
        CompileRequest(scenario_id="transit", mode=Mode.CLEARSTEP, prefer_live_ai=True)
    )

    assert result.compiler == "gpt-5.6-fallback"
    assert result.graph.compiler == "fixture"
    assert result.steps[0].title == "Find your card number"
