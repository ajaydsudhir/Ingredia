import base64
from typing import Any

from langchain.messages import HumanMessage

from ingredia.extraction import IngredientExtractor
from ingredia.schemas import DetectedIngredients, IngredientItem
from ingredia.vision.detector import detect_ingredients
from ingredia.vision.images import PreparedImage

IMAGE = PreparedImage(mime_type="image/jpeg", data=b"\xff\xd8\xff fake")


class _RecordingInvoke:
    def __init__(self, items: list[IngredientItem]) -> None:
        self._items = items
        self.payloads: list[Any] = []

    def __call__(self, payload: Any) -> dict[str, Any]:
        self.payloads.append(payload)
        return {"structured_response": DetectedIngredients(items=self._items)}


def test_sends_image_block_and_returns_image_items() -> None:
    invoke = _RecordingInvoke([IngredientItem(name="Eggs", confidence=0.9, source="text")])
    detected = detect_ingredients(IngredientExtractor(invoke, source="image"), IMAGE)

    message = invoke.payloads[0]["messages"][0]
    assert isinstance(message, HumanMessage)
    assert isinstance(message.content, list)
    image_block = message.content[1]
    assert isinstance(image_block, dict)
    assert image_block["type"] == "image"
    assert image_block["mime_type"] == "image/jpeg"
    assert base64.b64decode(image_block["base64"]) == IMAGE.data
    assert detected.items[0].name == "eggs"
    assert detected.items[0].source == "image"
    assert detected.items[0].confidence == 0.9
