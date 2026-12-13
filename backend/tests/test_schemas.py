import pytest
from pydantic import ValidationError

from ingredia.schemas import DetectedIngredients, IngredientItem


def test_name_is_lowercased_and_whitespace_collapsed() -> None:
    item = IngredientItem(name="  Chicken   Thigh ", source="text")
    assert item.name == "chicken thigh"


def test_blank_name_rejected() -> None:
    with pytest.raises(ValidationError):
        IngredientItem(name="   ", source="text")


def test_confidence_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        IngredientItem(name="rice", source="image", confidence=1.5)


def test_unknown_source_rejected() -> None:
    with pytest.raises(ValidationError):
        IngredientItem(name="rice", source="magic")


def test_detected_ingredients_dedupes_keeping_first() -> None:
    detected = DetectedIngredients(
        items=[
            IngredientItem(name="Rice", quantity="1 cup", source="text"),
            IngredientItem(name="rice", quantity="2 cups", source="text"),
            IngredientItem(name="onion", source="image", confidence=0.9),
        ]
    )
    assert [i.name for i in detected.items] == ["rice", "onion"]
    assert detected.items[0].quantity == "1 cup"
