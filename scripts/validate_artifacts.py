from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from human_mode.compiler import compile_experience
from human_mode.live_adapter import compile_live_page
from human_mode.live_models import LiveCompileRequest, LivePageSnapshot
from human_mode.models import CompileRequest, Mode
from human_mode.scenarios import get_manifest
from human_mode.supported_profiles import SupportedProfileList, load_supported_profiles


def load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_file(instance_path: Path, schema_path: Path) -> None:
    schema = load(schema_path)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(load(instance_path)), key=lambda error: list(error.absolute_path))
    if errors:
        details = "\n".join(f"- {list(error.absolute_path)}: {error.message}" for error in errors)
        raise AssertionError(f"{instance_path.name} failed {schema_path.name}:\n{details}")


def main() -> None:
    schema_dir = ROOT / "schemas"
    sample_dir = ROOT / "evidence" / "samples"
    validate_file(sample_dir / "transit_action_graph.json", schema_dir / "action_graph.schema.json")
    validate_file(sample_dir / "toy_action_graph.json", schema_dir / "action_graph.schema.json")
    validate_file(sample_dir / "sample_action_receipt.json", schema_dir / "action_receipt.schema.json")
    validate_file(sample_dir / "live_page_snapshot.json", schema_dir / "live_page_snapshot.schema.json")
    validate_file(sample_dir / "live_clearstep_compilation.json", schema_dir / "live_compilation_result.schema.json")
    validate_file(sample_dir / "supported_site_profiles.json", schema_dir / "supported_site_profiles.schema.json")
    live_snapshot = LivePageSnapshot.model_validate(load(sample_dir / "live_page_snapshot.json"))
    live_result = compile_live_page(LiveCompileRequest(page=live_snapshot, mode=Mode.CLEARSTEP))
    if not live_result.verification.passed or not live_result.read_only:
        raise AssertionError("Live-page compilation failed its read-only semantic contract")
    generated_profiles = SupportedProfileList.model_validate(
        load(sample_dir / "supported_site_profiles.json"),
        strict=True,
    )
    runtime_profiles = SupportedProfileList(profiles=list(load_supported_profiles()))
    if generated_profiles != runtime_profiles:
        raise AssertionError("Generated supported-site profiles differ from the runtime registry")

    for scenario in ("transit", "toy"):
        validate_file(sample_dir / f"{scenario}_human-mode.json", schema_dir / "human-mode.schema.json")
        for mode in Mode:
            validate_file(sample_dir / f"{scenario}_{mode.value}_experience.json", schema_dir / "compiled_experience.schema.json")
            result = compile_experience(CompileRequest(scenario_id=scenario, mode=mode))
            if not result.verification.passed:
                raise AssertionError(f"Semantic verifier failed: {scenario}/{mode.value}")
    print("PASS: 8 schemas, samples, 8 fixture routes, the read-only live compilation route, and supported-site profiles")


if __name__ == "__main__":
    main()
