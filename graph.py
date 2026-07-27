from __future__ import annotations

from typing import Any, Dict, Optional

from langgraph.graph import END, START, StateGraph

from nodes import (
    apply_ingredient_swaps,
    check_nutrition,
    compose_meal_plan,
    finalize_response,
    hybrid_retrieve,
    optimize_plan,
    rank_recipes,
    route_after_optimization,
    route_after_understanding,
    understand_request,
)
from state import NutriGraphState


def build_graph():
    """Compile NutriGraph's eight-stage planning and discovery workflow."""

    builder = StateGraph(NutriGraphState)
    builder.add_node("understand_request", understand_request)
    builder.add_node("hybrid_retrieve", hybrid_retrieve)
    builder.add_node("rank_candidates", rank_recipes)
    builder.add_node("compose_meal_plan", compose_meal_plan)
    builder.add_node("check_nutrition", check_nutrition)
    builder.add_node("apply_ingredient_swaps", apply_ingredient_swaps)
    builder.add_node("optimize_plan", optimize_plan)
    builder.add_node("finalize_response", finalize_response)

    builder.add_edge(START, "understand_request")
    builder.add_conditional_edges(
        "understand_request",
        route_after_understanding,
        {"cached": "finalize_response", "retrieve": "hybrid_retrieve"},
    )
    builder.add_edge("hybrid_retrieve", "rank_candidates")
    builder.add_edge("rank_candidates", "compose_meal_plan")
    builder.add_edge("compose_meal_plan", "check_nutrition")
    builder.add_edge("check_nutrition", "apply_ingredient_swaps")
    builder.add_edge("apply_ingredient_swaps", "optimize_plan")
    builder.add_conditional_edges(
        "optimize_plan",
        route_after_optimization,
        {"recover": "hybrid_retrieve", "finalize": "finalize_response"},
    )
    builder.add_edge("finalize_response", END)
    return builder.compile()


def initial_state(
    query: str, profile: Optional[Dict[str, Any]] = None
) -> NutriGraphState:
    return {
        "user_query": query,
        "user_profile": profile or {},
        "recovery_count": 0,
        "needs_recovery": False,
        "trace": [],
    }


def run_query(query: str, profile: Optional[Dict[str, Any]] = None):
    return build_graph().invoke(initial_state(query, profile))
