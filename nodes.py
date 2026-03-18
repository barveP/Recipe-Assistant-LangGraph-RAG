from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from state import RecipeGraphState
from models import Recipe
from rag import store_recipe, search_by_ingredients
from tools import web_search, wikipedia_search

llm = ChatAnthropic(model="claude-sonnet-4-20250514")

BLUE = "\033[94m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"


def log_step(step: str, message: str):
    print(f"\n{BLUE}{BOLD}[Step: {step}]{RESET} {message}")


def classify_intent(state: RecipeGraphState) -> dict:
    log_step("classify_intent", f"Classifying query: {CYAN}\"{state['user_query']}\"{RESET}")
    msg = llm.invoke([
        SystemMessage(content=(
            "Classify the user's intent. Reply with ONLY one of these two words:\n"
            "- find_recipe: if the user wants to find/search for a specific recipe\n"
            "- match_ingredients: if the user wants to know what they can cook with certain ingredients"
        )),
        HumanMessage(content=state["user_query"]),
    ])
    intent = msg.content.strip().lower()
    if "match" in intent or "ingredient" in intent:
        intent = "match_ingredients"
    else:
        intent = "find_recipe"
    log_step("classify_intent", f"Intent resolved: {GREEN}{intent}{RESET}")
    return {"intent": intent}


def route_by_intent(state: RecipeGraphState) -> str:
    return state["intent"]


def search_web(state: RecipeGraphState) -> dict:
    log_step("search_web", "Searching DuckDuckGo and Wikipedia for recipe info...")
    query = state["user_query"]
    llm_with_tools = llm.bind_tools([web_search, wikipedia_search])

    messages = [
        SystemMessage(content=(
            "You are a recipe research assistant. Use the available tools to search "
            "for detailed recipe information. Search both the web and Wikipedia. "
            "Combine the results into a comprehensive recipe description."
        )),
        HumanMessage(content=f"Find a detailed recipe for: {query}"),
    ]

    # Tool calling loop
    all_results = []
    for _ in range(5):  # max iterations
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            all_results.append(response.content)
            break

        for tool_call in response.tool_calls:
            tool_map = {"web_search": web_search, "wikipedia_search": wikipedia_search}
            tool_fn = tool_map[tool_call["name"]]
            log_step("search_web", f"Calling tool: {YELLOW}{tool_call['name']}{RESET}({tool_call['args']})")
            result = tool_fn.invoke(tool_call["args"])
            from langchain_core.messages import ToolMessage
            messages.append(ToolMessage(content=str(result), tool_call_id=tool_call["id"]))
            all_results.append(str(result))

    return {"search_results": "\n\n".join(all_results)}


def parse_recipe(state: RecipeGraphState) -> dict:
    log_step("parse_recipe", "Extracting structured recipe from search results...")
    structured_llm = llm.with_structured_output(Recipe)
    recipe = structured_llm.invoke([
        SystemMessage(content=(
            "Extract a structured recipe from the following search results. "
            "Include title, ingredients list, instructions, cooking time, and source URL if available."
        )),
        HumanMessage(content=state["search_results"]),
    ])
    log_step("parse_recipe", f"Parsed recipe: {GREEN}{recipe.title}{RESET}")
    return {"recipe": recipe}


def store_in_chroma(state: RecipeGraphState) -> dict:
    recipe = state["recipe"]
    log_step("store_in_chroma", f"Storing \"{recipe.title}\" in ChromaDB vector store...")
    store_recipe(recipe)
    log_step("store_in_chroma", f"{GREEN}Recipe stored successfully{RESET}")
    return {}


def rag_retrieve(state: RecipeGraphState) -> dict:
    log_step("rag_retrieve", "Extracting ingredients from query...")
    msg = llm.invoke([
        SystemMessage(content=(
            "Extract the list of ingredients from the user's message. "
            "Reply with ONLY a comma-separated list of ingredients, nothing else."
        )),
        HumanMessage(content=state["user_query"]),
    ])
    ingredients = [i.strip() for i in msg.content.split(",")]
    log_step("rag_retrieve", f"Ingredients: {CYAN}{ingredients}{RESET}")
    log_step("rag_retrieve", "Searching ChromaDB for matching recipes...")
    recipes = search_by_ingredients(ingredients)
    log_step("rag_retrieve", f"Found {GREEN}{len(recipes)}{RESET} matching recipe(s)")
    return {"rag_results": recipes}


def generate_suggestions(state: RecipeGraphState) -> dict:
    log_step("generate_suggestions", "Generating recipe suggestions from RAG results...")
    recipes = state["rag_results"]
    if not recipes:
        return {
            "final_response": (
                "I don't have any recipes stored yet. "
                "Try searching for some recipes first (e.g., 'Find me a recipe for pasta carbonara'), "
                "then ask me what you can make with your ingredients."
            )
        }

    recipes_text = "\n\n".join(
        f"**{r.title}**\nIngredients: {', '.join(r.ingredients)}\nCooking time: {r.cooking_time}"
        for r in recipes
    )

    msg = llm.invoke([
        SystemMessage(content=(
            "Based on the user's available ingredients and the recipes below, "
            "suggest which recipes they can make. Be helpful and mention if they're "
            "missing any ingredients."
        )),
        HumanMessage(content=(
            f"User's query: {state['user_query']}\n\n"
            f"Available recipes:\n{recipes_text}"
        )),
    ])
    return {"final_response": msg.content}


def format_response(state: RecipeGraphState) -> dict:
    log_step("format_response", "Formatting final output...")
    if state.get("final_response"):
        return {}

    recipe = state["recipe"]
    response = (
        f"\n{'='*50}\n"
        f"  {recipe.title}\n"
        f"{'='*50}\n\n"
        f"Cooking Time: {recipe.cooking_time}\n\n"
        f"Ingredients:\n"
        + "\n".join(f"  - {ing}" for ing in recipe.ingredients)
        + f"\n\nInstructions:\n{recipe.instructions}\n"
    )
    if recipe.source_url:
        response += f"\nSource: {recipe.source_url}\n"

    response += f"\n[Stored in vector database for future ingredient matching]\n"

    return {"final_response": response}
