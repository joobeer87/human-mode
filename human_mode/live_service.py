from __future__ import annotations

from enum import Enum
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import Response

from .live_adapter import compile_live_page
from .live_models import LiveCompileRequest, LiveCompileResult, LivePageSnapshot
from .models import Mode, StrictModel
from .supported_profiles import (
    PROFILE_LIST_VERSION,
    ProfileRegistryError,
    SupportedProfileList,
    load_supported_profiles,
)

API_VERSION = "human-mode-extension-api/1"
ADAPTER_VERSION = "human-mode-live-adapter/0.4"
SNAPSHOT_VERSION = "human-mode-live-page/0.4"
RESULT_VERSION = "human-mode-live-result/0.4"
MAX_REQUEST_BYTES = 512 * 1024

VERSION_MISMATCH_MESSAGE = (
    "This Human Mode extension and local app need the same version. Update or restart both, then try again."
)


class LiveServiceErrorCode(str, Enum):
    VERSION_MISMATCH = "version_mismatch"
    INVALID_REQUEST = "invalid_request"
    COMPILE_REJECTED = "compile_rejected"
    ROUTE_NOT_FOUND = "route_not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    NON_LOOPBACK_HOST = "non_loopback_host"
    PROFILE_REGISTRY_INVALID = "profile_registry_invalid"
    INTERNAL_ERROR = "internal_error"


PUBLIC_ERROR_MESSAGES: dict[LiveServiceErrorCode, str] = {
    LiveServiceErrorCode.VERSION_MISMATCH: VERSION_MISMATCH_MESSAGE,
    LiveServiceErrorCode.INVALID_REQUEST: "Human Mode could not use this request.",
    LiveServiceErrorCode.COMPILE_REJECTED: "Human Mode could not make a safe view of this page.",
    LiveServiceErrorCode.ROUTE_NOT_FOUND: "This part of the local Human Mode app is not available.",
    LiveServiceErrorCode.METHOD_NOT_ALLOWED: "This request is not available in the local Human Mode app.",
    LiveServiceErrorCode.NON_LOOPBACK_HOST: "Human Mode can only use the app running on this computer.",
    LiveServiceErrorCode.PROFILE_REGISTRY_INVALID: (
        "Human Mode could not safely check this page against its saved test."
    ),
    LiveServiceErrorCode.INTERNAL_ERROR: "Human Mode could not make this view.",
}


class ContractVersions(StrictModel):
    api: str = Field(min_length=1, max_length=80)
    adapter: str = Field(min_length=1, max_length=80)
    snapshot: str = Field(min_length=1, max_length=80)
    result: str = Field(min_length=1, max_length=80)
    profiles: str = Field(min_length=1, max_length=80)


SUPPORTED_VERSIONS = ContractVersions(
    api=API_VERSION,
    adapter=ADAPTER_VERSION,
    snapshot=SNAPSHOT_VERSION,
    result=RESULT_VERSION,
    profiles=PROFILE_LIST_VERSION,
)


class HealthResponse(StrictModel):
    status: Literal["ok"] = "ok"
    service: Literal["human-mode-extension"] = "human-mode-extension"
    api_version: Literal["human-mode-extension-api/1"] = API_VERSION
    transport: Literal["loopback"] = "loopback"
    read_only: Literal[True] = True


class VersionNegotiationRequest(StrictModel):
    versions: ContractVersions


class CaptureCapabilities(StrictModel):
    page_structure: Literal[True] = True
    accessible_labels: Literal[True] = True
    required_state: Literal[True] = True
    choice_labels: Literal[True] = True
    field_values: Literal[False] = False
    cookies: Literal[False] = False
    local_storage: Literal[False] = False
    password_values: Literal[False] = False
    query_parameters: Literal[False] = False


class AuthorityCapabilities(StrictModel):
    read_only: Literal[True] = True
    click: Literal[False] = False
    fill: Literal[False] = False
    submit: Literal[False] = False
    purchase: Literal[False] = False
    delete: Literal[False] = False
    sign: Literal[False] = False
    navigate: Literal[False] = False
    external_communication: Literal[False] = False


class CapabilityResponse(StrictModel):
    compatible: Literal[True] = True
    versions: ContractVersions
    supported_modes: list[Mode]
    capture: CaptureCapabilities = Field(default_factory=CaptureCapabilities)
    authority: AuthorityCapabilities = Field(default_factory=AuthorityCapabilities)


class ExtensionCompileRequest(StrictModel):
    page: LivePageSnapshot
    mode: Mode = Mode.CLEARSTEP
    user_goal: str | None = Field(default=None, max_length=500)


