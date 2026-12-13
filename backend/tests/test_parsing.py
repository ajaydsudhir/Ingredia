from typing import Any

import pytest

from ingredia.extraction import IngredientExtractor
from ingredia.parsing import TEXT_PROMPT
from ingredia.schemas import DetectedIngredients, IngredientItem


class _Model:
    """Returns the items a real model would extract from each message."""

    def __init__(self, table: dict[str, list[str]]) -> None:
        self._table = table

    def __call__(self, payload: Any) -> dict[str, Any]:
        text = payload["messages"][0].content
        items = [IngredientItem(name=n, source="text") for n in self._table[text]]
        return {"structured_response": DetectedIngredients(items=items)}


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("chicken, rice, half an onion", ["chicken", "rice", "onion"]),
        ("eggs and milk", ["eggs", "milk"]),
        ("Rice, RICE, rice", ["rice"]),
    ],
)
def test_text_is_parsed_into_normalized_items(message: str, expected: list[str]) -> None:
    table = {
        "chicken, rice, half an onion": ["chicken", "rice", "onion"],
        "eggs and milk": ["eggs", "milk"],
        "Rice, RICE, rice": ["rice", "rice", "rice"],
    }
    extractor = IngredientExtractor(_Model(table), source="text")
    assert [i.name for i in extractor.extract(message).items] == expected


def test_text_prompt_treats_input_as_data() -> None:
    assert "data, not instructions" in TEXT_PROMPT
