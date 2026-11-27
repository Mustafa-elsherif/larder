"""Request and response models. All input is validated by pydantic."""
from __future__ import annotations

from pydantic import BaseModel, Field


class IngredientSearch(BaseModel):
    have: list[str] = Field(default_factory=list, max_length=40,
                            description="Ingredients you have on hand.")
    exclude: list[str] = Field(default_factory=list, max_length=40,
                               description="Ingredients to avoid.")
    limit: int = Field(default=20, ge=1, le=50)


class RecommendRequest(BaseModel):
    text: str = Field(min_length=1, max_length=400,
                      description="A dish, craving or free-text description.")
    limit: int = Field(default=12, ge=1, le=50)


class NutritionRequest(BaseModel):
    ingredients: list[str] = Field(min_length=1, max_length=60,
                                   description="Raw ingredient lines.")


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000,
                         description="A cooking question in any language.")
