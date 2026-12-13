import os
import pathlib
import uuid
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage

from ingredia.agent.checkpointing import make_checkpointer
from ingredia.agent.chef import build_chef_agent, chef_messages, run_chef


class _ToolCapableFake(FakeMessagesListChatModel):
    def bind_tools(self, tools: Any, **kwargs: Any) -> _ToolCapableFake:
        return self


def _answer(text: str) -> AIMessage:
    recipe = {"title": text, "why_recommended": "x", "uses": ["rice"], "sources": []}
    return AIMessage(
        content="",
        tool_calls=[{"name": "RecipeSuggestions", "args": {"recipes": [recipe]}, "id": text}],
    )


def _close(saver: Any) -> None:
    """Release the saver's connection (a sqlite3 connection, or a Postgres pool)."""
    conn = getattr(saver, "conn", None)
    if conn is not None:
        conn.close()


def _search(query: str) -> dict[str, Any]:
    return {"results": []}


def _human_texts(messages: list[Any]) -> list[str]:
    return [str(m.content) for m in messages if isinstance(m, HumanMessage)]


def _backend_urls(tmp_path: pathlib.Path) -> list[str]:
    urls = [f"sqlite:///{tmp_path / 'chat.db'}"]
    if os.environ.get("TEST_POSTGRES_URL"):
        urls.append(os.environ["TEST_POSTGRES_URL"])
    return urls


@pytest.mark.parametrize("backend", ["sqlite", "postgresql"])
def test_follow_up_sees_earlier_turn_after_restart(tmp_path: pathlib.Path, backend: str) -> None:
    urls = {u.split(":")[0].split("+")[0]: u for u in _backend_urls(tmp_path)}
    if backend not in urls:
        pytest.skip("set TEST_POSTGRES_URL to run the Postgres case")
    url = urls[backend]
    thread_id = f"restart-{uuid.uuid4()}"
    model = _ToolCapableFake(responses=[_answer("Fried rice"), _answer("Steps for fried rice")])

    first = make_checkpointer(url)
    run_chef(
        build_chef_agent(model, _search, checkpointer=first),
        {"messages": chef_messages(["rice"], None)},
        thread_id=thread_id,
    )

    # A fresh saver on the same file stands in for a restarted process.
    second = make_checkpointer(url)
    result = run_chef(
        build_chef_agent(model, _search, checkpointer=second),
        {"messages": [{"role": "user", "content": "Give me steps for the first one."}]},
        thread_id=thread_id,
    )
    _close(first)
    _close(second)

    human = _human_texts(result["messages"])
    assert len(human) == 2
    assert "rice" in human[0]


def test_unsupported_database_is_rejected() -> None:
    with pytest.raises(ValueError):
        make_checkpointer("mysql://user:pass@localhost/db")


@pytest.mark.skipif(not os.environ.get("TEST_POSTGRES_URL"), reason="set TEST_POSTGRES_URL to run")
def test_postgres_checkpointer_sets_up() -> None:
    saver = make_checkpointer(os.environ["TEST_POSTGRES_URL"])
    assert saver is not None
    _close(saver)
