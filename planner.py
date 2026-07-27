from __future__ import annotations

import math
from collections import Counter
from typing import Dict, Iterable, List, Sequence, Set, Tuple

from models import (
    ConstraintReport,
    MealPlan,
    MealPlanItem,
    MealRequest,
    Recipe,
    RetrievalHit,
)

ALLERGEN_TERMS = {
    "dairy": ["milk", "yogurt", "feta", "parmesan", "butter", "cheese"],
    "eggs": ["egg"],
    "fish": ["salmon", "fish"],
    "gluten": ["bread", "pasta", "tortilla", "pita", "barley", "breadcrumbs"],
    "nuts": ["almond", "walnut", "peanut"],
    "peanuts": ["peanut"],
    "sesame": ["sesame", "tahini", "hummus"],
    "shellfish": ["shrimp"],
    "soy": ["soy", "tofu"],
    "tree nuts": ["almond", "walnut"],
}
SAFE_REPLACEMENTS = {
    "dairy": ["oat milk", "coconut yogurt", "dairy-free feta", "nutritional yeast"],
    "eggs": ["flax egg", "seasoned white beans"],
    "gluten": ["gluten-free", "chickpea pasta", "corn tortillas", "brown rice"],
    "nuts": ["sunflower", "pumpkin seed"],
    "peanuts": ["sunflower"],
    "sesame": ["white bean spread"],
    "soy": ["coconut aminos", "chickpeas"],
    "tree nuts": ["sunflower", "pumpkin seed"],
}


def allergy_conflicts(recipe: Recipe, allergies: Iterable[str]) -> Set[str]:
    conflicts = set()
    for allergy in allergies:
        terms = ALLERGEN_TERMS.get(allergy, [allergy])
        safe_terms = SAFE_REPLACEMENTS.get(allergy, [])
        ingredient_conflict = any(
            any(term in ingredient.lower() for term in terms)
            and not any(safe in ingredient.lower() for safe in safe_terms)
            for ingredient in recipe.ingredients
        )
        if allergy in recipe.allergens or ingredient_conflict:
            conflicts.add(allergy)
    return conflicts


def make_safe(
    recipe: Recipe, allergies: Iterable[str]
) -> Tuple[Recipe, Dict[str, str], Set[str]]:
    recipe = recipe.model_copy(deep=True)
    swaps = {}
    for allergy in list(allergy_conflicts(recipe, allergies)):
        terms = ALLERGEN_TERMS.get(allergy, [allergy])
        changed = False
        for old, new in recipe.substitutions.items():
            if any(term in old.lower() for term in terms):
                recipe.ingredients = [new if item == old else item for item in recipe.ingredients]
                swaps[old] = new
                changed = True
        if changed:
            recipe.allergens = [item for item in recipe.allergens if item != allergy]
    return recipe, swaps, allergy_conflicts(recipe, allergies)


def rank_candidates(
    request: MealRequest, hits: Sequence[RetrievalHit]
) -> List[RetrievalHit]:
    diets = {
        diet
        for diet in request.profile.dietary_preferences
        if diet != "high-protein"
    }
    ranked = []
    for hit in hits:
        recipe = hit.recipe
        ingredients = " ".join(recipe.ingredients).lower()
        if diets and not diets.issubset(set(recipe.dietary_tags)):
            continue
        if any(item in ingredients for item in request.profile.disliked_ingredients):
            continue
        pantry_matches = sum(
            item in ingredients for item in request.profile.available_ingredients
        )
        protein_bonus = (
            0.01
            if "high-protein" in request.profile.dietary_preferences
            and recipe.nutrition.protein_g >= 30
            else 0
        )
        hit.score += pantry_matches * 0.005 + protein_bonus
        ranked.append(hit)
    return sorted(ranked or list(hits), key=lambda hit: hit.score, reverse=True)


def compose_plan(request: MealRequest, hits: Sequence[RetrievalHit]) -> MealPlan:
    used_recipes: Counter = Counter()
    used_cuisines: Counter = Counter()
    items = []
    slots = [
        (day, meal)
        for day in range(1, request.days + 1)
        for meal in request.meal_types
    ]
    if request.intent == "discover":
        slots = slots[:3]

    for day, meal in slots:
        choices = [hit for hit in hits if meal in hit.recipe.meal_types] or list(hits)
        if not choices:
            continue

        def selection_score(hit: RetrievalHit) -> float:
            recipe = hit.recipe
            return (
                hit.score
                - used_recipes[recipe.id]
                - used_cuisines[recipe.cuisine] * 0.05
                - len(allergy_conflicts(recipe, request.profile.allergies)) * 0.5
                - max(
                    0,
                    recipe.cost_per_serving
                    - request.profile.daily_budget / len(request.meal_types),
                )
                * 0.1
            )

        recipe = max(choices, key=selection_score).recipe.model_copy(deep=True)
        items.append(MealPlanItem(day=day, meal_type=meal, recipe=recipe))
        used_recipes[recipe.id] += 1
        used_cuisines[recipe.cuisine] += 1
    return MealPlan(items=items)


