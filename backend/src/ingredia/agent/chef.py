from collections.abc import Sequence
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelRetryMiddleware, ToolCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models import BaseChatModel

from ingredia.agent.prompts import CHEF_SYSTEM_PROMPT, MAX_SEARCHES
from ingredia.agent.recipes import (
    RecipeSuggestions,
    apply_allergen_policy,
    apply_citation_policy,
    seen_search_results,
)
from ingredia.agent.tools import SearchFn, build_web_search_tool

# LangGraph's default. A search costs two graph steps (model call, tool run), and blocked
# calls cost steps too. This bounds a model that never stops calling tools.
RECURSION_LIMIT = 25


class ChefError(Exception):
    """The recipe agent failed or was stopped. Mapped to HTTP 502 by the API layer."""


def build_chef_agent(
    model: BaseChatModel,
    search: SearchFn,
    checkpointer: Any = None,
    retry_initial_delay: float = 1.0,
) -> Any:
    middleware: list[Any] = [
        ModelRetryMiddleware(max_retries=2, initial_delay=retry_initial_delay, on_failure="error"),
        ToolCallLimitMiddleware(run_limit=MAX_SEARCHES, exit_behavior="continue"),
    ]
    return create_agent(
        model=model,
        tools=[build_web_search_tool(search)],
        system_prompt=CHEF_SYSTEM_PROMPT,
        middleware=middleware,
        response_format=ToolStrategy(RecipeSuggestions),
        checkpointer=checkpointer,
    )


def chef_messages(
    ingredients: Sequence[str],
    dietary_notes: str | None,
    question: str = "What can I cook?",
    allergies: Sequence[str] = (),
) -> list[dict[str, str]]:
    lines = [f"I have these ingredients: {', '.join(ingredients)}."]
    if dietary_notes:
        lines.append(f"Dietary notes: {dietary_notes}")
    if allergies:
        lines.append(f"Allergies, never include: {', '.join(allergies)}")
    lines.append(question)
    return [{"role": "user", "content": "\n".join(lines)}]


def chef_config(thread_id: str) -> dict[str, Any]:
    return {"recursion_limit": RECURSION_LIMIT, "configurable": {"thread_id": thread_id}}


def run_chef(agent: Any, payload: dict[str, Any], thread_id: str) -> dict[str, Any]:
    try:
        result: dict[str, Any] = agent.invoke(payload, config=chef_config(thread_id))
    except Exception as exc:
        raise ChefError("Recipe agent failed") from exc
    return result


def recipes_from_run(result: dict[str, Any], allergies: Sequence[str] = ()) -> RecipeSuggestions:
    structured = result.get("structured_response")
    if not isinstance(structured, RecipeSuggestions):
        raise ChefError("Recipe agent returned no structured recipes")
    cited = apply_citation_policy(structured, seen_search_results(result["messages"]))
    return apply_allergen_policy(cited, list(allergies))
