import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from retrieval import load_recipes, seed_neo4j  # noqa: E402

if __name__ == "__main__":
    count = seed_neo4j(load_recipes())
    print(f"Seeded {count} recipes into Neo4j")
