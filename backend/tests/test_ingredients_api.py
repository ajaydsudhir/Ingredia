import io
import pathlib
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base
from ingredia.extraction import IngredientExtractor
from ingredia.schemas import DetectedIngredients, IngredientItem
from ingredia.services import Services

MAX_BYTES = 200_000


class _Invoke:
    def __init__(self, items: list[IngredientItem] | None = None, fail: bool = False) -> None:
        self._items = items or []
        self._fail = fail

    def __call__(self, payload: Any) -> dict[str, Any]:
        if self._fail:
            raise RuntimeError("provider down")
        return {"structured_response": DetectedIngredients(items=self._items)}


def _png(size: tuple[int, int] = (32, 32)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color=(0, 128, 0)).save(buffer, format="PNG")
    return buffer.getvalue()


def _client(
    tmp_path: pathlib.Path, text_fail: bool = False, image_fail: bool = False
) -> TestClient:
    url = f"sqlite:///{tmp_path / 'ing.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    services = Services(
        text_parser=IngredientExtractor(
            _Invoke([IngredientItem(name="chicken", source="text")], fail=text_fail),
            source="text",
        ),
        detector=IngredientExtractor(
            _Invoke([IngredientItem(name="milk", confidence=0.9, source="image")], fail=image_fail),
            source="image",
        ),
        chef_agent=None,
        max_upload_bytes=MAX_BYTES,
    )
    return TestClient(create_app(db_url=url, services=services))


@pytest.fixture
def client(tmp_path: pathlib.Path) -> TestClient:
    return _client(tmp_path)


@pytest.fixture
def session_id(client: TestClient) -> str:
    return str(client.post("/api/v1/sessions").json()["id"])


def test_parse_text_returns_items(client: TestClient, session_id: str) -> None:
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/parse", json={"text": "chicken"}
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["name"] == "chicken"
    assert response.json()["items"][0]["source"] == "text"


def test_parse_unknown_session_is_404(client: TestClient) -> None:
    response = client.post("/api/v1/sessions/nope/ingredients/parse", json={"text": "x"})
    assert response.status_code == 404


def test_parse_empty_text_is_422(client: TestClient, session_id: str) -> None:
    response = client.post(f"/api/v1/sessions/{session_id}/ingredients/parse", json={"text": ""})
    assert response.status_code == 422


def test_parse_model_failure_is_502(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, text_fail=True)
    session_id = client.post("/api/v1/sessions").json()["id"]
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/parse", json={"text": "chicken"}
    )
    assert response.status_code == 502


def test_detect_image_returns_items(client: TestClient, session_id: str) -> None:
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/detect",
        files={"file": ("fridge.png", _png(), "image/png")},
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["source"] == "image"


def test_detect_rejects_non_image_with_415(client: TestClient, session_id: str) -> None:
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/detect",
        files={"file": ("fridge.png", b"not an image", "image/png")},
    )
    assert response.status_code == 415


def test_detect_rejects_oversize_with_413(client: TestClient, session_id: str) -> None:
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/detect",
        files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * MAX_BYTES, "image/png")},
    )
    assert response.status_code == 413


def test_detect_model_failure_is_502(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, image_fail=True)
    session_id = client.post("/api/v1/sessions").json()["id"]
    response = client.post(
        f"/api/v1/sessions/{session_id}/ingredients/detect",
        files={"file": ("fridge.png", _png(), "image/png")},
    )
    assert response.status_code == 502
