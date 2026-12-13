import pathlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base


@pytest.fixture
def client(tmp_path: pathlib.Path) -> TestClient:
    url = f"sqlite:///{tmp_path / 'api.db'}"
    engine: Engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    return TestClient(create_app(db_url=url))


def test_create_session_returns_201_with_id(client: TestClient) -> None:
    response = client.post("/api/v1/sessions")
    body = response.json()
    assert response.status_code == 201
    assert len(body["id"]) == 36
    assert body["created_at"]


def test_get_created_session(client: TestClient) -> None:
    created = client.post("/api/v1/sessions").json()
    response = client.get(f"/api/v1/sessions/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_missing_session_returns_404_with_error_schema(client: TestClient) -> None:
    response = client.get("/api/v1/sessions/does-not-exist")
    body = response.json()
    assert response.status_code == 404
    assert body["error"]["code"] == "http_404"
    assert body["error"]["message"] == "Session not found"
