from __future__ import annotations

from typing import Dict, List, Literal

from pydantic import BaseModel, Field


class Nutrition(BaseModel):
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fiber_g: float = 0


class Recipe(BaseModel):
    id: str
    title: str
    description: str = ""
    ingredients: List[str]
    instructions: str
    cooking_time: str
    cuisine: str = "international"
    meal_types: List[str] = Field(default_factory=lambda: ["dinner"])
    dietary_tags: List[str] = Field(default_factory=list)
    allergens: List[str] = Field(default_factory=list)
    nutrition: Nutrition = Field(default_factory=Nutrition)
    cost_per_serving: float = 0
    substitutions: Dict[str, str] = Field(default_factory=dict)


class UserProfile(BaseModel):
    dietary_preferences: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    disliked_ingredients: List[str] = Field(default_factory=list)
    available_ingredients: List[str] = Field(default_factory=list)
    daily_budget: float = 18
    calorie_target: float = 1800
    protein_target_g: float = 90


class MealRequest(BaseModel):
    intent: Literal["discover", "meal_plan"] = "meal_plan"
    days: int = Field(default=3, ge=1, le=14)
    meal_types: List[str] = Field(
        default_factory=lambda: ["breakfast", "lunch", "dinner"]
    )
    query_terms: List[str] = Field(default_factory=list)
    profile: UserProfile = Field(default_factory=UserProfile)
    candidate_limit: int = 8


class RetrievalHit(BaseModel):
    recipe: Recipe
    score: float = 0
    matched_by: List[str] = Field(default_factory=list)


class MealPlanItem(BaseModel):
    day: int
    meal_type: str
    recipe: Recipe
    swaps: Dict[str, str] = Field(default_factory=dict)


class ConstraintReport(BaseModel):
    nutrition_ok: bool = True
    allergy_safe: bool = True
    variety_ok: bool = True
    budget_ok: bool = True
    violations: List[str] = Field(default_factory=list)
    daily_totals: List[Dict[str, float]] = Field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return all(
            [
                self.nutrition_ok,
                self.allergy_safe,
                self.variety_ok,
                self.budget_ok,
            ]
        )


class MealPlan(BaseModel):
    items: List[MealPlanItem] = Field(default_factory=list)
    report: ConstraintReport = Field(default_factory=ConstraintReport)
    total_cost: float = 0
