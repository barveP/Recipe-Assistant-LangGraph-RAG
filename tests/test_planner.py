from planner import (
    allergy_conflicts,
    apply_swaps,
    compose_plan,
    optimize,
    rank_candidates,
)
from query_parser import parse_request
from retrieval import hybrid_search


def test_planner_satisfies_four_constraints():
    request = parse_request(
        "Create a 3-day meal plan under $18 per day allergic to dairy and peanuts"
    )
    request.candidate_limit = 30
    hits, _ = hybrid_search(request)
    hits = rank_candidates(request, hits)
    plan = optimize(apply_swaps(compose_plan(request, hits), request), request, hits)

    assert len(plan.items) == 9
    assert plan.report.is_valid


def test_peanut_substitution_is_applied():
    request = parse_request("Find spicy noodles without peanuts")
    request.candidate_limit = 30
    hits, _ = hybrid_search(request)
    noodle = next(hit for hit in hits if hit.recipe.id == "peanut-noodles")
    plan = apply_swaps(compose_plan(request, [noodle]), request)

    assert plan.items[0].swaps["peanut butter"] == "sunflower seed butter"
    assert not allergy_conflicts(plan.items[0].recipe, request.profile.allergies)
