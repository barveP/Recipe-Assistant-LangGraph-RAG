from pydantic import BaseModel


class Recipe(BaseModel):
    title: str
    ingredients: list[str]
    instructions: str
    cooking_time: str
    source_url: str | None = None


class RecipeSearchResult(BaseModel):
    recipe: Recipe
    stored: bool


class IngredientMatchResult(BaseModel):
    matching_recipes: list[Recipe]
    suggestions: str
