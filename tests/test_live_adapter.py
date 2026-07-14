from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import human_mode.live_adapter as live_adapter_module
from human_mode.api import app

from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import Mode
from human_mode.plain_language import PlainLanguageError

FIXTURE = Path(__file__).parent / "fixtures" / "live_page_snapshot.json"
client = TestClient(app)
DRAFT_WARNING = "This is a draft based on the page. Check every step against the original website."


def sample() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def compile_sample(data: dict | None = None, mode: Mode = Mode.CLEARSTEP):
    return compile_live_page(
        LiveCompileRequest(
            page=LivePageSnapshot.model_validate(data or sample()),
            mode=mode,
            user_goal="Apply for a reduced-fee recreation pass",
        )
    )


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


def test_grouped_radio_compiles_as_one_required_source_linked_decision() -> None:
    result = compile_sample()
    grouped_steps = [step for step in result.steps if step.metadata.get("source_group_id") == "program"]

    assert len(grouped_steps) == 1
    step = grouped_steps[0]
    assert step.title == "Which program are you applying through?"
    assert step.input_type == "choice"
    assert step.required is True
    assert step.action_id is None
    assert step.metadata == {
        "source_selector": "#recreation-pass-form > fieldset",
        "source_kind": "decision",
        "source_value_state": "not-inspected",
        "read_only": True,
        "original_order": 4,
        "source_order": 4,
        "presentation_order": 4,
        "source_group_id": "program",
        "source_element_ids": ["programIncome", "programDisability"],
        "required_source_element_ids": ["programIncome"],
        "selection_mode": "one",
        "minimum_selections": 1,
    }
    assert [source.locator for source in step.source_refs] == [
        "#recreation-pass-form > fieldset",
        "#programIncome",
        "#programDisability",
    ]
    assert [choice.label for choice in step.choices] == [
        "Income-qualified access",
        "Disability support program",
    ]
    assert [choice.metadata["source_selector"] for choice in step.choices] == [
        "#programIncome",
        "#programDisability",
    ]
    assert [choice.metadata["source_required"] for choice in step.choices] == [True, False]
    assert all(choice.metadata["required"] is False for choice in step.choices)
    assert all(choice.metadata["read_only"] is True for choice in step.choices)
    assert len(result.steps) == len(sample()["elements"]) - 1
    assert result.graph.edges == []
    assert all(node.dependencies == [] for node in result.graph.nodes)
    assert not any("shows each choice separately" in warning for warning in result.warnings)


def test_grouped_checkbox_preserves_group_and_individual_required_state() -> None:
    data = sample()
    data["control_groups"].append(
        {
            "group_id": "updates",
            "kind": "checkbox",
            "label": "Which updates do you want?",
            "selector": "#update-options",
            "member_element_ids": ["consent", "newsletter"],
            "required": False,
        }
    )

    result = compile_sample(data)
    step = next(step for step in result.steps if step.metadata.get("source_group_id") == "updates")
    assert step.required is True
    assert step.metadata["selection_mode"] == "many"
    assert step.metadata["minimum_selections"] == 1
    assert step.metadata["required_source_element_ids"] == ["consent"]
    assert [choice.metadata["source_required"] for choice in step.choices] == [True, False]
    assert [choice.metadata["required"] for choice in step.choices] == [True, False]
    assert [choice.metadata["source_selector"] for choice in step.choices] == ["#consent", "#newsletter"]
    assert step.action_id is None


def test_required_checkbox_group_without_required_members_has_one_minimum_selection() -> None:
    data = sample()
    consent = next(element for element in data["elements"] if element["element_id"] == "consent")
    consent["required"] = False
    data["control_groups"].append(
        {
            "group_id": "updates",
            "kind": "checkbox",
            "label": "Choose at least one update",
            "selector": "#update-options",
            "member_element_ids": ["consent", "newsletter"],
            "required": True,
        }
    )

    result = compile_sample(data)
    step = next(step for step in result.steps if step.metadata.get("source_group_id") == "updates")
    assert step.required is True
    assert step.metadata["selection_mode"] == "many"
    assert step.metadata["minimum_selections"] == 1
    assert step.metadata["required_source_element_ids"] == []
    assert all(choice.metadata["source_required"] is False for choice in step.choices)
    assert all(choice.metadata["required"] is False for choice in step.choices)


