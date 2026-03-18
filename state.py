from typing import Annotated, Literal, TypedDict
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from models import Recipe


class RecipeGraphState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    user_query: str
    intent: Literal["find_recipe", "match_ingredients"]
    search_results: str
    recipe: Recipe | None
    rag_results: list[Recipe]
    final_response: str
