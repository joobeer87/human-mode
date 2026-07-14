from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .compiler import compile_experience
from .guard import create_scoped_share, evaluate_action
from .live_adapter import compile_live_page
from .live_models import LiveCompileRequest, LivePageSnapshot
from .models import CapabilityEnvelope, CompileRequest, GuardRequest, Mode, ReceiptRequest, SupportShareRequest
from .openai_adapter import live_ai_enabled
from .receipts import create_receipt
from .scenarios import FRICTION_DATA, SCENARIO_META, get_graph, get_manifest

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
EXTENSION_DIR = BASE_DIR / "browser_extension"
LIVE_SAMPLE_PATH = BASE_DIR / "tests" / "fixtures" / "live_page_snapshot.json"

app = FastAPI(
    title="Human Mode MVP",
    version="0.4.0",
    description="User-owned interaction runtime that compiles website tasks into verified human interfaces.",
)


def _redacted_live_validation_location(error: dict[str, Any]) -> list[str | int]:
    """Keep useful schema locations without reflecting unsupported field names."""
    location = list(error.get("loc", ()))
    if error.get("type") == "extra_forbidden" and location:
        location[-1] = "<unsupported-field>"
    return [part for part in location if isinstance(part, (str, int))] or ["body"]


@app.exception_handler(RequestValidationError)
async def redact_live_request_validation(request: Request, exc: RequestValidationError) -> Response:
    if request.url.path != "/api/live/compile":
        return await request_validation_exception_handler(request, exc)

    detail = [
        {
            "type": str(error.get("type", "validation_error")),
            "loc": _redacted_live_validation_location(error),
            "msg": "Input does not match the live-page contract.",
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(chrome-extension://[a-z]{32}|https?://(?:localhost|127\.0\.0\.1)(?::\d+)?)$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["content-type"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if EXTENSION_DIR.exists():
    app.mount("/extension", StaticFiles(directory=EXTENSION_DIR, html=True), name="extension")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/demo/transit", include_in_schema=False)
def transit_demo() -> FileResponse:
    return FileResponse(STATIC_DIR / "transit.html")


@app.get("/demo/toy", include_in_schema=False)
def toy_demo() -> FileResponse:
    return FileResponse(STATIC_DIR / "toy.html")


@app.get("/demo/live", include_in_schema=False)
def live_demo() -> FileResponse:
    return FileResponse(STATIC_DIR / "live_application.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "product": "Human Mode",
        "internal_codename": "MEAT Mode",
        "version": "0.4.0",
        "live_adapter": "read-only",
    }


@app.get("/api/capabilities", response_model=CapabilityEnvelope)
def capabilities() -> CapabilityEnvelope:
    return CapabilityEnvelope(
        live_ai_available=live_ai_enabled(),
        model=os.getenv("HUMAN_MODE_MODEL", "gpt-5.6"),
        compiler_mode="optional-live",
        supported_modes=list(Mode),
        scenarios=list(SCENARIO_META),
    )


@app.get("/api/live/capabilities")
def live_capabilities() -> dict[str, Any]:
    return {
        "version": "0.4.0",
        "capture": {
            "page_structure": True,
            "accessible_labels": True,
            "required_state": True,
            "choice_labels": True,
            "field_values": False,
            "cookies": False,
            "local_storage": False,
            "password_values": False,
            "query_parameters": False,
        },
        "authority": {
            "read_only": True,
            "click": False,
            "fill": False,
            "submit": False,
            "purchase": False,
            "external_communication": False,
        },
        "modes": [mode.value for mode in Mode],
        "optional_gpt56_wording": live_ai_enabled(),
        "model_authority": "wording only; semantic graph and action authority remain deterministic",
    }


@app.get("/api/live/sample")
def live_sample() -> JSONResponse:
    if not LIVE_SAMPLE_PATH.exists():
        raise HTTPException(status_code=503, detail="Live-page sample has not been generated.")
    return JSONResponse(json.loads(LIVE_SAMPLE_PATH.read_text(encoding="utf-8")))


@app.post("/api/live/compile")
def live_compile(request: LiveCompileRequest) -> JSONResponse:
    try:
        result = compile_live_page(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(result.model_dump(mode="json"))


@app.get("/api/scenarios")
def scenarios() -> dict[str, Any]:
    return {"scenarios": [{"id": key, **value} for key, value in SCENARIO_META.items()]}


@app.get("/api/graph/{scenario_id}")
def graph(scenario_id: str) -> JSONResponse:
    try:
        return JSONResponse(get_graph(scenario_id).model_dump(mode="json"))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/compile")
def compile_route(request: CompileRequest) -> JSONResponse:
    try:
        result = compile_experience(request)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(result.model_dump(mode="json"))


@app.post("/api/guard")
def guard(request: GuardRequest) -> JSONResponse:
    return JSONResponse(evaluate_action(request).model_dump(mode="json"))


@app.post("/api/support/share")
def support_share(request: SupportShareRequest) -> JSONResponse:
    return JSONResponse(create_scoped_share(request).model_dump(mode="json"))


@app.post("/api/receipt")
def receipt(request: ReceiptRequest) -> JSONResponse:
    return JSONResponse(create_receipt(request).model_dump(mode="json"))


@app.get("/api/studio/{scenario_id}")
def studio(scenario_id: str) -> dict[str, Any]:
    if scenario_id not in FRICTION_DATA:
        raise HTTPException(status_code=404, detail="Unknown scenario")
    return {
        "scenario": SCENARIO_META[scenario_id],
        "analytics": FRICTION_DATA[scenario_id],
        "manifest": get_manifest(scenario_id),
        "privacy": {
            "individual_profiles_shared_with_site": False,
            "medical_diagnosis_collected": False,
            "reporting": "consented aggregate friction events only",
        },
    }


@app.get("/.well-known/human-mode.json")
def manifest(scenario: str = Query(default="transit")) -> JSONResponse:
    try:
        return JSONResponse(get_manifest(scenario))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