def test_group_legend_disclosure_language_preserves_risk_and_consequence() -> None:
    data = sample()
    data["control_groups"][0]["label"] = "May we share your information?"

    result = compile_sample(data)
    step = next(step for step in result.steps if step.metadata.get("source_group_id") == "program")
    node = next(node for node in result.graph.nodes if node.id == step.source_node_ids[0])
    assert node.kind.value == "disclosure"
    assert step.metadata["source_kind"] == "disclosure"
    assert step.risk.value == "medium"
    assert step.consequence is not None
    assert "use or share information" in step.consequence
    assert step.action_id is None


def test_legacy_snapshot_without_groups_still_compiles_element_level_choices() -> None:
    data = sample()
    data.pop("control_groups")

    result = compile_sample(data)
    radio_steps = [
        step for step in result.steps if step.metadata.get("source_element_id") in {"programIncome", "programDisability"}
    ]
    assert len(radio_steps) == 2
    assert all("source_group_id" not in step.metadata for step in radio_steps)
    assert any("shows each choice separately" in warning for warning in result.warnings)
    assert all(step.action_id is None for step in radio_steps)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("duplicate_group_id", "Live control-group IDs must be unique"),
        ("duplicate_group_selector", "Live control-group selectors must be unique"),
        ("duplicate_element_selector", "Live element selectors must be unique"),
        ("group_member_selector_collision", "must differ from every captured element selector"),
        ("group_unrelated_selector_collision", "must differ from every captured element selector"),
        ("unknown_member", "must reference captured elements"),
        ("overlapping_member", "only one control group"),
        ("kind_mismatch", "must match the group kind"),
        ("disabled_member", "must be enabled"),
        ("radio_required_mismatch", "requires a required radio group"),
    ],
)
def test_live_snapshot_rejects_invalid_control_groups(change: str, message: str) -> None:
    data = sample()
    if change == "duplicate_group_id":
        data["control_groups"].append(
            {
                **deepcopy(data["control_groups"][0]),
                "member_element_ids": ["consent", "newsletter"],
                "kind": "checkbox",
            }
        )
    elif change == "duplicate_group_selector":
        data["control_groups"].append(
            {
                "group_id": "updates",
                "kind": "checkbox",
                "label": "Updates",
                "selector": data["control_groups"][0]["selector"],
                "member_element_ids": ["consent", "newsletter"],
                "required": False,
            }
        )
    elif change == "duplicate_element_selector":
        data["elements"][1]["selector"] = data["elements"][0]["selector"]
    elif change == "group_member_selector_collision":
        data["control_groups"][0]["selector"] = data["elements"][3]["selector"]
    elif change == "group_unrelated_selector_collision":
        data["control_groups"][0]["selector"] = data["elements"][2]["selector"]
    elif change == "unknown_member":
        data["control_groups"][0]["member_element_ids"][1] = "missingElement"
    elif change == "overlapping_member":
        data["control_groups"].append(
            {
                "group_id": "overlap",
                "kind": "radio",
                "label": "Overlapping group",
                "selector": "#overlap",
                "member_element_ids": ["programIncome", "programDisability"],
                "required": True,
            }
        )
    elif change == "kind_mismatch":
        data["control_groups"][0]["kind"] = "checkbox"
    elif change == "disabled_member":
        data["elements"][3]["disabled"] = True
    elif change == "radio_required_mismatch":
        data["control_groups"][0]["required"] = False

    with pytest.raises(ValidationError, match=message):
        LivePageSnapshot.model_validate(data)


def test_semantic_ids_stay_stable_across_capture_metadata_and_modes() -> None:
    first_data = sample()
    second_data = sample()
    second_data["page_id"] = "live-another-capture"
    second_data["captured_at"] = "2026-07-14T12:34:56+00:00"

    results = [
        compile_sample(first_data, Mode.CLEARSTEP),
        compile_sample(second_data, Mode.CLEARSTEP),
        *(compile_sample(second_data, mode) for mode in Mode),
    ]
    def identity_mappings(result) -> dict:
        node_mapping = {
            node.id: node.model_dump(mode="json", exclude={"id"})
            for node in result.graph.nodes
        }
        source_mapping = {
            source.id: {
                "owner_node_id": node.id,
                **source.model_dump(mode="json", exclude={"id"}),
            }
            for node in result.graph.nodes
            for source in node.source_refs
        }
        choice_mapping = {
            choice.id: {
                "owner_node_id": node.id,
                **choice.model_dump(mode="json", exclude={"id"}),
            }
            for node in result.graph.nodes
            for choice in node.choices
        }
        step_mapping = {
            step.id: {
                "source_node_ids": step.source_node_ids,
                "source_ref_ids": [source.id for source in step.source_refs],
                "choice_ids": [choice.id for choice in step.choices],
                "required": step.required,
                "consequence": step.consequence,
                "risk": step.risk.value,
                "action_id": step.action_id,
                "data_disclosed": step.data_disclosed,
                "source_metadata": {
                    key: value
                    for key, value in step.metadata.items()
                    if key != "presentation_order"
                },
            }
            for step in result.steps
        }
        return {
            "nodes": node_mapping,
            "sources": source_mapping,
            "choices": choice_mapping,
            "steps": step_mapping,
        }

    expected_graph_id = results[0].graph.id
    expected_scenario_id = results[0].graph.scenario_id
    expected_mappings = identity_mappings(results[0])

    for result in results[1:]:
        assert result.graph.id == expected_graph_id
        assert result.graph.scenario_id == expected_scenario_id
        assert identity_mappings(result) == expected_mappings


