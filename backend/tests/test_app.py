import pathlib

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from ingredia.app import create_app


class _Payload(BaseModel):
    count: int


def _app_with_probe() -> FastAPI:
    app = create_app()

    @app.post("/probe")
    async def probe(payload: _Payload) -> dict[str, int]:
        return {"count": payload.count}

    return app


def test_healthz_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_request_id_is_generated_and_echoed() -> None:
    client = TestClient(create_app())
    response = client.get("/healthz")
    assert response.headers["X-Request-ID"]


def test_request_id_from_client_is_preserved() -> None:
    client = TestClient(create_app())
    response = client.get("/healthz", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"


def test_unknown_route_uses_error_schema() -> None:
    client = TestClient(create_app())
    response = client.get("/missing", headers={"X-Request-ID": "req-1"})
    body = response.json()
    assert response.status_code == 404
    assert body["error"]["code"] == "http_404"
    assert body["error"]["request_id"] == "req-1"


def test_validation_error_uses_error_schema() -> None:
    client = TestClient(_app_with_probe())
    response = client.post("/probe", json={"count": "not-a-number"})
    body = response.json()
    assert response.status_code == 422
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"][0]["loc"] == ["body", "count"]


def test_readyz_ok_when_database_reachable(tmp_path: pathlib.Path) -> None:
    client = TestClient(create_app(db_url=f"sqlite:///{tmp_path / 'ok.db'}"))
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_503_when_database_unreachable(tmp_path: pathlib.Path) -> None:
    bad_url = f"sqlite:///{tmp_path / 'missing-dir' / 'x.db'}"
    client = TestClient(create_app(db_url=bad_url))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
