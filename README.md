# NutriGraph

Personalized meal planning and recipe discovery with LangGraph, Python,
Neo4j, and Redis.

NutriGraph takes a request such as:

```text
Create a 3-day high-protein meal plan under $18 per day.
I am allergic to dairy and peanuts.
```

It finds recipes, builds a meal plan, applies safe ingredient swaps, and checks
nutrition, allergies, variety, and cost.

## What it demonstrates

- An eight-step LangGraph workflow with automatic recovery.
- Three retrieval methods: vector similarity, keyword matching, and a Neo4j
  recipe graph.
- Meal-plan optimization across nutrition, allergies, variety, and cost.
- Redis caching that skips retrieval and planning for repeated requests.

The project intentionally uses simple Python functions and a small JSON recipe
catalog. It does not require an LLM or API key.

## Workflow

```mermaid
flowchart LR
    A["1. Understand request"] --> B{"Cached?"}
    B -- No --> C["2. Retrieve"]
    C --> D["3. Rank"]
    D --> E["4. Compose plan"]
    E --> F["5. Check nutrition"]
    F --> G["6. Apply swaps"]
    G --> H["7. Optimize"]
    H -- "Constraints fail" --> C
    H -- "Constraints pass" --> I["8. Finalize"]
    B -- Yes --> I
```

Recovery retries at most twice and increases the candidate pool on each pass.

## Retrieval

The three result lists are merged with reciprocal-rank fusion:

1. **Vector search** uses small feature vectors created from recipe text.
2. **Keyword search** counts exact query-term matches.
3. **Graph search** queries Neo4j relationships between recipes, ingredients,
   diets, and allergens.

If Neo4j is not running, the graph search uses the same relationships from the
local recipe catalog.

## Run locally

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py --demo
```

Other examples:

```bash
python main.py "Create a 3-day vegan meal plan under $15 per day"
python main.py "Find a high-protein dinner with chicken and broccoli"
python main.py --profile examples/profile.json "Plan meals for 3 days"
python main.py
```

The default mode runs without external services.

## Use Neo4j and Redis

```bash
cp .env.example .env
docker compose up -d --wait
python scripts/seed_neo4j.py
python main.py --demo
```

- Neo4j browser: `http://localhost:7474`
- Redis: `redis://localhost:6379/0`

Stop the services with:

```bash
docker compose stop
```

## Cache benchmark

```bash
python scripts/benchmark_cache.py
```

The script compares complete planning runs with cached runs and prints the
measured speedup. With `REDIS_URL` configured, it benchmarks Redis; otherwise,
it uses the in-memory cache.

## Tests

```bash
NUTRIGRAPH_VERBOSE=0 pytest
```

The tests cover parsing, all three retrieval channels, allergy substitutions,
the four constraints, all eight graph nodes, recovery, and caching.

## Main files

```text
graph.py          Eight-node LangGraph definition
nodes.py          Workflow steps
retrieval.py      Vector, keyword, and Neo4j retrieval
planner.py        Swaps, constraint checks, and optimization
query_parser.py   Natural-language constraint parsing
models.py         Small Pydantic data models
cache.py          Redis and in-memory caching
data/recipes.json Sample recipe catalog
```

Nutrition values and prices are sample project data, not medical or pricing
advice.
