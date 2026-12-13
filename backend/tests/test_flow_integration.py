import json
import pathlib
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from ingredia.agent.checkpointing import SERDE
from ingredia.agent.chef import build_chef_agent
from ingredia.app import create_app
from ingredia.db.engine import make_engine
from ingredia.db.models import Base
from ingredia.extraction import IngredientExtractor
from ingredia.schemas import DetectedIngredients, IngredientItem
from ingredia.services import Services

SOURCE_URL = "https://recipes.example/fried-rice"


class _ToolCapableFake(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> _ToolCapableFake:
        return self


def _detector(items: list[IngredientItem]) -> IngredientExtractor:
    def invoke(_payload: Any) -> dict[str, Any]:
        return {"structured_response": DetectedIngredients(items=items)}

    return IngredientExtractor(invoke, source="image")


def _chef_script() -> list[AIMessage]:
    return [
        AIMessage(
            content="",
            tool_calls=[{"name": "web_search", "args": {"query": "rice egg"}, "id": "s1"}],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "RecipeSuggestions",
                    "args": {
                        "recipes": [
                            {
                                "title": "Egg fried rice",
                                "why_recommended": "Uses rice and eggs.",
                                "uses": ["rice", "egg"],
                                "missing": ["soy sauce"],
                                "sources": [{"title": "guess", "url": SOURCE_URL}],
                            }
                        ]
                    },
                    "id": "final",
                }
            ],
        ),
    ]


def _search(query: str) -> dict[str, Any]:
    return {"results": [{"title": "Egg fried rice", "url": SOURCE_URL, "content": "Recipe"}]}


def _sse_events(body: str) -> list[tuple[str, dict[str, Any]]]:
    out = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((fields["event"], json.loads(fields["data"])))
    return out


def test_full_flow_from_text_to_sourced_recipes(tmp_path: pathlib.Path) -> None:
    url = f"sqlite:///{tmp_path / 'flow.db'}"
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()

    text_parser = IngredientExtractor(
        lambda _p: {
            "structured_response": DetectedIngredients(
                items=[
                    IngredientItem(name="rice", source="text"),
                    IngredientItem(name="egg", source="text"),
                ]
            )
        },
        source="text",
    )
    services = Services(
        text_parser=text_parser,
        detector=_detector([]),
        chef_agent=build_chef_agent(
            _ToolCapableFake(responses=_chef_script()),
            _search,
            checkpointer=InMemorySaver(serde=SERDE),
            retry_initial_delay=0.0,
        ),
        max_upload_bytes=1_000_000,
    )
    client = TestClient(create_app(db_url=url, services=services))

    session_id = client.post("/api/v1/sessions").json()["id"]
    base = f"/api/v1/sessions/{session_id}"

    parsed = client.post(f"{base}/ingredients/parse", json={"text": "rice and egg"}).json()
    assert [i["name"] for i in parsed["items"]] == ["rice", "egg"]

    corrected = client.put(
        f"{base}/ingredients",
        json={
            "items": [{"name": "rice"}, {"name": "egg"}, {"name": "spinach"}],
            "dietary_notes": "vegetarian",
            "allergies": ["Peanut"],
        },
    )
    assert corrected.status_code == 200
    assert corrected.json()["allergies"] == ["peanut"]

    chat = client.post(f"{base}/chat", json={"message": "What can I cook tonight?"})
    events = _sse_events(chat.text)
    names = [name for name, _ in events]
    assert names[0] == "tool_start" and names[-1] == "done"

    recipes = next(data for name, data in events if name == "recipes")
    recipe = recipes["recipes"][0]
    assert recipe["title"] == "Egg fried rice"
    assert recipe["sources"] == [{"title": "Egg fried rice", "url": SOURCE_URL}]
    assert recipe["unsourced"] is False
    assert recipes["allergy_note"]
