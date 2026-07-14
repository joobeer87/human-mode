from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import human_mode.live_service as live_service

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = json.loads((ROOT / "tests" / "fixtures" / "live_page_snapshot.json").read_text(encoding="utf-8"))
VERSIONS = {
    "api": "human-mode-extension-api/1",
    "adapter": "human-mode-live-adapter/0.4",
    "snapshot": "human-mode-live-page/0.4",
    "result": "human-mode-live-result/0.4",
}
VERSION_MISMATCH_MESSAGE = (
    "This Human Mode extension and local app need the same version. Update or restart both, then try again."
)

client = TestClient(live_service.app, base_url="http://127.0.0.1", raise_server_exceptions=False)


def compile_payload() -> dict[str, object]:
    return {
        "versions": dict(VERSIONS),
        "request": {
            "page": json.loads(json.dumps(SAMPLE)),
            "mode": "clearstep",
            "user_goal": "Review this page",
        },
    }


def test_runtime_exposes_only_four_versioned_read_only_routes() -> None:
    routes = {
        (route.path, method)
        for route in live_service.app.routes
        for method in route.methods or set()
    }
    assert routes == {
        ("/api/extension/v1/health", "GET"),
        ("/api/extension/v1/capabilities", "POST"),
        ("/api/extension/v1/profiles", "GET"),
        ("/api/extension/v1/compile", "POST"),
    }
    for path in (
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/guard",
        "/api/support/share",
        "/api/receipt",
        "/api/studio/transit",
        "/api/live/sample",
        "/api/scenarios",
        "/demo/transit",
    ):
        assert client.get(path).status_code == 404


def test_health_is_fixed_loopback_read_only_metadata() -> None:
    response = client.get("/api/extension/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "human-mode-extension",
        "api_version": "human-mode-extension-api/1",
        "transport": "loopback",
        "read_only": True,
    }


def test_matching_capabilities_are_explicitly_non_agentic() -> None:
    response = client.post("/api/extension/v1/capabilities", json={"versions": VERSIONS})
    assert response.status_code == 200
    payload = response.json()
    assert payload["compatible"] is True
    assert payload["versions"] == VERSIONS
    assert set(payload["supported_modes"]) == {"clearstep", "picturepath", "focus", "trust"}
    assert payload["capture"]["field_values"] is False
    assert set(payload["capture"]) == {
        "page_structure",
        "accessible_labels",
        "required_state",
        "choice_labels",
        "field_values",
        "cookies",
        "local_storage",
        "password_values",
        "query_parameters",
    }
    assert payload["authority"] == {
        "read_only": True,
        "click": False,
        "fill": False,
        "submit": False,
        "purchase": False,
        "delete": False,
        "sign": False,
        "navigate": False,
        "external_communication": False,
    }


@pytest.mark.parametrize("field", ["api", "adapter", "snapshot", "result"])
@pytest.mark.parametrize("path", ["capabilities", "compile"])
def test_every_contract_version_mismatch_has_one_fixed_safe_error(field: str, path: str) -> None:
    payload = compile_payload() if path == "compile" else {"versions": dict(VERSIONS)}
    payload["versions"][field] = "unsupported-private-canary-7d31"  # type: ignore[index]
    response = client.post(f"/api/extension/v1/{path}", json=payload)
    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "version_mismatch",
            "message": VERSION_MISMATCH_MESSAGE,
        }
    }
    assert "unsupported-private-canary-7d31" not in response.text


def test_supported_profiles_are_empty_and_versioned_until_hm059() -> None:
    response = client.get("/api/extension/v1/profiles")
    assert response.status_code == 200
    assert response.json() == {
        "schema_version": "human-mode-supported-profiles/1",
        "profiles": [],
    }


def test_compile_is_strict_deterministic_read_only_and_source_linked() -> None:
    response = client.post("/api/extension/v1/compile", json=compile_payload())
    assert response.status_code == 200
    payload = response.json()
    assert payload["versions"] == VERSIONS
    result = payload["result"]
    assert result["read_only"] is True
    assert result["compiler"] == "deterministic-live"
    assert result["verification"]["passed"] is True
    assert result["privacy"]["values_transmitted"] is False
    assert result["steps"]
    assert all(step["action_id"] is None for step in result["steps"])
    assert all(step["source_refs"] for step in result["steps"])