def evaluate(plan: MealPlan, request: MealRequest) -> ConstraintReport:
    totals = []
    violations = []
    nutrition_ok = budget_ok = True
    target_fraction = min(len(request.meal_types), 3) / 3

    for day in sorted({item.day for item in plan.items}):
        meals = [item.recipe for item in plan.items if item.day == day]
        total = {
            "day": day,
            "calories": sum(meal.nutrition.calories for meal in meals),
            "protein_g": sum(meal.nutrition.protein_g for meal in meals),
            "fiber_g": sum(meal.nutrition.fiber_g for meal in meals),
            "cost": sum(meal.cost_per_serving for meal in meals),
        }
        calorie_target = request.profile.calorie_target * target_fraction
        protein_target = request.profile.protein_target_g * target_fraction
        if not 0.72 * calorie_target <= total["calories"] <= 1.28 * calorie_target:
            nutrition_ok = False
            violations.append(f"Day {day} calories are outside the target range.")
        if total["protein_g"] < 0.7 * protein_target:
            nutrition_ok = False
            violations.append(f"Day {day} protein is below the target range.")
        if total["cost"] > request.profile.daily_budget:
            budget_ok = False
            violations.append(f"Day {day} is over budget.")
        totals.append(total)

    unsafe = [
        item
        for item in plan.items
        if allergy_conflicts(item.recipe, request.profile.allergies)
    ]
    allergy_safe = not unsafe
    if unsafe:
        violations.append("One or more meals still contain an allergen.")

    recipe_counts = Counter(item.recipe.id for item in plan.items)
    cuisine_counts = Counter(item.recipe.cuisine for item in plan.items)
    variety_ok = max(recipe_counts.values(), default=0) <= 1 and max(
        cuisine_counts.values(), default=0
    ) <= max(2, math.ceil(len(plan.items) / 2))
    if not variety_ok:
        violations.append("The plan repeats a recipe or cuisine too often.")

    return ConstraintReport(
        nutrition_ok=nutrition_ok,
        allergy_safe=allergy_safe,
        variety_ok=variety_ok,
        budget_ok=budget_ok,
        violations=violations,
        daily_totals=totals,
    )


def apply_swaps(plan: MealPlan, request: MealRequest) -> MealPlan:
    plan = plan.model_copy(deep=True)
    for item in plan.items:
        item.recipe, item.swaps, _ = make_safe(
            item.recipe, request.profile.allergies
        )
    plan.report = evaluate(plan, request)
    return plan


def _penalty(plan: MealPlan) -> int:
    report = plan.report
    return (
        (not report.allergy_safe) * 1000
        + (not report.budget_ok) * 100
        + (not report.nutrition_ok) * 20
        + (not report.variety_ok) * 10
        + len(report.violations)
    )


def optimize(
    plan: MealPlan, request: MealRequest, hits: Sequence[RetrievalHit]
) -> MealPlan:
    best = plan.model_copy(deep=True)
    best.report = evaluate(best, request)
    alternatives = [hit.recipe for hit in hits]

    # A few greedy replacements are enough for the small personal recipe catalog.
    for _ in range(3):
        improved = False
        for index, item in enumerate(best.items):
            for recipe in alternatives:
                if item.meal_type not in recipe.meal_types:
                    continue
                safe_recipe, swaps, unresolved = make_safe(
                    recipe, request.profile.allergies
                )
                if unresolved:
                    continue
                trial = best.model_copy(deep=True)
                trial.items[index].recipe = safe_recipe
                trial.items[index].swaps = swaps
                trial.report = evaluate(trial, request)
                if _penalty(trial) < _penalty(best):
                    best = trial
                    improved = True
            if improved:
                break
        if not improved:
            break

    best.report = evaluate(best, request)
    best.total_cost = sum(item.recipe.cost_per_serving for item in best.items)
    return best
