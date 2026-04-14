"""Tavily web search wrapper — gives agents internet access."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"


@dataclass
class SearchResult:
    """A single web search result."""
    title: str
    url: str
    snippet: str
    content: str = ""
    published_date: str | None = None


async def search(
    query: str,
    api_key: str,
    *,
    max_results: int = 5,
    search_depth: str = "basic",
    include_answer: bool = False,
) -> list[SearchResult]:
    """Run a Tavily web search and return structured results.

    Args:
        query: The search query string.
        api_key: Tavily API key.
        max_results: Maximum number of results to return (1-10).
        search_depth: "basic" (fast) or "advanced" (slower, extracts full content).
        include_answer: Whether to include Tavily's AI-generated answer.

    Returns:
        List of SearchResult objects.
    """
    if not api_key:
        logger.warning("No Tavily API key configured — skipping web search")
        return []

    payload = {
        "api_key": api_key,
        "query": query,
        "max_results": min(max_results, 10),
        "search_depth": search_depth,
        "include_answer": include_answer,
    }

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(TAVILY_SEARCH_URL, json=payload)
            if resp.status_code != 200:
                logger.warning("Tavily returned %s for query: %s", resp.status_code, query)
                return []

            data = resp.json()
            results: list[SearchResult] = []
            for item in data.get("results", []):
                results.append(SearchResult(
                    title=item.get("title", "Untitled"),
                    url=item.get("url", ""),
                    snippet=item.get("content", "")[:500],
                    content=item.get("raw_content", item.get("content", "")),
                    published_date=item.get("published_date"),
                ))
            return results

    except Exception as exc:
        logger.warning("Tavily search failed for '%s': %s", query, exc)
        return []


async def search_multiple(
    queries: list[str],
    api_key: str,
    *,
    max_results_per_query: int = 3,
    search_depth: str = "basic",
) -> list[SearchResult]:
    """Run multiple searches and deduplicate results by URL."""
    all_results: list[SearchResult] = []
    seen_urls: set[str] = set()

    for query in queries:
        results = await search(
            query, api_key, max_results=max_results_per_query, search_depth=search_depth
        )
        for r in results:
            if r.url not in seen_urls:
                seen_urls.add(r.url)
                all_results.append(r)

    return all_results
