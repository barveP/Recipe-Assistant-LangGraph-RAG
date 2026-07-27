from __future__ import annotations

import re
from typing import Dict, List, Optional

from models import MealRequest, UserProfile

DIETS = {
    "vegan": "vegan",
    "vegetarian": "vegetarian",
    "pescatarian": "pescatarian",
    "gluten-free": "gluten-free",
    "gluten free": "gluten-free",
    "dairy-free": "dairy-free",
    "dairy free": "dairy-free",
    "high-protein": "high-protein",
    "high protein": "high-protein",
}
ALLERGENS = [
    "tree nuts",
    "shellfish",
    "peanuts",
    "peanut",
    "gluten",
    "dairy",
    "sesame",
    "soy",
    "eggs",
    "egg",
    "fish",
    "nuts",
]
STOPWORDS = {
    "a", "allergic", "am", "and", "build", "create", "day", "days", "find",
    "for", "i", "in", "make", "me", "meal", "my", "of", "per", "plan",
    "please", "recipe", "the", "to", "under", "want", "with", "without",
}


def _unique(values: List[str]) -> List[str]:
    return list(dict.fromkeys(value.strip().lower() for value in values if value.strip()))


def _canonical(allergy: str) -> str:
    return {"peanut": "peanuts", "egg": "eggs"}.get(allergy, allergy)


def parse_request(query: str, profile_data: Optional[Dict] = None) -> MealRequest:
    text = " ".join(query.lower().split())
    intent = "meal_plan" if re.search(r"\b(plan|days?|week)\b", text) else "discover"
    day_match = re.search(r"(\d+)\s*[- ]?days?", text)
    days = min(14, int(day_match.group(1))) if day_match else (
        3 if intent == "meal_plan" else 1
    )

    meal_types = [
        meal for meal in ["breakfast", "lunch", "dinner", "snack"] if meal in text
    ]
    if not meal_types:
        meal_types = (
            ["breakfast", "lunch", "dinner"]
            if intent == "meal_plan"
            else ["dinner"]
        )

    diets = _unique([value for phrase, value in DIETS.items() if phrase in text])
    allergies = []
    if re.search(r"\b(allergic|allergy|avoid|without|free)\b", text):
        allergies = [
            _canonical(item)
            for item in ALLERGENS
            if re.search(rf"\b{re.escape(item)}\b", text)
        ]
    allergies = _unique(allergies)

    budget_match = re.search(
        r"(?:budget(?: of)?|under|less than)\s*\$?\s*(\d+(?:\.\d+)?)", text
    )
    profile = UserProfile(
        dietary_preferences=diets,
        allergies=allergies,
        daily_budget=float(budget_match.group(1)) if budget_match else 18,
    )

    if profile_data:
        data = profile.model_dump()
        data.update(profile_data)
        data["dietary_preferences"] = _unique(
            diets + profile_data.get("dietary_preferences", [])
        )
        data["allergies"] = _unique(
            allergies + [_canonical(item) for item in profile_data.get("allergies", [])]
        )
        profile = UserProfile(**data)

    terms = [
        token
        for token in re.findall(r"[a-z][a-z-]+", text)
        if token not in STOPWORDS
    ]
    return MealRequest(
        intent=intent,
        days=days,
        meal_types=meal_types,
        query_terms=_unique(terms),
        profile=profile,
    )
