import asyncio
import json
import pathlib
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from ingredia.agent.checkpointing import SERDE
from ingredia.agent.chef import build_chef_agent
from ingredia.api.chat import _event_stream
from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base
from ingredia.extraction import IngredientExtractor
from ingredia.schemas import DetectedIngredients
from ingredia.services import Services


class _ToolCapableFake(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> _ToolCapableFake:
        return self


class _BrokenModel(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> _BrokenModel:
        return self

    def _generate(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("provider down")


def _search_then_answer() -> list[AIMessage]:
    return [
        AIMessage(
            content="",
            tool_calls=[{"name": "web_search", "args": {"query": "rice"}, "id": "1"}],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "RecipeSuggestions",
                    "args": {
                        "recipes": [
                            {
                                "title": "Fried rice",
                                "why_recommended": "Uses rice.",
                                "uses": ["rice"],
                                "sources": [{"title": "x", "url": "https://a.example/r"}],
                            }
                        ]
                    },
                    "id": "2",
                }
            ],
        ),
    ]


def _search(query: str) -> dict[str, Any]:
    return {"results": [{"title": "Real", "url": "https://a.example/r", "content": "c"}]}


def _services(chef_model: FakeMessagesListChatModel) -> Services:
    extractor = IngredientExtractor(
        lambda _p: {"structured_response": DetectedIngredients(items=[])}, "text"
    )
    return Services(
        text_parser=extractor,
        detector=extractor,
        chef_agent=build_chef_agent(
            chef_model, _search, checkpointer=InMemorySaver(serde=SERDE), retry_initial_delay=0.0
        ),
        max_upload_bytes=1000,
    )


def _client(tmp_path: pathlib.Path, model: FakeMessagesListChatModel) -> TestClient:
    url = f"sqlite:///{tmp_path / 'chat.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    return TestClient(create_app(db_url=url, services=_services(model)))


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def _confirmed_session(client: TestClient) -> str:
    session_id = str(client.post("/api/v1/sessions").json()["id"])
    client.put(
        f"/api/v1/sessions/{session_id}/ingredients",
        json={"items": [{"name": "rice"}], "dietary_notes": None},
    )
    return session_id


def test_chat_streams_search_recipes_and_done(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, _ToolCapableFake(responses=_search_then_answer()))
    session_id = _confirmed_session(client)

    response = client.post(
        f"/api/v1/sessions/{session_id}/chat", json={"message": "What can I cook?"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    names = [name for name, _ in _parse_sse(response.text)]
    assert names.index("tool_start") < names.index("tool_end") < names.index("recipes")
    assert names[-1] == "done"
    recipes = next(data for name, data in _parse_sse(response.text) if name == "recipes")
    assert recipes["recipes"][0]["title"] == "Fried rice"
    assert recipes["recipes"][0]["sources"][0]["title"] == "Real"
    start = next(data for name, data in _parse_sse(response.text) if name == "tool_start")
    assert start == {"query": "rice"}


def test_chat_requires_confirmed_ingredients(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, _ToolCapableFake(responses=[]))
    session_id = str(client.post("/api/v1/sessions").json()["id"])
    response = client.post(f"/api/v1/sessions/{session_id}/chat", json={"message": "hi"})
    assert response.status_code == 409


def test_chat_unknown_session_is_404(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, _ToolCapableFake(responses=[]))
    assert client.post("/api/v1/sessions/nope/chat", json={"message": "hi"}).status_code == 404


def test_model_failure_is_sent_as_error_event(tmp_path: pathlib.Path) -> None:
    client = _client(tmp_path, _BrokenModel(responses=[]))
    session_id = _confirmed_session(client)
    response = client.post(f"/api/v1/sessions/{session_id}/chat", json={"message": "hi"})
    names = [name for name, _ in _parse_sse(response.text)]
    assert names == ["error"]


class _DisconnectAfterFirstChunk:
    def __init__(self) -> None:
        self._checks = 0

    async def is_disconnected(self) -> bool:
        self._checks += 1
        return self._checks > 1


class _RecordingAgent:
    def __init__(self) -> None:
        self.started = False
        self.closed = False

    def stream(self, *args: Any, **kwargs: Any) -> Any:
        self.started = True
        try:
            yield {"type": "messages", "data": (AIMessage(content="hi"), {})}
            yield {"type": "messages", "data": (AIMessage(content="more"), {})}
        finally:
            self.closed = True


def test_disconnect_mid_run_stops_the_agent() -> None:
    agent = _RecordingAgent()
    services = Services(
        text_parser=None,  # type: ignore[arg-type]
        detector=None,  # type: ignore[arg-type]
        chef_agent=agent,
        max_upload_bytes=1,
    )

    async def collect() -> list[str]:
        return [
            event
            async for event in _event_stream(
                _DisconnectAfterFirstChunk(),  # type: ignore[arg-type]
                services,
                {"messages": []},
                "t",
            )
        ]

    events = asyncio.run(collect())
    assert events == ['event: token\ndata: {"text": "hi"}\n\n']
    assert agent.started is True
    assert agent.closed is True


def test_allergy_filter_applies_on_the_chat_route(tmp_path: pathlib.Path) -> None:
    script = _search_then_answer()
    answer = script[-1]
    tool_call = answer.tool_calls[0]
    tool_call["args"]["recipes"][0]["title"] = "Peanut fried rice"
    tool_call["args"]["recipes"][0]["uses"] = ["rice", "peanut"]
    client = _client(tmp_path, _ToolCapableFake(responses=script))
    session_id = str(client.post("/api/v1/sessions").json()["id"])
    client.put(
        f"/api/v1/sessions/{session_id}/ingredients",
        json={"items": [{"name": "rice"}], "allergies": ["peanut"]},
    )

    response = client.post(f"/api/v1/sessions/{session_id}/chat", json={"message": "hi"})

    recipes = next(data for name, data in _parse_sse(response.text) if name == "recipes")
    assert recipes["recipes"] == []
    assert recipes["allergy_note"]


def test_chat_turn_is_logged_with_search_count(
    tmp_path: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    client = _client(tmp_path, _ToolCapableFake(responses=_search_then_answer()))
    session_id = _confirmed_session(client)

    with caplog.at_level("INFO", logger="ingredia.api.chat"):
        client.post(f"/api/v1/sessions/{session_id}/chat", json={"message": "What can I cook?"})

    fields = [getattr(r, "ingredia", {}) for r in caplog.records]
    turns = [f for f in fields if f.get("event") == "chat_turn"]
    assert len(turns) == 1
    assert turns[0]["searches"] == 1
    assert turns[0]["recipes"] == 1
    assert turns[0]["latency_ms"] >= 0
