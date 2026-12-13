from collections.abc import Callable
from typing import Any

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain.messages import HumanMessage
from langchain_core.language_models import BaseChatModel

from ingredia.schemas import DetectedIngredients, IngredientSource


class ExtractionError(Exception):
    """Ingredient extraction failed. Mapped to HTTP 502 by the API layer."""


class IngredientExtractor:
    """Runs one structured-output model call and tags every item with its source."""

    def __init__(self, invoke: Callable[[Any], dict[str, Any]], source: IngredientSource) -> None:
        self._invoke = invoke
        self._source = source

    def extract(self, content: str | list[str | dict[Any, Any]]) -> DetectedIngredients:
        try:
            result = self._invoke({"messages": [HumanMessage(content=content)]})
        except Exception as exc:
            raise ExtractionError("Ingredient extraction failed") from exc

        structured = result.get("structured_response")
        if not isinstance(structured, DetectedIngredients):
            raise ExtractionError("Model returned no structured ingredients")

        # Confidence is only meaningful for image detection; text items carry none.
        keep_confidence = self._source == "image"
        return DetectedIngredients(
            items=[
                item.model_copy(
                    update={
                        "source": self._source,
                        "confidence": item.confidence if keep_confidence else None,
                    }
                )
                for item in structured.items
            ]
        )


def build_extractor(
    model: BaseChatModel, system_prompt: str, source: IngredientSource
) -> IngredientExtractor:
    agent = create_agent(
        model=model,
        tools=[],
        system_prompt=system_prompt,
        response_format=ToolStrategy(DetectedIngredients),
    )

    def invoke(payload: Any) -> dict[str, Any]:
        result: dict[str, Any] = agent.invoke(payload)
        return result

    return IngredientExtractor(invoke, source)
