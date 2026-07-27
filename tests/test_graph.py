import cache
from graph import build_graph, initial_state


def test_graph_contains_exactly_eight_workflow_nodes():
    graph = build_graph()
    node_names = {
        name
        for name in graph.get_graph().nodes
        if name not in {"__start__", "__end__"}
    }

    assert node_names == {
        "understand_request",
        "hybrid_retrieve",
        "rank_candidates",
        "compose_meal_plan",
        "check_nutrition",
        "apply_ingredient_swaps",
        "optimize_plan",
        "finalize_response",
    }


def test_end_to_end_recovery_and_cache_short_circuit():
    cache.clear()
    graph = build_graph()
    query = (
        "Create a 3-day high-protein meal plan under $18 per day. "
        "I am allergic to dairy and peanuts."
    )

    cold = graph.invoke(initial_state(query))
    warm = graph.invoke(initial_state(query))

    assert cold["plan"].report.is_valid
    assert cold["recovery_count"] >= 1
    assert cold["trace"].count("hybrid_retrieve") >= 2
    assert warm["cache_hit"] is True
    assert warm["trace"] == ["understand_request", "finalize_response"]