@pytest.mark.parametrize("forbidden", ["passport", "prefer_live_ai"])
def test_compile_contract_cannot_enable_demo_or_ai_features(forbidden: str) -> None:
    canary = "private-feature-canary-b442"
    payload = compile_payload()
    payload["request"][forbidden] = canary  # type: ignore[index]
    response = client.post("/api/extension/v1/compile", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert canary not in response.text
    assert forbidden not in response.text


def test_validation_failure_does_not_reflect_page_values_or_field_names() -> None:
    canary = "private-value-must-not-return-4f0c"
    payload = compile_payload()
    payload["request"]["page"]["elements"][0]["value"] = canary  # type: ignore[index]
    response = client.post("/api/extension/v1/compile", json=payload)
    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "invalid_request",
            "message": "Human Mode could not use this request.",
        }
    }
    assert canary not in response.text
    assert "value" not in response.text


def test_snapshot_schema_mismatch_uses_the_fixed_version_error() -> None:
    payload = compile_payload()
    payload["request"]["page"]["schema_version"] = "human-mode-live-page/private-canary"  # type: ignore[index]
    response = client.post("/api/extension/v1/compile", json=payload)
    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "version_mismatch",
        "message": VERSION_MISMATCH_MESSAGE,
    }
    assert "private-canary" not in response.text


def test_compile_rejection_does_not_reflect_internal_exception_text(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "private-compiler-canary-162d"

    def reject(_request: object) -> object:
        raise ValueError(canary)

    monkeypatch.setattr(live_service, "compile_live_page", reject)
    response = client.post("/api/extension/v1/compile", json=compile_payload())
    assert response.status_code == 422
    assert response.json()["error"] == {
        "code": "compile_rejected",
        "message": "Human Mode could not make a safe view of this page.",
    }
    assert canary not in response.text


def test_unexpected_failure_does_not_reflect_internal_exception_text(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "private-unexpected-canary-a21f"

    def fail(_request: object) -> object:
        raise RuntimeError(canary)

    monkeypatch.setattr(live_service, "compile_live_page", fail)
    response = client.post("/api/extension/v1/compile", json=compile_payload())
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Human Mode could not make this view.",
    }
    assert canary not in response.text
    strict_client = TestClient(live_service.app, base_url="http://127.0.0.1", raise_server_exceptions=True)
    strict_response = strict_client.post("/api/extension/v1/compile", json=compile_payload())
    assert strict_response.status_code == 500
    assert canary not in strict_response.text


@pytest.mark.parametrize("unsafe_result", ["failed_verification", "missing_step_read_only"])
def test_compile_response_gate_rejects_unsafe_result(
    monkeypatch: pytest.MonkeyPatch,
    unsafe_result: str,
) -> None:
    request = live_service.LiveCompileRequest(
        page=SAMPLE,
        mode="clearstep",
        user_goal="Review this page",
        prefer_live_ai=False,
    )
    result = live_service.compile_live_page(request)
    if unsafe_result == "failed_verification":
        result.verification.passed = False
    else:
        result.steps[0].metadata.pop("read_only")
    monkeypatch.setattr(live_service, "compile_live_page", lambda _request: result)

    response = client.post("/api/extension/v1/compile", json=compile_payload())
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Human Mode could not make this view.",
    }


