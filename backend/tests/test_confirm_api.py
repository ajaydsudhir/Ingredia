import pathlib

import pytest
from fastapi.testclient import TestClient

from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base


@pytest.fixture
def client(tmp_path: pathlib.Path) -> TestClient:
    url = f"sqlite:///{tmp_path / 'confirm.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    return TestClient(create_app(db_url=url))


@pytest.fixture
def session_id(client: TestClient) -> str:
    return str(client.post("/api/v1/sessions").json()["id"])


def _url(session_id: str) -> str:
    return f"/api/v1/sessions/{session_id}/ingredients"


def test_confirm_round_trip(client: TestClient, session_id: str) -> None:
    body = {
        "items": [{"name": " Chicken ", "quantity": "2 thighs"}, {"name": "rice"}],
        "dietary_notes": "no peanuts",
    }
    put = client.put(_url(session_id), json=body)
    assert put.status_code == 200
    assert put.json()["dietary_notes"] == "no peanuts"
    assert [i["name"] for i in put.json()["items"]["items"]] == ["chicken", "rice"]
    assert {i["source"] for i in put.json()["items"]["items"]} == {"user_edit"}

    got = client.get(_url(session_id))
    assert got.json() == put.json()


def test_confirm_replaces_previous_list(client: TestClient, session_id: str) -> None:
    client.put(_url(session_id), json={"items": [{"name": "milk"}]})
    client.put(_url(session_id), json={"items": [{"name": "eggs"}]})
    names = [i["name"] for i in client.get(_url(session_id)).json()["items"]["items"]]
    assert names == ["eggs"]


def test_empty_list_is_rejected(client: TestClient, session_id: str) -> None:
    response = client.put(_url(session_id), json={"items": []})
    assert response.status_code == 422


def test_duplicates_are_collapsed(client: TestClient, session_id: str) -> None:
    response = client.put(_url(session_id), json={"items": [{"name": "Rice"}, {"name": "rice"}]})
    assert [i["name"] for i in response.json()["items"]["items"]] == ["rice"]


def test_unknown_session_is_404(client: TestClient) -> None:
    assert client.put(_url("nope"), json={"items": [{"name": "rice"}]}).status_code == 404
    assert client.get(_url("nope")).status_code == 404


def test_allergies_are_normalized_and_round_trip(client: TestClient, session_id: str) -> None:
    body = {"items": [{"name": "rice"}], "allergies": [" Peanut ", "peanut", "Shellfish"]}
    put = client.put(_url(session_id), json=body)
    assert put.json()["allergies"] == ["peanut", "shellfish"]
    assert client.get(_url(session_id)).json()["allergies"] == ["peanut", "shellfish"]
