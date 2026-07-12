from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from human_mode.compiler import compile_experience
from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LiveCompileResult, LivePageSnapshot
from human_mode.models import (
    ActionGraph,
    ActionReceipt,
    CompiledExperience,
    CompileRequest,
    InteractionPassport,
    Mode,
    ReceiptRequest,
)
from human_mode.receipts import create_receipt
from human_mode.scenarios import get_graph, get_manifest

SCHEMA_DIR = ROOT / "schemas"
SAMPLE_DIR = ROOT / "evidence" / "samples"
STATIC_MANIFEST_DIR = ROOT / "static" / "manifests"

MANIFEST_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://humanmode.dev/schema/v0.1/human-mode.schema.json",
    "title": "Human Mode website task manifest",
    "type": "object",
    "additionalProperties": False,
    "required": ["$schema", "site", "version", "tasks", "privacy"],
    "properties": {
        "$schema": {"type": "string"},
        "site": {"type": "string", "minLength": 1},
        "version": {"type": "string", "minLength": 1},
        "tasks": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "goal", "required_fields", "optional_fields", "consequential_actions", "estimated_steps", "help_contact", "field_explanations"],
                "properties": {
                    "id": {"type": "string"},
                    "goal": {"type": "string"},
                    "required_fields": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
                    "optional_fields": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
                    "consequential_actions": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
                    "blocked_actions": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
                    "estimated_steps": {"type": "integer", "minimum": 1},
                    "help_contact": {"type": "string"},
                    "field_explanations": {"type": "object", "additionalProperties": {"type": "string"}},
                },
            },
        },
        "authority": {
            "type": "object",
            "additionalProperties": {"type": "string"},
        },
        "privacy": {
            "type": "object",
            "additionalProperties": {"type": "boolean"},
        },
    },
}


def dump(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    schemas = {
        "action_graph.schema.json": ActionGraph.model_json_schema(),
        "interaction_passport.schema.json": InteractionPassport.model_json_schema(),
        "compiled_experience.schema.json": CompiledExperience.model_json_schema(),
        "action_receipt.schema.json": ActionReceipt.model_json_schema(),
        "human-mode.schema.json": MANIFEST_SCHEMA,
        "live_page_snapshot.schema.json": LivePageSnapshot.model_json_schema(),
        "live_compilation_result.schema.json": LiveCompileResult.model_json_schema(),
    }
    for name, schema in schemas.items():
        dump(SCHEMA_DIR / name, schema)

    for scenario in ("transit", "toy"):
        graph = get_graph(scenario)
        dump(SAMPLE_DIR / f"{scenario}_action_graph.json", graph.model_dump(mode="json"))
        manifest = get_manifest(scenario)
        dump(STATIC_MANIFEST_DIR / f"{scenario}_human-mode.json", manifest)
        dump(SAMPLE_DIR / f"{scenario}_human-mode.json", manifest)
        for mode in Mode:
            experience = compile_experience(CompileRequest(scenario_id=scenario, mode=mode))
            dump(SAMPLE_DIR / f"{scenario}_{mode.value}_experience.json", experience.model_dump(mode="json"))

    live_fixture = ROOT / "tests" / "fixtures" / "live_page_snapshot.json"
    live_snapshot = LivePageSnapshot.model_validate(json.loads(live_fixture.read_text(encoding="utf-8")))
    live_result = compile_live_page(
        LiveCompileRequest(
            page=live_snapshot,
            mode=Mode.CLEARSTEP,
            user_goal="Apply for a reduced-fee recreation pass",
            prefer_live_ai=False,
        )
    )
    dump(SAMPLE_DIR / "live_page_snapshot.json", live_snapshot.model_dump(mode="json"))
    dump(SAMPLE_DIR / "live_clearstep_compilation.json", live_result.model_dump(mode="json"))

    receipt = create_receipt(
        ReceiptRequest(
            scenario_id="toy",
            mode=Mode.PICTUREPATH,
            action_id="action.send_parent_request",
            outcome="request_sent",
            values={"selected_product": "moon_rocket", "price": 24.99},
            disclosures=["selected product", "supervised-session rules"],
            source_node_ids=["action.send_parent_request"],
        )
    )
    dump(SAMPLE_DIR / "sample_action_receipt.json", receipt.model_dump(mode="json"))
    print(f"Generated {len(schemas)} schemas and sample artifacts in {ROOT}")


if __name__ == "__main__":
    main()