def test_wording_compiler_provenance_does_not_change_semantic_graph_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline = compile_sample()
    request = LiveCompileRequest(
        page=LivePageSnapshot.model_validate(sample()),
        mode=Mode.CLEARSTEP,
        user_goal="Apply for a reduced-fee recreation pass",
        prefer_live_ai=True,
    )
    monkeypatch.setattr(live_adapter_module, "live_ai_enabled", lambda: True)
    monkeypatch.setattr(live_adapter_module, "compile_adaptation_plan", lambda *_args, **_kwargs: {})
    monkeypatch.setattr(
        live_adapter_module,
        "apply_live_wording",
        lambda steps, _plan, _mode: steps,
    )

    successful_wording = compile_live_page(request)
    assert successful_wording.compiler == "gpt-5.6-live"
    assert successful_wording.graph.compiler == "gpt-5.6-live"
    assert successful_wording.graph.id == baseline.graph.id
    assert successful_wording.graph.scenario_id == baseline.graph.scenario_id

    def reject_wording(*_args, **_kwargs):
        raise PlainLanguageError("Rejected test wording")

    monkeypatch.setattr(live_adapter_module, "apply_live_wording", reject_wording)
    fallback_wording = compile_live_page(request)
    assert fallback_wording.compiler == "gpt-5.6-live-fallback"
    assert fallback_wording.graph.id == baseline.graph.id
    assert fallback_wording.graph.scenario_id == baseline.graph.scenario_id


def test_graph_fingerprint_changes_for_semantic_structure_changes() -> None:
    base_data = sample()
    base_id = compile_sample(base_data).graph.id

    required_flip = sample()
    required_flip["elements"][2]["required"] = True
    added_control = sample()
    added_control["elements"].append(
        {
            "element_id": "newField",
            "tag": "input",
            "role": None,
            "input_type": "text",
            "label": "New field",
            "accessible_name": "New field",
            "selector": "#newField",
            "required": False,
            "disabled": False,
            "options": [],
            "value_state": "not-inspected",
            "autocomplete": None,
        }
    )
    removed_control = sample()
    removed_control["elements"] = [
        element for element in removed_control["elements"] if element["element_id"] != "phone"
    ]
    changed_group = sample()
    changed_group.pop("control_groups")
    changed_member_order = sample()
    changed_member_order["control_groups"][0]["member_element_ids"].reverse()
    changed_value_state = sample()
    changed_value_state["elements"][2]["value_state"] = "present-not-transmitted"

    changed_ids = {
        compile_sample(required_flip).graph.id,
        compile_sample(added_control).graph.id,
        compile_sample(removed_control).graph.id,
        compile_sample(changed_group).graph.id,
        compile_sample(changed_member_order).graph.id,
        compile_sample(changed_value_state).graph.id,
    }
    assert base_id not in changed_ids
    assert len(changed_ids) == 6


def test_slug_collisions_and_reversed_dom_order_keep_source_node_ids_stable() -> None:
    forward = sample()
    forward["elements"][0].update({"element_id": "a_b", "selector": "#a_b"})
    forward["elements"][1].update({"element_id": "a-b", "selector": "#a-b"})
    reversed_data = deepcopy(forward)
    reversed_data["elements"].reverse()

    forward_result = compile_sample(forward)
    reversed_result = compile_sample(reversed_data)

    def nodes_by_primary_selector(result) -> dict[str, str]:
        return {
            node.source_refs[0].locator: node.id
            for node in result.graph.nodes
            if node.id != "goal.live"
        }

    def sources_by_locator(result) -> dict[str, str]:
        return {
            source.locator: source.id
            for node in result.graph.nodes
            for source in node.source_refs
        }

    forward_nodes = nodes_by_primary_selector(forward_result)
    reversed_nodes = nodes_by_primary_selector(reversed_result)
    assert forward_nodes["#a_b"] != forward_nodes["#a-b"]
    assert reversed_nodes == forward_nodes
    assert sources_by_locator(reversed_result) == sources_by_locator(forward_result)
    assert reversed_result.graph.id != forward_result.graph.id