class ExtensionCompileEnvelope(StrictModel):
    versions: ContractVersions
    request: ExtensionCompileRequest


class ExtensionCompileResponse(StrictModel):
    versions: ContractVersions
    result: LiveCompileResult


class LiveServiceError(StrictModel):
    code: LiveServiceErrorCode
    message: str


class LiveServiceErrorEnvelope(StrictModel):
    error: LiveServiceError


def _error_response(code: LiveServiceErrorCode, status_code: int) -> JSONResponse:
    payload = LiveServiceErrorEnvelope(
        error=LiveServiceError(code=code, message=PUBLIC_ERROR_MESSAGES[code])
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def _versions_match(versions: ContractVersions) -> bool:
    return versions == SUPPORTED_VERSIONS


def _has_version_validation_error(exc: RequestValidationError) -> bool:
    for error in exc.errors():
        location = tuple(error.get("loc", ()))
        if "versions" in location or location[-3:] == ("request", "page", "schema_version"):
            return True
    return False


app = FastAPI(
    title="Human Mode read-only extension service",
    version="1",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["accept", "content-type"],
)


@app.middleware("http")
async def enforce_loopback_and_request_size(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if request.url.hostname not in {"127.0.0.1", "localhost"}:
        return _error_response(LiveServiceErrorCode.NON_LOOPBACK_HOST, 400)
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_REQUEST_BYTES:
                return _error_response(LiveServiceErrorCode.INVALID_REQUEST, 413)
        except ValueError:
            return _error_response(LiveServiceErrorCode.INVALID_REQUEST, 400)
    try:
        return await call_next(request)
    except Exception:
        return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, 500)


@app.exception_handler(RequestValidationError)
async def redact_request_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
    if _has_version_validation_error(exc):
        return _error_response(LiveServiceErrorCode.VERSION_MISMATCH, 409)
    return _error_response(LiveServiceErrorCode.INVALID_REQUEST, 422)


@app.exception_handler(StarletteHTTPException)
async def redact_http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    if exc.status_code == 404:
        return _error_response(LiveServiceErrorCode.ROUTE_NOT_FOUND, 404)
    if exc.status_code == 405:
        return _error_response(LiveServiceErrorCode.METHOD_NOT_ALLOWED, 405)
    return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, exc.status_code)


@app.exception_handler(Exception)
async def redact_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
    return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, 500)


@app.get("/api/extension/v1/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.post("/api/extension/v1/capabilities", response_model=CapabilityResponse)
def capabilities(request: VersionNegotiationRequest) -> CapabilityResponse | JSONResponse:
    if not _versions_match(request.versions):
        return _error_response(LiveServiceErrorCode.VERSION_MISMATCH, 409)
    return CapabilityResponse(
        versions=SUPPORTED_VERSIONS,
        supported_modes=list(Mode),
    )


@app.get("/api/extension/v1/profiles", response_model=SupportedProfileList)
def profiles() -> SupportedProfileList | JSONResponse:
    try:
        return SupportedProfileList(profiles=list(load_supported_profiles()))
    except ProfileRegistryError:
        return _error_response(LiveServiceErrorCode.PROFILE_REGISTRY_INVALID, 500)


@app.post("/api/extension/v1/compile", response_model=ExtensionCompileResponse)
def compile_page(request: ExtensionCompileEnvelope) -> ExtensionCompileResponse | JSONResponse:
    if not _versions_match(request.versions):
        return _error_response(LiveServiceErrorCode.VERSION_MISMATCH, 409)
    try:
        result = compile_live_page(
            LiveCompileRequest(
                page=request.request.page,
                mode=request.request.mode,
                user_goal=request.request.user_goal,
                prefer_live_ai=False,
            )
        )
    except ValueError:
        return _error_response(LiveServiceErrorCode.COMPILE_REJECTED, 422)
    except Exception:
        return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, 500)
    try:
        if (
            not result.read_only
            or not result.verification.passed
            or result.mode != request.request.mode
            or result.source_url != request.request.page.url
            or result.privacy.values_transmitted is not False
            or result.compiler != "deterministic-live"
            or not result.steps
            or any(step.action_id is not None or step.metadata.get("read_only") is not True for step in result.steps)
        ):
            return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, 500)
        return ExtensionCompileResponse(versions=SUPPORTED_VERSIONS, result=result)
    except Exception:
        return _error_response(LiveServiceErrorCode.INTERNAL_ERROR, 500)
