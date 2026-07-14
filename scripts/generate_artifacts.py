from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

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
from human_mode.supported_profiles import SupportedProfileList, load_supported_profiles

SCHEMA_DIR = ROOT / "schemas"
SAMPLE_DIR = ROOT / "evidence" / "samples"
STATIC_MANIFEST_DIR = ROOT / "static" / "manifests"
SAMPLE_GENERATED_AT = "2026-07-12T12:00:00+00:00"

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


def json_bytes(data: object) -> bytes:
    """Return the canonical repository JSON representation as UTF-8 with LF endings."""
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def stable_id(prefix: str, seed: Any) -> str:
    canonical = json.dumps(seed, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{prefix}{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:16]}"


def render_artifacts() -> dict[Path, bytes]:
    """Render every generated artifact without reading or writing its destination."""
    schemas = {
        "action_graph.schema.json": ActionGraph.model_json_schema(),
        "interaction_passport.schema.json": InteractionPassport.model_json_schema(),
        "compiled_experience.schema.json": CompiledExperience.model_json_schema(),
        "action_receipt.schema.json": ActionReceipt.model_json_schema(),
        "human-mode.schema.json": MANIFEST_SCHEMA,
        "live_page_snapshot.schema.json": LivePageSnapshot.model_json_schema(),
        "live_compilation_result.schema.json": LiveCompileResult.model_json_schema(),
        "supported_site_profiles.schema.json": SupportedProfileList.model_json_schema(),
    }
    artifacts = {SCHEMA_DIR / name: json_bytes(schema) for name, schema in schemas.items()}

    for scenario in ("transit", "toy"):
        graph = get_graph(scenario)
        graph.generated_at = SAMPLE_GENERATED_AT
        artifacts[SAMPLE_DIR / f"{scenario}_action_graph.json"] = json_bytes(graph.model_dump(mode="json"))
        manifest = get_manifest(scenario)
        artifacts[STATIC_MANIFEST_DIR / f"{scenario}_human-mode.json"] = json_bytes(manifest)
        artifacts[SAMPLE_DIR / f"{scenario}_human-mode.json"] = json_bytes(manifest)
        for mode in Mode:
            request = CompileRequest(scenario_id=scenario, mode=mode)
            experience = compile_experience(
                request,
                generated_at=SAMPLE_GENERATED_AT,
                experience_id=stable_id("hmx-", request.model_dump(mode="json")),
            )
            artifacts[SAMPLE_DIR / f"{scenario}_{mode.value}_experience.json"] = json_bytes(
                experience.model_dump(mode="json")
            )

    live_fixture = ROOT / "tests" / "fixtures" / "live_page_snapshot.json"
    live_snapshot = LivePageSnapshot.model_validate(json.loads(live_fixture.read_text(encoding="utf-8")))
    live_request = LiveCompileRequest(
        page=live_snapshot,
        mode=Mode.CLEARSTEP,
        user_goal="Apply for a reduced-fee recreation pass",
        prefer_live_ai=False,
    )
    live_result = compile_live_page(
        live_request,
        generated_at=SAMPLE_GENERATED_AT,
        compilation_id=stable_id("hml-", live_request.model_dump(mode="json")),
    )
    artifacts[SAMPLE_DIR / "live_page_snapshot.json"] = json_bytes(live_snapshot.model_dump(mode="json"))
    artifacts[SAMPLE_DIR / "live_clearstep_compilation.json"] = json_bytes(live_result.model_dump(mode="json"))

    supported_profiles = SupportedProfileList(profiles=list(load_supported_profiles()))
    artifacts[SAMPLE_DIR / "supported_site_profiles.json"] = json_bytes(
        supported_profiles.model_dump(mode="json")
    )

    receipt_request = ReceiptRequest(
        scenario_id="toy",
        mode=Mode.PICTUREPATH,
        action_id="action.send_parent_request",
        outcome="parent_approved",
        values={"selected_product": "moon_rocket", "price": 24.99},
        disclosures=["selected product", "grown-up's rules"],
        source_node_ids=["action.send_parent_request"],
    )
    receipt = create_receipt(receipt_request, created_at=SAMPLE_GENERATED_AT)
    artifacts[SAMPLE_DIR / "sample_action_receipt.json"] = json_bytes(receipt.model_dump(mode="json"))
    return artifacts


def stale_artifacts(artifacts: dict[Path, bytes]) -> list[tuple[Path, str]]:
    stale: list[tuple[Path, str]] = []
    for path, expected in sorted(artifacts.items(), key=lambda item: str(item[0])):
        if not path.exists():
            stale.append((path, "MISSING"))
        elif path.read_bytes() != expected:
            stale.append((path, "STALE"))
    return stale


def write_changed_artifacts(artifacts: dict[Path, bytes]) -> list[Path]:
    changed: list[Path] = []
    for path, data in sorted(artifacts.items(), key=lambda item: str(item[0])):
        if path.exists() and path.read_bytes() == data:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        changed.append(path)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate checked-in Human Mode schemas and samples.")
    parser.add_argument("--check", action="store_true", help="Report stale artifacts without writing them.")
    args = parser.parse_args(argv)

    artifacts = render_artifacts()
    stale = stale_artifacts(artifacts)
    if args.check:
        for path, state in stale:
            print(f"{state}: {path.relative_to(ROOT)}")
        if stale:
            print(f"Artifact check failed: {len(stale)} file(s) need regeneration.")
            return 1
        print(f"Artifact check passed: {len(artifacts)} files are current.")
        return 0

    changed = write_changed_artifacts(artifacts)
    print(f"Generated {len(artifacts)} artifacts; updated {len(changed)} file(s) in {ROOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
