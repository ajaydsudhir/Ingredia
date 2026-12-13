import json
from typing import Any

import pytest

from ingredia.agent.tools import (
    MAX_RESULTS,
    MAX_SNIPPET_CHARS,
    build_web_search_tool,
    normalize_results,
)


def _raw(count: int, url_prefix: str = "https://example.com/") -> dict[str, Any]:
    return {
        "results": [
            {"title": f"Recipe {i}", "url": f"{url_prefix}{i}", "content": "x" * 1000}
            for i in range(count)
        ]
    }


def test_results_are_capped_and_snippets_bounded() -> None:
    results = normalize_results(_raw(12))
    assert len(results) == MAX_RESULTS
    assert all(len(r.snippet) == MAX_SNIPPET_CHARS for r in results)


def test_non_http_urls_are_dropped() -> None:
    raw = {
        "results": [
            {"title": "js", "url": "javascript:alert(1)", "content": ""},
            {"title": "file", "url": "file:///etc/passwd", "content": ""},
            {"title": "ok", "url": "https://example.com/a", "content": "soup"},
        ]
    }
    results = normalize_results(raw)
    assert [r.url for r in results] == ["https://example.com/a"]


@pytest.mark.parametrize("raw", [{}, {"results": None}, {"results": []}])
def test_empty_payloads_give_no_results(raw: dict[str, Any]) -> None:
    assert normalize_results(raw) == []


def test_tool_returns_normalized_results_for_query() -> None:
    queries: list[str] = []

    def fake_search(query: str) -> dict[str, Any]:
        queries.append(query)
        return _raw(2)

    tool = build_web_search_tool(fake_search)
    output = json.loads(tool.invoke({"query": "chicken rice recipe"}))

    assert queries == ["chicken rice recipe"]
    assert output[0]["url"] == "https://example.com/0"
    assert set(output[0]) == {"title", "url", "snippet"}


def test_tavily_adapter_passes_through_dict_and_rejects_other_payloads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from langchain_tavily import TavilySearch

    from ingredia.agent.tools import tavily_search_fn

    payload: dict[str, Any] = _raw(1)
    monkeypatch.setattr(TavilySearch, "invoke", lambda self, _input: payload)
    assert tavily_search_fn("tvly-test")("query")["results"][0]["url"] == "https://example.com/0"

    monkeypatch.setattr(TavilySearch, "invoke", lambda self, _input: "not a dict")
    with pytest.raises(TypeError):
        tavily_search_fn("tvly-test")("query")


def test_tavily_client_builds_without_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: the Tavily client used to read TAVILY_API_KEY from the process environment,
    # so a key that only lives in .env made the service fail to build.
    from ingredia.agent.tools import tavily_search_fn

    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert callable(tavily_search_fn("tvly-from-settings"))
