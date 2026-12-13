from typing import Any

import pytest

from ingredia.extraction import ExtractionError, IngredientExtractor
from ingredia.schemas import DetectedIngredients, IngredientItem


class _FakeInvoke:
    def __init__(self, result: dict[str, Any] | None = None, error: Exception | None = None):
        self._result = result
        self._error = error
        self.payloads: list[Any] = []

    def __call__(self, payload: Any) -> dict[str, Any]:
        self.payloads.append(payload)
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


def _structured(*items: IngredientItem) -> dict[str, Any]:
    return {"structured_response": DetectedIngredients(items=list(items))}


def test_text_items_are_tagged_text_and_lose_confidence() -> None:
    invoke = _FakeInvoke(_structured(IngredientItem(name="Rice", confidence=0.8, source="image")))
    result = IngredientExtractor(invoke, source="text").extract("rice")
    assert result.items[0].source == "text"
    assert result.items[0].confidence is None


def test_image_items_keep_confidence() -> None:
    invoke = _FakeInvoke(_structured(IngredientItem(name="egg", confidence=0.7, source="text")))
    result = IngredientExtractor(invoke, source="image").extract([])
    assert result.items[0].source == "image"
    assert result.items[0].confidence == 0.7


def test_content_is_wrapped_as_human_message() -> None:
    invoke = _FakeInvoke(_structured())
    IngredientExtractor(invoke, source="text").extract("chicken and rice")
    message = invoke.payloads[0]["messages"][0]
    assert message.content == "chicken and rice"


@pytest.mark.parametrize(
    "result",
    [{"messages": []}, {"structured_response": None}, {"structured_response": {"items": []}}],
)
def test_missing_or_wrong_structured_response_is_an_error(result: dict[str, Any]) -> None:
    with pytest.raises(ExtractionError):
        IngredientExtractor(_FakeInvoke(result), source="text").extract("x")


def test_model_exception_is_wrapped() -> None:
    invoke = _FakeInvoke(error=RuntimeError("provider down"))
    with pytest.raises(ExtractionError) as exc:
        IngredientExtractor(invoke, source="text").extract("x")
    assert isinstance(exc.value.__cause__, RuntimeError)
