from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

from models import MealRequest, Recipe, RetrievalHit

DATA_FILE = Path(__file__).parent / "data" / "recipes.json"
_neo4j_driver = None


@lru_cache(maxsize=1)
def load_recipes() -> List[Recipe]:
    return [Recipe(**item) for item in json.loads(DATA_FILE.read_text())]


def _tokens(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _recipe_text(recipe: Recipe) -> str:
    return " ".join(
        [
            recipe.title,
            recipe.description,
            *recipe.ingredients,
            recipe.cuisine,
            *recipe.meal_types,
            *recipe.dietary_tags,
        ]
    )


def _query_text(request: MealRequest) -> str:
    return " ".join(
        request.query_terms
        + request.profile.available_ingredients
        + request.profile.dietary_preferences
        + request.meal_types
    )


def _vector(text: str, dimensions: int = 256) -> Dict[int, float]:
    values: Dict[int, float] = defaultdict(float)
    for token in _tokens(text):
        index = int(hashlib.md5(token.encode()).hexdigest(), 16) % dimensions
        values[index] += 1
    norm = math.sqrt(sum(value * value for value in values.values())) or 1
    return {index: value / norm for index, value in values.items()}


def vector_search(query: str, recipes: Sequence[Recipe], limit: int) -> List[str]:
    query_vector = _vector(query)

    def similarity(recipe: Recipe) -> float:
        recipe_vector = _vector(_recipe_text(recipe))
        return sum(
            value * recipe_vector.get(index, 0)
            for index, value in query_vector.items()
        )

    return [
        recipe.id
        for recipe in sorted(recipes, key=similarity, reverse=True)[:limit]
    ]


def keyword_search(query: str, recipes: Sequence[Recipe], limit: int) -> List[str]:
    words = Counter(_tokens(query))

    def score(recipe: Recipe) -> int:
        recipe_words = Counter(_tokens(_recipe_text(recipe)))
        return sum(recipe_words[word] * count for word, count in words.items())

    return [recipe.id for recipe in sorted(recipes, key=score, reverse=True)[:limit]]


def _strict_diets(request: MealRequest) -> List[str]:
    return [
        diet
        for diet in request.profile.dietary_preferences
        if diet != "high-protein"
    ]


def _local_graph_search(
    request: MealRequest, recipes: Sequence[Recipe], limit: int
) -> List[str]:
    diets = set(_strict_diets(request))
    allergies = set(request.profile.allergies)
    disliked = request.profile.disliked_ingredients
    terms = set(request.query_terms + request.profile.available_ingredients)
    scores = {}
    for recipe in recipes:
        ingredients = " ".join(recipe.ingredients).lower()
        if diets and not diets.issubset(set(recipe.dietary_tags)):
            continue
        if allergies & set(recipe.allergens):
            continue
        if not set(request.meal_types) & set(recipe.meal_types):
            continue
        if any(item in ingredients for item in disliked):
            continue
        scores[recipe.id] = 1 + sum(
            term in ingredients
            or term in recipe.title.lower()
            or term == recipe.cuisine
            for term in terms
        )
    return sorted(scores, key=scores.get, reverse=True)[:limit]


def _driver():
    global _neo4j_driver
    if _neo4j_driver is None and os.getenv("NEO4J_URI"):
        try:
            from neo4j import GraphDatabase

            _neo4j_driver = GraphDatabase.driver(
                os.environ["NEO4J_URI"],
                auth=(
                    os.getenv("NEO4J_USER", "neo4j"),
                    os.environ["NEO4J_PASSWORD"],
                ),
            )
            _neo4j_driver.verify_connectivity()
        except Exception:
            _neo4j_driver = False
    return _neo4j_driver


def graph_search(
    request: MealRequest, recipes: Sequence[Recipe], limit: int
) -> Tuple[List[str], str]:
    driver = _driver()
    if not driver:
        return _local_graph_search(request, recipes, limit), "local graph"

    query = """
    MATCH (r:Recipe)
    OPTIONAL MATCH (r)-[:CONTAINS]->(i:Ingredient)
    OPTIONAL MATCH (r)-[:SUITABLE_FOR]->(d:DietaryTag)
    OPTIONAL MATCH (r)-[:HAS_ALLERGEN]->(a:Allergen)
    WITH r, collect(DISTINCT i.name) AS ingredients,
         collect(DISTINCT d.name) AS diets,
         collect(DISTINCT a.name) AS allergens
    WHERE all(x IN $diets WHERE x IN diets)
      AND none(x IN $allergies WHERE x IN allergens)
      AND any(x IN $meals WHERE x IN r.meal_types)
    RETURN r.id AS id,
           size([x IN ingredients WHERE x IN $terms]) AS matches
    ORDER BY matches DESC, r.cost_per_serving
    LIMIT $limit
    """
    with driver.session() as session:
        ids = [
            row["id"]
            for row in session.run(
                query,
                diets=_strict_diets(request),
                allergies=request.profile.allergies,
                meals=request.meal_types,
                terms=request.query_terms + request.profile.available_ingredients,
                limit=limit,
            )
        ]
    return ids, "Neo4j"


def hybrid_search(request: MealRequest) -> Tuple[List[RetrievalHit], str]:
    recipes = load_recipes()
    query = _query_text(request)
    graph_ids, graph_backend = graph_search(
        request, recipes, request.candidate_limit
    )
    channels = {
        "vector": vector_search(query, recipes, request.candidate_limit),
        "keyword": keyword_search(query, recipes, request.candidate_limit),
        "graph": graph_ids,
    }

    scores: Dict[str, float] = defaultdict(float)
    matched: Dict[str, List[str]] = defaultdict(list)
    for channel, ids in channels.items():
        for rank, recipe_id in enumerate(ids, start=1):
            scores[recipe_id] += 1 / (60 + rank)
            matched[recipe_id].append(channel)

    by_id = {recipe.id: recipe for recipe in recipes}
    hits = [
        RetrievalHit(
            recipe=by_id[recipe_id],
            score=score,
            matched_by=matched[recipe_id],
        )
        for recipe_id, score in sorted(
            scores.items(), key=lambda item: item[1], reverse=True
        )[: request.candidate_limit]
    ]
    return hits, f"vector + keyword + {graph_backend}"


def seed_neo4j(recipes: Iterable[Recipe]) -> int:
    driver = _driver()
    if not driver:
        raise RuntimeError("Set NEO4J_URI, NEO4J_USER, and NEO4J_PASSWORD first.")
    query = """
    UNWIND $recipes AS recipe
    MERGE (r:Recipe {id: recipe.id})
    SET r.title = recipe.title, r.cuisine = recipe.cuisine,
        r.cost_per_serving = recipe.cost_per_serving,
        r.meal_types = recipe.meal_types
    FOREACH (name IN recipe.ingredients |
      MERGE (i:Ingredient {name: toLower(name)}) MERGE (r)-[:CONTAINS]->(i))
    FOREACH (name IN recipe.dietary_tags |
      MERGE (d:DietaryTag {name: toLower(name)}) MERGE (r)-[:SUITABLE_FOR]->(d))
    FOREACH (name IN recipe.allergens |
      MERGE (a:Allergen {name: toLower(name)}) MERGE (r)-[:HAS_ALLERGEN]->(a))
    """
    rows = [recipe.model_dump(mode="json") for recipe in recipes]
    with driver.session() as session:
        session.run(query, recipes=rows).consume()
    return len(rows)