def test_compile_response_is_bound_to_request_and_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    request = live_service.LiveCompileRequest(
        page=SAMPLE,
        mode="clearstep",
        user_goal="Review this page",
        prefer_live_ai=False,
    )
    real_compile = live_service.compile_live_page

    def wrong_mode(result: live_service.LiveCompileResult) -> None:
        result.mode = "trust"

    def wrong_source(result: live_service.LiveCompileResult) -> None:
        result.source_url = "https://other.example.test/task"

    def remote_compiler(result: live_service.LiveCompileResult) -> None:
        result.compiler = "gpt-5.6-live"

    def transmitted_values(result: live_service.LiveCompileResult) -> None:
        object.__setattr__(result.privacy, "values_transmitted", True)

    for mutate in (wrong_mode, wrong_source, remote_compiler, transmitted_values):
        result = real_compile(request)
        mutate(result)
        monkeypatch.setattr(live_service, "compile_live_page", lambda _request, current=result: current)
        response = client.post("/api/extension/v1/compile", json=compile_payload())
        assert response.status_code == 500
        assert response.json()["error"] == {
            "code": "internal_error",
            "message": "Human Mode could not make this view.",
        }


def test_compile_response_gate_exception_does_not_escape_or_log_input(monkeypatch: pytest.MonkeyPatch) -> None:
    canary = "private-result-gate-canary-c14b"

    class ExplodingResult:
        @property
        def read_only(self) -> bool:
            raise RuntimeError(canary)

    monkeypatch.setattr(live_service, "compile_live_page", lambda _request: ExplodingResult())
    strict_client = TestClient(live_service.app, base_url="http://127.0.0.1", raise_server_exceptions=True)
    response = strict_client.post("/api/extension/v1/compile", json=compile_payload())
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "Human Mode could not make this view.",
    }
    assert canary not in response.text


def test_malformed_and_overlong_input_has_one_bounded_safe_error() -> None:
    canary = "private-overlong-canary-" + ("x" * 600)
    payload = compile_payload()
    payload["request"]["user_goal"] = canary  # type: ignore[index]
    response = client.post("/api/extension/v1/compile", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert "private-overlong-canary" not in response.text
    assert '"loc"' not in response.text and '"input"' not in response.text and '"ctx"' not in response.text

    missing = client.post("/api/extension/v1/capabilities", json={})
    assert missing.status_code == 409
    assert missing.json()["error"] == {
        "code": "version_mismatch",
        "message": VERSION_MISMATCH_MESSAGE,
    }
    assert '"loc"' not in missing.text and '"input"' not in missing.text and '"ctx"' not in missing.text


def test_oversized_request_body_stops_before_json_validation() -> None:
    canary = "private-body-canary-5f3d"
    response = client.post(
        "/api/extension/v1/capabilities",
        content=json.dumps({"versions": VERSIONS, "padding": canary + ("x" * live_service.MAX_REQUEST_BYTES)}),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "invalid_request"
    assert canary not in response.text


def test_unknown_route_and_method_errors_do_not_reflect_request_data() -> None:
    canary = "private-route-canary-08cf"
    missing = client.get(f"/api/extension/v1/{canary}")
    assert missing.status_code == 404
    assert missing.json()["error"] == {
        "code": "route_not_found",
        "message": "This part of the local Human Mode app is not available.",
    }
    assert canary not in missing.text

    wrong_method = client.post(f"/api/extension/v1/health?input={canary}")
    assert wrong_method.status_code == 405
    assert wrong_method.json()["error"] == {
        "code": "method_not_allowed",
        "message": "This request is not available in the local Human Mode app.",
    }
    assert canary not in wrong_method.text


def test_non_loopback_host_is_rejected() -> None:
    remote_client = TestClient(live_service.app, base_url="http://example.com", raise_server_exceptions=False)
    response = remote_client.get("/api/extension/v1/health")
    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "non_loopback_host",
        "message": "Human Mode can only use the app running on this computer.",
    }


def test_cors_allows_extension_origin_and_rejects_web_origins() -> None:
    extension_origin = f"chrome-extension://{'a' * 32}"
    allowed = client.options(
        "/api/extension/v1/capabilities",
        headers={
            "origin": extension_origin,
            "access-control-request-method": "POST",
            "access-control-request-headers": "content-type",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == extension_origin

    rejected = client.options(
        "/api/extension/v1/capabilities",
        headers={
            "origin": "https://example.com",
            "access-control-request-method": "POST",
            "access-control-request-headers": "content-type",
        },
    )
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
