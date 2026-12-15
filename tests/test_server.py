from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.server import create_app

CONTENT = Path(__file__).resolve().parents[1] / "content" / "sample"


@pytest.fixture
def open_client(tmp_path):
    return TestClient(create_app(content_dir=CONTENT, data_dir=tmp_path, password=""))


@pytest.fixture
def locked_client(tmp_path):
    return TestClient(create_app(content_dir=CONTENT, data_dir=tmp_path, password="correct horse battery"))


def test_open_mode_serves_content_with_simulators(open_client):
    assert open_client.get("/api/session").json() == {"passwordRequired": False, "authenticated": True}
    content = open_client.get("/api/content").json()
    assert {c["id"] for c in content["cards"]} >= {"lac-operon", "market-shock"}
    assert set(content["simulators"]) == {"lac", "market"}
    assert open_client.get("/content/simulators/lac.svg").status_code == 200


def test_security_headers(open_client):
    r = open_client.get("/")
    assert r.status_code == 200
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert "unsafe-inline" not in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"


def test_password_mode_requires_login(locked_client):
    assert locked_client.get("/api/content").status_code == 401
    assert locked_client.get("/content/simulators/lac.svg").status_code == 401
    assert locked_client.post("/api/login", json={"password": "wrong"}).status_code == 401
    assert locked_client.post("/api/login", json={"password": "correct horse battery"}).status_code == 200
    assert locked_client.get("/api/content").status_code == 200


def test_progress_revisions_detect_conflicts(open_client):
    assert open_client.put("/api/progress/sprint", json={"value": {"cards": {}}, "revision": 0}).json() == {"revision": 1}
    assert open_client.put("/api/progress/sprint", json={"value": {"cards": {"a": {}}}, "revision": 0}).status_code == 409
    assert open_client.put("/api/progress/sprint", json={"value": {"cards": {"a": {}}}, "revision": 1}).json() == {"revision": 2}
    assert open_client.get("/api/progress").json()["sprint"] == {"value": {"cards": {"a": {}}}, "revision": 2}


def test_rejects_bad_input_and_cross_origin_writes(open_client):
    assert open_client.put("/api/progress/sprint", json={"value": "x" * 200_000, "revision": 0}).status_code == 413
    assert open_client.post("/api/events", json={"type": "", "item": "a"}).status_code == 422
    assert open_client.post("/api/events", json={"type": "card-open", "item": "a"}).json() == {"saved": True}
    r = open_client.post("/api/events", json={"type": "card-open", "item": "a"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
