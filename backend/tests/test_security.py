import pathlib

import pytest
from fastapi.testclient import TestClient

from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base
from ingredia.extraction import IngredientExtractor
from ingredia.schemas import DetectedIngredients, IngredientItem
from ingredia.services import Services


def _fake_services() -> Services:
    def invoke(_payload: object) -> dict[str, object]:
        return {
            "structured_response": DetectedIngredients(
                items=[IngredientItem(name="rice", source="text")]
            )
        }

    extractor = IngredientExtractor(invoke, source="text")
    return Services(
        text_parser=extractor, detector=extractor, chef_agent=None, max_upload_bytes=1000
    )


@pytest.fixture
def db_url(tmp_path: pathlib.Path) -> str:
    url = f"sqlite:///{tmp_path / 'sec.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    return url


def test_security_headers_on_every_response(db_url: str) -> None:
    client = TestClient(create_app(db_url=db_url))
    response = client.get("/healthz")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]


def test_cors_allows_configured_origin_only(db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://ingredia.example")
    client = TestClient(create_app(db_url=db_url))

    allowed = client.options(
        "/api/v1/sessions",
        headers={
            "Origin": "https://ingredia.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "https://ingredia.example"

    blocked = client.options(
        "/api/v1/sessions",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_rate_limit_returns_429_after_bucket_is_used_up(db_url: str) -> None:
    client = TestClient(
        create_app(db_url=db_url, rate_limits={"parse": 2}, services=_fake_services())
    )
    session_id = client.post("/api/v1/sessions").json()["id"]
    url = f"/api/v1/sessions/{session_id}/ingredients/parse"

    statuses = [client.post(url, json={"text": "rice"}).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_missing_model_configuration_is_503_not_a_crash(
    db_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_settings() -> None:
        raise RuntimeError("OPENAI_API_KEY missing")

    monkeypatch.setattr("ingredia.api.ingredients.get_settings", no_settings)
    client = TestClient(create_app(db_url=db_url))
    session_id = client.post("/api/v1/sessions").json()["id"]

    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/parse", json={"text": "rice"}
    )

    assert response.status_code == 503
    assert response.json()["error"]["message"] == "Model services are not configured"


def test_metrics_count_requests_by_route_template(db_url: str) -> None:
    client = TestClient(create_app(db_url=db_url))
    session_id = client.post("/api/v1/sessions").json()["id"]
    client.get(f"/api/v1/sessions/{session_id}")

    body = client.get("/metrics").text

    assert "ingredia_http_requests_total" in body
    assert 'route="/api/v1/sessions/{session_id}"' in body
