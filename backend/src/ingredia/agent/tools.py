import json
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from langchain.tools import tool
from langchain_core.tools import BaseTool
from langchain_tavily import TavilySearch
from pydantic import BaseModel

MAX_RESULTS = 5
MAX_SNIPPET_CHARS = 400
MAX_TITLE_CHARS = 200

SearchFn = Callable[[str], dict[str, Any]]


class WebResult(BaseModel):
    title: str
    url: str
    snippet: str


def normalize_results(raw: dict[str, Any]) -> list[WebResult]:
    """Keep the first few http(s) results with bounded text. Drops anything without a usable URL."""
    results: list[WebResult] = []
    for item in raw.get("results") or []:
        url = str(item.get("url") or "")
        if urlparse(url).scheme not in ("http", "https"):
            continue
        results.append(
            WebResult(
                title=str(item.get("title") or url)[:MAX_TITLE_CHARS],
                url=url,
                snippet=str(item.get("content") or "")[:MAX_SNIPPET_CHARS],
            )
        )
        if len(results) == MAX_RESULTS:
            break
    return results


def build_web_search_tool(search: SearchFn) -> BaseTool:
    @tool
    def web_search(query: str) -> str:
        """Search the web for recipes. Returns a JSON list of title, url and snippet."""
        results = [result.model_dump() for result in normalize_results(search(query))]
        return json.dumps(results)

    return web_search


def search_payload(result: Any) -> dict[str, Any]:
    """Turn a Tavily tool result into a dict with a `results` list.

    With handle_tool_error on, Tavily returns its ToolException text as a plain string,
    for example "No search results found" after a site: filter. That is an empty search,
    not a failure, so the model gets no results and can try another query.
    """
    if isinstance(result, str):
        return {"results": []}
    if not isinstance(result, dict):
        raise TypeError("Tavily returned an unexpected payload")
    return result


def tavily_search_fn(api_key: str) -> SearchFn:
    """Real search backed by Tavily. The key is passed in, since the client ignores Settings."""
    client = TavilySearch(
        max_results=MAX_RESULTS, topic="general", search_depth="basic", tavily_api_key=api_key
    )

    def search(query: str) -> dict[str, Any]:
        return search_payload(client.invoke({"query": query}))

    return search
