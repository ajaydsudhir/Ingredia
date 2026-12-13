from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

IngredientSource = Literal["text", "image", "user_edit"]


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime


class IngredientInput(BaseModel):
    """An ingredient the user typed or corrected. Source is set by the server."""

    name: str = Field(min_length=1, max_length=100)
    quantity: str | None = Field(default=None, max_length=50)


class ConfirmIngredientsRequest(BaseModel):
    items: list[IngredientInput] = Field(min_length=1, max_length=50)
    dietary_notes: str | None = Field(default=None, max_length=500)
    allergies: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("allergies")
    @classmethod
    def normalize_allergies(cls, values: list[str]) -> list[str]:
        cleaned = {" ".join(v.split()).lower() for v in values}
        return sorted(v for v in cleaned if v)


class ConfirmedIngredients(BaseModel):
    dietary_notes: str | None
    allergies: list[str]
    items: DetectedIngredients


class IngredientItem(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
        description="Ingredient name in lowercase singular form, e.g. 'chicken thigh'.",
    )
    quantity: str | None = Field(
        default=None,
        max_length=50,
        description="Amount as written, e.g. '2', '1 cup', 'half'. Null if unknown.",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Detection confidence from 0 to 1. Null for text input or user edits.",
    )
    source: IngredientSource = Field(description="How the ingredient was captured.")

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = " ".join(value.split()).lower()
        if not normalized:
            raise ValueError("ingredient name must not be blank")
        return normalized


class DetectedIngredients(BaseModel):
    """Ingredients found in text or an image. Duplicates by name are removed, first wins."""

    items: list[IngredientItem] = Field(
        description="Every distinct food item visible or mentioned. Do not invent items."
    )

    @model_validator(mode="after")
    def dedupe_by_name(self) -> DetectedIngredients:
        seen: set[str] = set()
        unique: list[IngredientItem] = []
        for item in self.items:
            if item.name not in seen:
                seen.add(item.name)
                unique.append(item)
        self.items = unique
        return self
