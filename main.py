from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()

from graph import build_graph, initial_state  # noqa: E402


def _load_profile(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def _run(graph, query: str, profile: Dict[str, Any]) -> None:
    result = graph.invoke(initial_state(query, profile))
    print(result["final_response"])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="NutriGraph personalized meal planning and recipe discovery"
    )
    parser.add_argument("query", nargs="?", help="run a single query")
    parser.add_argument("--profile", help="path to a JSON user profile")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="run a representative allergy-aware planning request",
    )
    args = parser.parse_args()
    profile = _load_profile(args.profile)
    graph = build_graph()

    if args.demo:
        _run(
            graph,
            (
                "Create a 3-day high-protein meal plan under $18 per day. "
                "I am allergic to dairy and peanuts."
            ),
            profile,
        )
        return
    if args.query:
        _run(graph, args.query, profile)
        return

    print("NutriGraph — AI Meal Planning and Recipe Discovery")
    print("=" * 54)
    print("Examples:")
    print("  Create a 3-day vegan meal plan under $15 per day")
    print("  Find a high-protein dinner with chicken and broccoli")
    print("  Type 'quit' to exit")
    while True:
        user_input = input("\nWhat should I plan? > ").strip()
        if user_input.lower() in {"quit", "exit"}:
            print("Goodbye!")
            break
        if user_input:
            _run(graph, user_input, profile)


if __name__ == "__main__":
    main()
