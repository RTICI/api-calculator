from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, load_version


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("operation", "expected"),
    [("add", 10), ("subtract", 6), ("multiply", 16), ("divide", 4), ("power", 64)],
)
def test_calculation_routes(client, operation, expected):
    operands = {"a": 8, "b": 2}
    response = client.post(f"/{operation}", json=operands)
    assert (response.status_code, response.json()) == (200, {"result": expected})

    response = client.post("/evaluate", json={"operation": operation, **operands})
    assert (response.status_code, response.json()) == (200, {"result": expected})


@pytest.mark.parametrize(
    ("operation", "operands", "message"),
    [
        ("divide", {"a": 4, "b": 0}, "Division by zero"),
        ("divide", {"a": 4, "b": -0.0}, "Division by zero"),
        ("power", {"a": -4, "b": 0.5}, "Invalid real power"),
        ("power", {"a": 0, "b": -2}, "Invalid real power"),
        ("power", {"a": 10, "b": 1000}, "Result must be finite"),
        ("multiply", {"a": 1e308, "b": 1e308}, "Result must be finite"),
    ],
)
def test_arithmetic_errors(client, operation, operands, message):
    response = client.post(f"/{operation}", json=operands)
    assert (response.status_code, response.json()) == (400, {"detail": message})


@pytest.mark.parametrize("payload", [{"a": "2", "b": 1}, {"a": True, "b": 1}, {"a": 2}])
def test_invalid_operands_return_422(client, payload):
    assert client.post("/add", json=payload).status_code == 422


def test_non_finite_input_returns_a_json_error(client):
    response = client.post(
        "/add",
        content='{"a": 1e309, "b": 2}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "finite_number"


@pytest.mark.parametrize("operation", ["modulo", "2 + 2"])
def test_evaluate_rejects_unlisted_operations(client, operation):
    response = client.post("/evaluate", json={"operation": operation, "a": 2, "b": 2})
    assert response.status_code == 422


def test_evaluate_rejects_extra_fields(client):
    response = client.post(
        "/evaluate",
        json={"operation": "add", "a": 2, "b": 2, "expression": "2 + 2"},
    )
    assert response.status_code == 422


def test_health_version_and_openapi(client):
    health = client.get("/health")
    assert (health.status_code, health.json()) == (200, {"status": "ok"})
    assert client.get("/docs").status_code == 200
    assert client.get("/version").json() == {"version": app.version}
    assert client.get("/openapi.json").json()["info"]["version"] == app.version


def test_version_file_and_environment(monkeypatch, tmp_path: Path):
    version_file = tmp_path / "VERSION"
    version_file.write_text("1.2.3\n", encoding="utf-8")
    monkeypatch.delenv("APP_VERSION", raising=False)
    assert load_version(version_file) == "1.2.3"
    monkeypatch.setenv("APP_VERSION", " 1.2.4 ")
    assert load_version(version_file) == "1.2.4"
