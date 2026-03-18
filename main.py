from dotenv import load_dotenv

load_dotenv()

from graph import build_graph

graph = build_graph()

print("Recipe Assistant (LangGraph + RAG)")
print("=" * 40)
print("Commands:")
print("  - Search: 'Find me a recipe for tomato soup'")
print("  - Match:  'What can I make with chicken, garlic, and lemon?'")
print("  - Type 'quit' to exit")
print()

while True:
    user_input = input("Ask me about recipes > ").strip()
    if not user_input:
        continue
    if user_input.lower() in ("quit", "exit"):
        print("Goodbye!")
        break

    result = graph.invoke({
        "user_query": user_input,
        "messages": [],
        "search_results": "",
        "recipe": None,
        "rag_results": [],
        "final_response": "",
    })

    print(result["final_response"])
    print()
