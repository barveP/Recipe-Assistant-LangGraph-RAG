# Recipe Assistant — LangGraph + RAG

A recipe assistant that can search the web for recipes and help you figure out what to cook with the ingredients you already have. Built with LangGraph for workflow orchestration, ChromaDB as a vector store, and Claude as the LLM.

## How It Works

The assistant has two workflows, and it picks the right one based on what you ask.

**If you ask for a recipe** (e.g., "How do I make pad thai?"), it searches DuckDuckGo and Wikipedia, pulls together the information, parses it into a clean structured recipe, and stores it in a local ChromaDB vector database for later.

**If you ask what you can cook** (e.g., "What can I make with eggs, pasta, and cheese?"), it searches the vector database for recipes whose ingredients are similar to what you have, and gives you suggestions.

The more recipes you search for, the smarter the ingredient matching gets — the vector store builds up over time.

![LangGraph Workflow](resources/LangGraph.png)

The LLM classifies your intent at the top of the graph and routes you down the appropriate path. Both paths end at a shared format step before returning the response.


## Tech Stack

- **LangGraph** — State graph with conditional edges for workflow orchestration
- **LangChain** — Tool calling, structured output, LLM integration
- **Claude Sonnet 4** — Intent classification, recipe parsing, suggestion generation
- **ChromaDB** — Persistent vector store for recipe embeddings
- **HuggingFace Embeddings** — Local `all-MiniLM-L6-v2` model for embedding recipes (no API key needed)
- **Pydantic** — Data validation and structured output models
- **DuckDuckGo + Wikipedia** — Web search tools for fetching recipe information

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file with your Anthropic API key:

```
ANTHROPIC_API_KEY=your-key-here
```

## Usage

```bash
python3 main.py
```

Start by searching for a few recipes to populate the vector store:

```
Ask me about recipes > Find me a recipe for tomato soup
Ask me about recipes > How do I make pasta carbonara?
Ask me about recipes > Recipe for chicken stir fry
```

Then ask what you can cook with what you have:

```
Ask me about recipes > What can I make with eggs, pasta, and parmesan?
```

The assistant will match your ingredients against stored recipes and suggest what you can make, noting any missing ingredients.

### Workflow A — Recipe Search

Searching for "how to make chicken fried rice" — the agent searches the web and Wikipedia, parses the results into a structured recipe, and stores it in ChromaDB.

![Workflow A — Recipe Search](resources/workflow-1.png)

### Workflow B — Ingredient Matching (RAG)

Asking "I have chicken, thyme, lemon, chicken broth, and some veggies. What can I make?" — the agent extracts ingredients, searches ChromaDB for matching recipes, and suggests what you can cook.

![Workflow B — Ingredient Matching](resources/workflow-2.png)

## Notes

- The first run downloads the embedding model (~80MB) — this is a one-time download.
- The ingredient matching only works after you've searched for some recipes first. The vector store starts empty and builds up as you use the app.
- Recipes persist between sessions in the `vectorstore/` directory.
