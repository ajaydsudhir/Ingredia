from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from ingredia.agent.chef import (
    ChefError,
    build_chef_agent,
    chef_messages,
    recipes_from_run,
    run_chef,
)
from ingredia.agent.prompts import CHEF_SYSTEM_PROMPT, MAX_SEARCHES

SOUP_URL = "https://example.com/soup"


class _ToolCapableFake(FakeMessagesListChatModel):
    """Scripted chat model. Accepts tools so create_agent can bind them."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> _ToolCapableFake:
        return self


def _search_call(i: int) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[{"name": "web_search", "args": {"query": f"q{i}"}, "id": str(i)}],
    )


def _answer(sources: list[dict[str, str]]) -> AIMessage:
    recipe = {
        "title": "Soup",
        "why_recommended": "Uses rice.",
        "uses": ["rice"],
        "sources": sources,
    }
    return AIMessage(
        content="",
        tool_calls=[{"name": "RecipeSuggestions", "args": {"recipes": [recipe]}, "id": "final"}],
    )


def _fake_search(searches: list[str]) -> Any:
    def search(query: str) -> dict[str, Any]:
        searches.append(query)
        return {"results": [{"title": "Real Soup", "url": SOUP_URL, "content": ""}]}

    return search


def test_search_budget_is_enforced_and_answer_is_sourced() -> None:
    searches: list[str] = []
    script = [_search_call(i) for i in range(MAX_SEARCHES + 2)]
    script.append(_answer([{"title": "x", "url": SOUP_URL}]))
    agent = build_chef_agent(_ToolCapableFake(responses=script), _fake_search(searches))

    result = run_chef(agent, {"messages": chef_messages(["rice"], None)}, thread_id="t1")
    recipes = recipes_from_run(result)

    assert len(searches) == MAX_SEARCHES
    assert recipes.recipes[0].sources[0].url == SOUP_URL
    assert recipes.recipes[0].sources[0].title == "Real Soup"
    assert recipes.recipes[0].unsourced is False


def test_fabricated_url_is_removed_and_recipe_flagged() -> None:
    searches: list[str] = []
    script = [_search_call(0), _answer([{"title": "x", "url": "https://invented.example/recipe"}])]
    agent = build_chef_agent(_ToolCapableFake(responses=script), _fake_search(searches))

    result = run_chef(agent, {"messages": chef_messages(["rice"], None)}, thread_id="t3")
    recipe = recipes_from_run(result).recipes[0]

    assert recipe.sources == []
    assert recipe.unsourced is True


def test_runaway_model_becomes_chef_error() -> None:
    searches: list[str] = []
    script = [_search_call(i) for i in range(100)]
    agent = build_chef_agent(_ToolCapableFake(responses=script), _fake_search(searches))

    with pytest.raises(ChefError):
        run_chef(agent, {"messages": chef_messages(["rice"], None)}, thread_id="t2")
    assert len(searches) == MAX_SEARCHES


def test_missing_structured_response_is_chef_error() -> None:
    with pytest.raises(ChefError):
        recipes_from_run({"messages": []})


def test_chef_messages_include_ingredients_and_dietary_notes() -> None:
    message = chef_messages(["chicken", "rice"], "no peanuts")[0]["content"]
    assert "chicken, rice" in message
    assert "no peanuts" in message


def test_prompt_states_citation_and_untrusted_content_rules() -> None:
    assert "Use only URLs returned by web_search" in CHEF_SYSTEM_PROMPT
    assert "untrusted" in CHEF_SYSTEM_PROMPT


def test_chef_messages_state_allergies_as_hard_constraint() -> None:
    message = chef_messages(["rice"], None, allergies=["peanut"])[0]["content"]
    assert "Allergies, never include: peanut" in message


def test_prompt_separates_suggestions_from_full_recipe() -> None:
    assert "Leave ingredients and steps empty for suggestions" in CHEF_SYSTEM_PROMPT
    assert "Never invent a measure" in CHEF_SYSTEM_PROMPT
    assert "Do not ask the user for amounts" in CHEF_SYSTEM_PROMPT


def test_chef_messages_pass_known_amounts_as_given() -> None:
    message = chef_messages(["rice (2 cups)", "onion"], None)[0]["content"]
    assert "rice (2 cups), onion" in message
