from __future__ import annotations

from fastapi.testclient import TestClient

from human_mode.api import app

client = TestClient(app)


def test_health_and_capabilities() -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["internal_codename"] == "MEAT Mode"
    assert health.json()["version"] == "0.4.0"
    capabilities = client.get("/api/capabilities")
    assert capabilities.status_code == 200
    assert set(capabilities.json()["supported_modes"]) == {"clearstep", "picturepath", "focus", "trust"}


def test_compile_api_and_verification() -> None:
    response = client.post("/api/compile", json={"scenario_id": "toy", "mode": "picturepath", "passport": {}})
    assert response.status_code == 200
    payload = response.json()
    assert payload["verification"]["passed"] is True
    assert len(payload["steps"]) == 5


def test_manifest_route() -> None:
    response = client.get("/.well-known/human-mode.json?scenario=transit")
    assert response.status_code == 200
    assert response.json()["tasks"][0]["id"] == "renew_transit_discount"


def test_frontend_and_demo_pages() -> None:
    index = client.get("/")
    assert index.status_code == 200
    assert "Websites already change to fit different screens" in index.text
    assert "How would you like to use this page?" in index.text
    assert "MEAT MODE" not in index.text
    assert client.get("/demo/transit").status_code == 200
    assert client.get("/demo/toy").status_code == 200


def test_unknown_action_is_denied() -> None:
    response = client.post(
        "/api/guard",
        json={
            "scenario_id": "toy",
            "mode": "picturepath",
            "action_id": "action.not_declared",
            "review_complete": True,
            "user_acknowledged": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["allowed"] is False
