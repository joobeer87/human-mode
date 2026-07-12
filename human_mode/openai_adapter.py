from __future__ import annotations

import json
import os
from typing import Any

import httpx

from .models import ActionGraph, InteractionPassport, Mode


class OpenAIAdapterError(RuntimeError):
    pass


ADAPTATION_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["mode", "summary", "steps"],
    "properties": {
        "mode": {"type": "string", "enum": [m.value for m in Mode]},
        "summary": {"type": "string"},
        "steps": {"type": "array", "minItems": 1, "maxItems": 8, "items": {"type": "object", "additionalProperties": False, "required": ["source_node_ids", "title", "prompt"], "properties": {"source_node_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}}, "title": {"type": "string"}, "prompt": {"type": "string"}, "help_text": {"type": ["string", "null"]}}}},
    },
}


def live_ai_enabled() -> bool:
    return bool(os.getenv("OPENAI_API_KEY")) and os.getenv("HUMAN_MODE_LIVE_AI", "0") == "1"


def _extract_output_text(payload: dict[str, Any]) -> str:
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and isinstance(content.get("text"), str):
                return content["text"]
    raise OpenAIAdapterError("Responses API returned no output text.")


def compile_adaptation_plan(graph: ActionGraph, mode: Mode, passport: InteractionPassport, timeout_seconds: float = 60.0) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise OpenAIAdapterError("OPENAI_API_KEY is not configured.")
    system = (
        "You are the Human Mode adaptation compiler. Produce a concise UI wording plan from the ActionGraph. "
        "Preserve every required field, action, optional status, price, consequence, and authority boundary. "
        "Never invent values or browser actions. PicturePath may request but may not purchase. "
        "Use age-appropriate, non-infantilizing language and return only the strict schema."
    )
    body = {
        "model": os.getenv("HUMAN_MODE_MODEL", "gpt-5.6"),
        "reasoning": {"effort": os.getenv("HUMAN_MODE_REASONING", "high")},
        "input": [{"role": "system", "content": system}, {"role": "user", "content": json.dumps({"mode": mode.value, "passport": passport.model_dump(mode="json"), "action_graph": graph.model_dump(mode="json")}, ensure_ascii=False)}],
        "text": {"format": {"type": "json_schema", "name": "human_mode_adaptation_plan", "strict": True, "schema": ADAPTATION_PLAN_SCHEMA}},
    }
    try:
        response = httpx.post("https://api.openai.com/v1/responses", headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, json=body, timeout=timeout_seconds)
    except httpx.HTTPError as exc:
        raise OpenAIAdapterError(str(exc)) from exc
    if response.status_code >= 400:
        raise OpenAIAdapterError(f"OpenAI API error {response.status_code}: {response.text[:400]}")
    try:
        return json.loads(_extract_output_text(response.json()))
    except (json.JSONDecodeError, ValueError) as exc:
        raise OpenAIAdapterError("Structured output was invalid.") from exc