def test_namespaced_source_ref_ids_resist_adversarial_raw_id_collisions() -> None:
    first_data = sample()
    first_data["elements"][0]["element_id"] = "page.goal"
    first_data["elements"][1]["element_id"] = "group.x"
    first_data["control_groups"][0]["group_id"] = "x"
    second_data = deepcopy(first_data)
    second_data["page_id"] = "live-source-id-recapture"
    second_data["captured_at"] = "2026-07-14T15:00:00+00:00"

    results = [compile_sample(first_data), *(compile_sample(second_data, mode) for mode in Mode)]

    def source_ids_by_locator(result) -> dict[str, str]:
        refs = [source for node in result.graph.nodes for source in node.source_refs]
        assert len({source.id for source in refs}) == len(refs)
        source_mapping = {source.locator: source.id for source in refs}
        for step in result.steps:
            for choice in step.choices:
                selector = choice.metadata.get("source_selector")
                source_ref_id = choice.metadata.get("source_ref_id")
                if selector and source_ref_id:
                    assert source_mapping[str(selector)] == source_ref_id
        return source_mapping

    expected = source_ids_by_locator(results[0])
    assert expected["h1"].startswith("source.goal.page-goal.")
    assert expected["#legalName"].startswith("source.element.page-goal.")
    assert expected["#recreation-pass-form > fieldset"].startswith("source.group.x.")
    assert expected["#email"].startswith("source.element.group-x.")
    assert len(
        {
            expected["h1"],
            expected["#legalName"],
            expected["#recreation-pass-form > fieldset"],
            expected["#email"],
        }
    ) == 4
    for result in results[1:]:
        assert source_ids_by_locator(result) == expected


def test_grouped_choice_ids_are_stable_and_unique_for_same_slug_member_ids() -> None:
    forward = sample()
    forward["elements"][3]["element_id"] = "choice_a"
    forward["elements"][4]["element_id"] = "choice-a"
    forward["control_groups"][0]["member_element_ids"] = ["choice_a", "choice-a"]
    reversed_choices = deepcopy(forward)
    reversed_choices["control_groups"][0]["member_element_ids"].reverse()

    first_result = compile_sample(forward)
    second_result = compile_sample(reversed_choices)

    def choice_ids_by_selector(result) -> dict[str, str]:
        step = next(step for step in result.steps if step.metadata.get("source_group_id") == "program")
        ids = [choice.id for choice in step.choices]
        assert len(ids) == len(set(ids)) == 2
        assert all(choice_id.startswith("program.choice.choice-a.") for choice_id in ids)
        assert all(len(choice_id.rsplit(".", 1)[1]) == 32 for choice_id in ids)
        return {
            str(choice.metadata["source_selector"]): choice.id
            for choice in step.choices
        }

    assert choice_ids_by_selector(second_result) == choice_ids_by_selector(first_result)


def test_grouped_choice_id_collision_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    data = sample()
    data["elements"][3]["element_id"] = "choice_a"
    data["elements"][4]["element_id"] = "choice-a"
    data["control_groups"][0]["member_element_ids"] = ["choice_a", "choice-a"]
    original_digest = live_adapter_module._canonical_digest

    def colliding_digest(value: object, *, length: int) -> str:
        if length == 32:
            return "0" * 32
        return original_digest(value, length=length)

    monkeypatch.setattr(live_adapter_module, "_canonical_digest", colliding_digest)
    with pytest.raises(ValueError, match="unique choice IDs"):
        compile_sample(data)


def test_graph_wide_choice_id_collision_with_legacy_choice_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = sample()
    data["elements"].append(
        {
            "element_id": "program.choice.programincome",
            "tag": "select",
            "role": None,
            "input_type": None,
            "label": "Legacy choice",
            "accessible_name": "Legacy choice",
            "selector": "#legacyChoice",
            "required": False,
            "disabled": False,
            "options": ["Legacy option"],
            "value_state": "not-inspected",
            "autocomplete": None,
        }
    )
    original_digest = live_adapter_module._canonical_digest

    def colliding_group_digest(value: object, *, length: int) -> str:
        if length == 32:
            return "choice.1"
        return original_digest(value, length=length)

    monkeypatch.setattr(live_adapter_module, "_canonical_digest", colliding_group_digest)
    with pytest.raises(ValueError, match="Live choice IDs must be unique"):
        compile_sample(data)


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
