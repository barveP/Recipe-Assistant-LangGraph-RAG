from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from models import Recipe

PERSIST_DIR = "./vectorstore"
COLLECTION_NAME = "recipes"

_embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")


def get_vectorstore() -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=_embeddings,
        persist_directory=PERSIST_DIR,
    )


def store_recipe(recipe: Recipe) -> None:
    vectorstore = get_vectorstore()

    page_content = (
        f"Title: {recipe.title}\n"
        f"Ingredients: {', '.join(recipe.ingredients)}\n"
        f"Instructions: {recipe.instructions}\n"
        f"Cooking Time: {recipe.cooking_time}"
    )

    doc = Document(
        page_content=page_content,
        metadata={
            "title": recipe.title,
            "ingredients": ", ".join(recipe.ingredients),
            "cooking_time": recipe.cooking_time,
            "source_url": recipe.source_url or "",
        },
    )

    vectorstore.add_documents([doc])


def search_by_ingredients(ingredients: list[str], k: int = 5) -> list[Recipe]:
    vectorstore = get_vectorstore()
    query = " ".join(ingredients)
    results = vectorstore.similarity_search(query, k=k)

    recipes = []
    for doc in results:
        meta = doc.metadata
        recipes.append(
            Recipe(
                title=meta.get("title", "Unknown"),
                ingredients=[i.strip() for i in meta.get("ingredients", "").split(",")],
                instructions=doc.page_content.split("Instructions: ")[-1].split("\nCooking Time:")[0],
                cooking_time=meta.get("cooking_time", "Unknown"),
                source_url=meta.get("source_url") or None,
            )
        )

    return recipes
