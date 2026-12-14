import json
from collections.abc import Sequence
from typing import Any

from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field


class RecipeSource(BaseModel):
    title: str
    url: str


class RecipeIngredient(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="Ingredient name.")
    measure: str = Field(
        default="",
        max_length=100,
        description="Amount as the source gives it, e.g. '2 cups'. Empty if the source gives none.",
    )


class Recipe(BaseModel):
    title: str = Field(min_length=1, max_length=200, description="Recipe name.")
    why_recommended: str = Field(
        max_length=500, description="One or two sentences on why this recipe fits."
    )
    uses: list[str] = Field(description="Ingredients the user already has that this recipe uses.")
    missing: list[str] = Field(
        default_factory=list, description="Ingredients the user must buy. Empty if none."
    )
    sources: list[RecipeSource] = Field(
        default_factory=list,
        description="Pages this recipe came from. Use only URLs returned by web_search.",
    )
    ingredients: list[RecipeIngredient] = Field(
        default_factory=list,
        description="Every ingredient with its measure. Only for a recipe the user chose.",
    )
    steps: list[str] = Field(
        default_factory=list,
        description="Numbered cooking steps. Only for a recipe the user chose.",
    )
    unsourced: bool = Field(
        default=False, description="Set by the server when no source URL could be verified."
    )


class RecipeSuggestions(BaseModel):
    recipes: list[Recipe] = Field(max_length=5, description="Up to five recipes, best first.")
    allergy_note: str | None = None


ALLERGY_NOTE = (
    "Allergy filter checks recipe names and ingredient names only. "
    "Read every product label yourself."
)


def seen_search_results(messages: Sequence[Any]) -> dict[str, str]:
    """Map each URL returned by web_search during this run to its title."""
    seen: dict[str, str] = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name != "web_search":
            continue
        try:
            items = json.loads(str(message.content))
        except json.JSONDecodeError:
            continue
        for item in items:
            seen.setdefault(str(item["url"]), str(item["title"]))
    return seen


def apply_citation_policy(
    suggestions: RecipeSuggestions, seen: dict[str, str]
) -> RecipeSuggestions:
    """Keep only sources the search actually returned. Take titles from search, not the model."""
    recipes: list[Recipe] = []
    for recipe in suggestions.recipes:
        sources = [
            RecipeSource(url=source.url, title=seen[source.url])
            for source in recipe.sources
            if source.url in seen
        ]
        recipes.append(recipe.model_copy(update={"sources": sources, "unsourced": not sources}))
    return RecipeSuggestions(recipes=recipes)


def _mentions(recipe: Recipe, terms: list[str]) -> bool:
    names = [ingredient.name for ingredient in recipe.ingredients]
    haystack = " ".join([recipe.title, *recipe.uses, *recipe.missing, *names]).lower()
    return any(term in haystack for term in terms)


def apply_allergen_policy(
    suggestions: RecipeSuggestions, allergies: list[str]
) -> RecipeSuggestions:
    """Remove recipes that mention an allergen, then rank by fewest missing ingredients."""
    if not allergies:
        ranked = sorted(suggestions.recipes, key=lambda r: len(r.missing))
        return RecipeSuggestions(recipes=ranked)
    safe = [r for r in suggestions.recipes if not _mentions(r, allergies)]
    ranked = sorted(safe, key=lambda r: len(r.missing))
    return RecipeSuggestions(recipes=ranked, allergy_note=ALLERGY_NOTE)
