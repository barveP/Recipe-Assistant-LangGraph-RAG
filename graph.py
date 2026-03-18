from langgraph.graph import StateGraph, START, END
from state import RecipeGraphState
from nodes import (
    classify_intent,
    route_by_intent,
    search_web,
    parse_recipe,
    store_in_chroma,
    rag_retrieve,
    generate_suggestions,
    format_response,
)


def build_graph():
    builder = StateGraph(RecipeGraphState)

    # Add nodes
    builder.add_node("classify_intent", classify_intent)
    builder.add_node("search_web", search_web)
    builder.add_node("parse_recipe", parse_recipe)
    builder.add_node("store_in_chroma", store_in_chroma)
    builder.add_node("rag_retrieve", rag_retrieve)
    builder.add_node("generate_suggestions", generate_suggestions)
    builder.add_node("format_response", format_response)

    # Entry point
    builder.add_edge(START, "classify_intent")

    # Conditional routing based on intent
    builder.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {
            "find_recipe": "search_web",
            "match_ingredients": "rag_retrieve",
        },
    )

    # Workflow A: find_recipe
    builder.add_edge("search_web", "parse_recipe")
    builder.add_edge("parse_recipe", "store_in_chroma")
    builder.add_edge("store_in_chroma", "format_response")

    # Workflow B: match_ingredients
    builder.add_edge("rag_retrieve", "generate_suggestions")
    builder.add_edge("generate_suggestions", "format_response")

    # Terminal
    builder.add_edge("format_response", END)

    return builder.compile()
