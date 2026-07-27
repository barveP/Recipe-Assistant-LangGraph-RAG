from __future__ import annotations

import os
from typing import Dict, List

import cache
from models import MealPlan
from planner import apply_swaps, compose_plan, evaluate, optimize, rank_candidates
from query_parser import parse_request
from retrieval import hybrid_search
from state import NutriGraphState


def _log(step: str, message: str) -> None:
    if os.getenv("NUTRIGRAPH_VERBOSE", "1") != "0":
        print(f"\n[{step}] {message}")


def _trace(state: NutriGraphState, step: str) -> List[str]:
    return state.get("trace", []) + [step]


# 1
def understand_request(state: NutriGraphState) -> Dict:
    request = parse_request(state["user_query"], state.get("user_profile"))
    key = cache.cache_key(state["user_query"], state.get("user_profile", {}))
    cached = cache.get(key)
    _log("1/8 understand", f"{request.days} day(s), {request.meal_types}")
    result = {
        "request": request,
        "cache_key": key,
        "cache_hit": bool(cached),
        "trace": _trace(state, "understand_request"),
    }
    if cached:
        result["plan"] = MealPlan(**cached["plan"])
        result["recovery_count"] = cached.get("recovery_count", 0)
    return result


def route_after_understanding(state: NutriGraphState) -> str:
    return "cached" if state["cache_hit"] else "retrieve"


# 2
def hybrid_retrieve(state: NutriGraphState) -> Dict:
    request = state["request"].model_copy(deep=True)
    request.candidate_limit += state.get("recovery_count", 0) * 8
    candidates, backend = hybrid_search(request)
    _log("2/8 retrieve", f"{len(candidates)} recipes via {backend}")
    return {
        "request": request,
        "candidates": candidates,
        "retrieval_backend": backend,
        "trace": _trace(state, "hybrid_retrieve"),
    }


# 3
def rank_recipes(state: NutriGraphState) -> Dict:
    candidates = rank_candidates(state["request"], state["candidates"])
    _log("3/8 rank", f"{len(candidates)} candidates")
    return {
        "candidates": candidates,
        "trace": _trace(state, "rank_candidates"),
    }


# 4
def compose_meal_plan(state: NutriGraphState) -> Dict:
    plan = compose_plan(state["request"], state["candidates"])
    _log("4/8 compose", f"{len(plan.items)} meal slots")
    return {"plan": plan, "trace": _trace(state, "compose_meal_plan")}


# 5
def check_nutrition(state: NutriGraphState) -> Dict:
    plan = state["plan"].model_copy(deep=True)
    plan.report = evaluate(plan, state["request"])
    _log("5/8 nutrition", f"valid={plan.report.nutrition_ok}")
    return {"plan": plan, "trace": _trace(state, "check_nutrition")}


# 6
def apply_ingredient_swaps(state: NutriGraphState) -> Dict:
    plan = apply_swaps(state["plan"], state["request"])
    swap_count = sum(len(item.swaps) for item in plan.items)
    _log("6/8 swaps", f"{swap_count} substitutions")
    return {"plan": plan, "trace": _trace(state, "apply_ingredient_swaps")}


# 7
def optimize_plan(state: NutriGraphState) -> Dict:
    plan = optimize(state["plan"], state["request"], state["candidates"])
    recovery_count = state.get("recovery_count", 0)
    needs_recovery = not plan.report.is_valid and recovery_count < 2
    if needs_recovery:
        recovery_count += 1
    _log("7/8 optimize", f"valid={plan.report.is_valid}")
    return {
        "plan": plan,
        "recovery_count": recovery_count,
        "needs_recovery": needs_recovery,
        "trace": _trace(state, "optimize_plan"),
    }


def route_after_optimization(state: NutriGraphState) -> str:
    return "recover" if state["needs_recovery"] else "finalize"


def _format(state: NutriGraphState) -> str:
    request, plan = state["request"], state["plan"]
    title = (
        "Recipe discoveries"
        if request.intent == "discover"
        else f"{request.days}-day personalized meal plan"
    )
    lines = [f"\n{title}", "=" * len(title)]
    current_day = 0
    for item in plan.items:
        if item.day != current_day:
            current_day = item.day
            lines += ["", f"Day {current_day}"]
        recipe = item.recipe
        lines.append(
            f"  {item.meal_type.title()}: {recipe.title} "
            f"({recipe.nutrition.calories:.0f} kcal, "
            f"{recipe.nutrition.protein_g:.0f} g protein, "
            f"${recipe.cost_per_serving:.2f})"
        )
        if item.swaps:
            lines.append(
                "    Swaps: "
                + ", ".join(f"{old} → {new}" for old, new in item.swaps.items())
            )

    lines += ["", "Daily totals"]
    for total in plan.report.daily_totals:
        lines.append(
            f"  Day {total['day']:.0f}: {total['calories']:.0f} kcal, "
            f"{total['protein_g']:.0f} g protein, ${total['cost']:.2f}"
        )

    report = plan.report
    checks = {
        "nutrition": report.nutrition_ok,
        "allergies": report.allergy_safe,
        "variety": report.variety_ok,
        "cost": report.budget_ok,
    }
    lines += [
        "",
        "Constraints: "
        + " | ".join(f"{name} {'✓' if ok else '⚠'}" for name, ok in checks.items()),
    ]
    lines += [f"  - {warning}" for warning in report.violations]
    lines += [
        "",
        f"Total cost: ${plan.total_cost:.2f}",
        f"Retrieval: {state.get('retrieval_backend', 'cached')}",
        f"Recovery passes: {state.get('recovery_count', 0)}",
        f"Cache: {'hit' if state['cache_hit'] else 'miss'} ({cache.backend()})",
    ]
    return "\n".join(lines)


# 8
def finalize_response(state: NutriGraphState) -> Dict:
    if not state["cache_hit"]:
        cache.set(
            state["cache_key"],
            {
                "plan": state["plan"].model_dump(mode="json"),
                "recovery_count": state.get("recovery_count", 0),
            },
        )
    _log("8/8 finalize", "done")
    return {
        "final_response": _format(state),
        "trace": _trace(state, "finalize_response"),
    }
