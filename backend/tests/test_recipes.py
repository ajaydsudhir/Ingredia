import json

from langchain_core.messages import ToolMessage

from ingredia.agent.recipes import (
    Recipe,
    RecipeSource,
    RecipeSuggestions,
    apply_allergen_policy,
    apply_citation_policy,
    seen_search_results,
)


def _recipe(*sources: RecipeSource) -> Recipe:
    return Recipe(title="Soup", why_recommended="x", uses=["rice"], sources=list(sources))


def test_seen_results_map_url_to_title_from_web_search_only() -> None:
    messages = [
        ToolMessage(
            content=json.dumps([{"title": "Real", "url": "https://a.example", "snippet": ""}]),
            name="web_search",
            tool_call_id="1",
        ),
        ToolMessage(content="[]", name="other_tool", tool_call_id="2"),
        ToolMessage(content="not json", name="web_search", tool_call_id="3"),
    ]
    assert seen_search_results(messages) == {"https://a.example": "Real"}


def test_policy_keeps_seen_sources_and_replaces_model_title() -> None:
    suggestions = RecipeSuggestions(
        recipes=[_recipe(RecipeSource(title="made up", url="https://a.example"))]
    )
    result = apply_citation_policy(suggestions, {"https://a.example": "Real"})
    assert result.recipes[0].sources == [RecipeSource(title="Real", url="https://a.example")]
    assert result.recipes[0].unsourced is False


def test_policy_drops_unseen_sources_and_flags_recipe() -> None:
    suggestions = RecipeSuggestions(
        recipes=[_recipe(RecipeSource(title="x", url="https://evil.example"))]
    )
    result = apply_citation_policy(suggestions, {"https://a.example": "Real"})
    assert result.recipes[0].sources == []
    assert result.recipes[0].unsourced is True


def _named(title: str, uses: list[str], missing: list[str] | None = None) -> Recipe:
    return Recipe(title=title, why_recommended="x", uses=uses, missing=missing or [], sources=[])


def test_allergen_recipe_is_removed_from_title_uses_and_missing() -> None:
    suggestions = RecipeSuggestions(
        recipes=[
            _named("Peanut noodles", ["noodles"]),
            _named("Satay", ["chicken"], missing=["Peanut butter"]),
            _named("Plain rice", ["rice"]),
        ]
    )
    result = apply_allergen_policy(suggestions, ["peanut"])
    assert [r.title for r in result.recipes] == ["Plain rice"]
    assert result.allergy_note is not None


def test_recipes_ranked_by_fewest_missing_ingredients() -> None:
    suggestions = RecipeSuggestions(
        recipes=[
            _named("Two missing", ["rice"], missing=["a", "b"]),
            _named("None missing", ["rice"]),
            _named("One missing", ["rice"], missing=["a"]),
        ]
    )
    result = apply_allergen_policy(suggestions, [])
    assert [r.title for r in result.recipes] == ["None missing", "One missing", "Two missing"]
    assert result.allergy_note is None
