from __future__ import annotations

import re
from typing import Any

from .models import Mode


class PlainLanguageError(ValueError):
    """Raised when model wording is unsafe or too technical to show."""


_PLAN_KEYS = {"mode", "summary", "steps"}
_REQUIRED_PLAN_KEYS = _PLAN_KEYS
_STEP_KEYS = {"source_node_ids", "title", "prompt", "help_text"}
_REQUIRED_STEP_KEYS = {"source_node_ids", "title", "prompt"}

_TECHNICAL_TERMS = (
    r"\baction\s*graph\b",
    r"\bsemantics?\b",
    r"\bsemantic(?:ally)?\b",
    r"\bcompiler\b",
    r"\bruntime\b",
    r"\bfixture\b",
    r"\bprovenance\b",
    r"\bauthority\b",
    r"\bdisclosures?\b",
    r"\btransactions?\b",
    r"\bcheckout\b",
    r"\bsupervised[- ]sessions?\b",
    r"\bsponsored placements?\b",
    r"\brecurring charges?\b",
    r"\bguardrails?\b",
    r"\bdeterministic(?:ally)?\b",
    r"\binferred candidate\b",
    r"\bsource nodes?\b",
    r"\bnode ids?\b",
    r"\bschemas?\b",
    r"\bpayloads?\b",
    r"\bs[ée]mantiques?\b",
    r"\bcompilateurs?\b",
    r"\bprovenances?\b",
    r"\bautorit[ée]s?\b",
    r"\bdivulgations?\b",
    r"\btransactions?\b",
    r"\bpassage [àa] la caisse\b",
    r"\bsessions? supervis[ée]es?\b",
    r"\bplacements? commandit[ée]s?\b",
    r"\bd[ée]terministes?\b",
    r"\bn[œo]uds? sources?\b",
    r"\bidentifiants? de n[œo]ud\b",
    r"\bsch[ée]mas?\b",
)

_FALSE_COMPLETION_CLAIMS = (
    r"\b(?:i|we|human mode)\s+(?:already\s+)?(?:clicked|filled|typed|submitted|sent|purchased|paid|deleted|signed|navigated|uploaded|downloaded)\b",
    r"\b(?:your|the|this|that|it|form|request|application|order|payment|purchase|checkout|file|choice)\s+(?:has|have|had|was|were|is|are)\s+(?:already\s+)?(?:been\s+)?(?:clicked|filled|typed|submitted|sent|purchased|paid|deleted|signed|selected|uploaded|downloaded)\b",
    r"\b(?:purchase|payment|checkout|submission|order|request)\s+(?:is\s+)?(?:complete|completed|confirmed|successful|done)\b",
    r"\b(?:demande|commande|achat|paiement)\s+(?:est\s+)?(?:envoy[ée]e?|soumis(?:e)?|termin[ée]e?|confirm[ée]e?|r[ée]ussi(?:e)?|effectu[ée]e?)\b",
    r"\b(?:nous|human mode)\s+(?:avons|a)\s+(?:d[ée]j[àa]\s+)?(?:cliqu[ée]|rempli|saisi|envoy[ée]|soumis|achet[ée]|pay[ée]|supprim[ée]|sign[ée]|t[ée]l[ée]vers[ée])\b",
    r"\b(?:le|la|votre|ce|cette)\s+(?:formulaire|fichier|choix|bouton)\s+(?:a|est)\s+(?:d[ée]j[àa]\s+)?(?:[ée]t[ée]\s+)?(?:cliqu[ée]e?|rempli(?:e)?|saisi(?:e)?|envoy[ée]e?|soumis(?:e)?|achet[ée]e?|pay[ée]e?|supprim[ée]e?|sign[ée]e?|t[ée]l[ée]vers[ée]e?)\b",
    r"\bnothing\s+(?:is|will be)\s+sent\s+until\b",
    r"\brien\s+(?:n['’]est|ne sera)\s+envoy[ée]\s+avant\b",
)

_WORD_RE = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|[\r\n]+")


def _unexpected_keys(value: dict[str, Any], allowed: set[str], field: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise PlainLanguageError(f"{field} has unsupported fields: {', '.join(unknown)}")


def _required_keys(value: dict[str, Any], required: set[str], field: str) -> None:
    missing = sorted(required - set(value))
    if missing:
        raise PlainLanguageError(f"{field} is missing fields: {', '.join(missing)}")


def _validate_text(value: Any, *, field: str, mode: Mode, max_characters: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlainLanguageError(f"{field} must be non-empty text.")
    cleaned = value.strip()
    if len(cleaned) > max_characters:
        raise PlainLanguageError(f"{field} is too long.")

    folded = cleaned.casefold()
    if any(re.search(pattern, folded, flags=re.UNICODE) for pattern in _TECHNICAL_TERMS):
        raise PlainLanguageError(f"{field} contains internal technical language.")
    if any(re.search(pattern, folded, flags=re.UNICODE) for pattern in _FALSE_COMPLETION_CLAIMS):
        raise PlainLanguageError(f"{field} claims an action was completed.")

    sentence_limit = 18 if mode == Mode.PICTUREPATH else 30
    if field.endswith("title"):
        sentence_limit = 10 if mode == Mode.PICTUREPATH else 14
    sentences = (part.strip() for part in _SENTENCE_SPLIT_RE.split(cleaned))
    if any(len(_WORD_RE.findall(sentence)) > sentence_limit for sentence in sentences if sentence):
        raise PlainLanguageError(f"{field} has a sentence that is too long.")
    return cleaned


def validate_adaptation_plan(plan: Any, mode: Mode) -> list[dict[str, Any]]:
    """Validate the complete model plan before any wording is applied."""
    if not isinstance(plan, dict):
        raise PlainLanguageError("The wording plan must be an object.")
    _unexpected_keys(plan, _PLAN_KEYS, "The wording plan")
    _required_keys(plan, _REQUIRED_PLAN_KEYS, "The wording plan")
    if plan["mode"] != mode.value:
        raise PlainLanguageError("The wording plan uses the wrong mode.")
    _validate_text(plan["summary"], field="summary", mode=mode, max_characters=500)

    proposed = plan["steps"]
    if not isinstance(proposed, list) or not 1 <= len(proposed) <= 8:
        raise PlainLanguageError("The wording plan must have between one and eight steps.")

    validated: list[dict[str, Any]] = []
    for index, item in enumerate(proposed):
        field = f"steps[{index}]"
        if not isinstance(item, dict):
            raise PlainLanguageError(f"{field} must be an object.")
        _unexpected_keys(item, _STEP_KEYS, field)
        _required_keys(item, _REQUIRED_STEP_KEYS, field)

        source_node_ids = item["source_node_ids"]
        if (
            not isinstance(source_node_ids, list)
            or not source_node_ids
            or any(not isinstance(node_id, str) or not node_id.strip() for node_id in source_node_ids)
            or len(source_node_ids) != len(set(source_node_ids))
        ):
            raise PlainLanguageError(f"{field}.source_node_ids must be unique, non-empty text values.")

        clean_item: dict[str, Any] = {
            "source_node_ids": list(source_node_ids),
            "title": _validate_text(item["title"], field=f"{field}.title", mode=mode, max_characters=140),
            "prompt": _validate_text(item["prompt"], field=f"{field}.prompt", mode=mode, max_characters=500),
        }
        help_text = item.get("help_text")
        if help_text is not None:
            clean_item["help_text"] = _validate_text(
                help_text,
                field=f"{field}.help_text",
                mode=mode,
                max_characters=300,
            )
        validated.append(clean_item)
    return validated
