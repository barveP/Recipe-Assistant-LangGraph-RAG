from query_parser import parse_request
from retrieval import hybrid_search


def test_hybrid_search_uses_three_channels():
    hits, backend = hybrid_search(
        parse_request("Find a vegan chickpea curry for dinner")
    )

    curry = next(hit for hit in hits if hit.recipe.id == "coconut-chickpea-curry")
    assert set(curry.matched_by) == {"vector", "keyword", "graph"}
    assert "vector + keyword" in backend


def test_graph_results_respect_diet_and_allergy():
    request = parse_request("Find a vegan dinner without peanuts")
    hits, _ = hybrid_search(request)
    graph_hits = [hit for hit in hits if "graph" in hit.matched_by]

    assert graph_hits
    assert all("vegan" in hit.recipe.dietary_tags for hit in graph_hits)
    assert all("peanuts" not in hit.recipe.allergens for hit in graph_hits)
