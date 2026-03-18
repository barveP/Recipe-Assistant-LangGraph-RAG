from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.utilities import WikipediaAPIWrapper
from langchain.tools import tool

_ddg_search = DuckDuckGoSearchRun()
_wiki = WikipediaAPIWrapper(top_k_results=2, doc_content_chars_max=2000)


@tool
def web_search(query: str) -> str:
    """Search the web for recipe information using DuckDuckGo."""
    return _ddg_search.run(query)


@tool
def wikipedia_search(query: str) -> str:
    """Search Wikipedia for information about a dish or cuisine."""
    return _wiki.run(query)
