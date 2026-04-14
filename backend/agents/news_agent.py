"""NewsAgent — Polygon.io primary, Finnhub supplement, NewsAPI fallback, web search, plus LLM catalyst extraction."""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import httpx

from backend.agents.base import BaseAgent, EventCallback
from backend.config import get_settings
from backend.models.schemas import Source
from backend.providers.base import LLMProvider
from backend.tools import web_search

logger = logging.getLogger(__name__)

POLYGON_NEWS_URL = "https://api.polygon.io/v2/reference/news"
NEWS_API_URL = "https://newsapi.org/v2/everything"
FINNHUB_NEWS_URL = "https://finnhub.io/api/v1/company-news"

CATALYST_SYSTEM = """You are a senior equity research analyst. Given the recent news articles below,
extract:
1. A concise summary of the news landscape (3-5 sentences)
2. A list of key catalysts (positive or negative) that could affect the stock price
3. Any notable sentiment shifts

Be specific and cite article titles where relevant. Keep it under 400 words."""


class NewsAgent(BaseAgent):
    """Retrieves recent news and uses the LLM to extract catalysts.

    Data source priority:
      1. Polygon.io  (if POLYGON_API_KEY is set)
      2. Finnhub     (if FINNHUB_API_KEY is set — supplements Polygon results)
      3. NewsAPI     (if NEWS_API_KEY is set — fallback when nothing above works)
      4. Empty results (graceful degradation)
    """

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        await self.emit_running(f"Fetching recent news for {ticker}")

        try:
            articles, sources = await self._fetch_news(ticker)
            state["news_articles"] = articles
            state["news_sources"] = [s.model_dump() for s in sources]

            if not articles:
                await self.emit_done("No recent news found")
                state["news_summary"] = f"No recent news articles found for {ticker}."
                state["catalysts"] = []
                return state

            # Build article text for LLM
            article_text = "\n\n".join(
                f"Title: {a.get('title', 'N/A')}\n"
                f"Source: {a.get('source_name', a.get('source', {}).get('name', 'Unknown'))}\n"
                f"Date: {a.get('published_utc', a.get('publishedAt', 'N/A'))}\n"
                f"Description: {a.get('description', 'N/A')}"
                for a in articles[:10]
            )

            await self.emit_running("Extracting catalysts via LLM")
            result = await self._provider.complete(
                system=CATALYST_SYSTEM,
                user=f"Ticker: {ticker}\n\nRecent news articles:\n{article_text}",
            )
            state["news_summary"] = result

            # Extract catalysts as a list
            catalysts = [
                line.strip().lstrip("- •·0123456789.)")
                for line in result.split("\n")
                if line.strip().startswith(("-", "•", "·")) or
                   (line.strip() and line.strip()[0].isdigit() and "." in line[:3])
            ]
            state["catalysts"] = catalysts[:10]

            await self.emit_done(f"Found {len(articles)} articles, extracted {len(catalysts)} catalysts")

        except Exception as exc:
            logger.exception("NewsAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            state["news_summary"] = f"Error retrieving news: {exc}"
            state["catalysts"] = []

        return state

    async def _fetch_news(self, ticker: str) -> tuple[list[dict], list[Source]]:
        """Fetch recent news — try Polygon + Finnhub, fall back to NewsAPI."""
        settings = get_settings()
        all_articles: list[dict] = []
        all_sources: list[Source] = []

        # --- Polygon.io (primary) ---
        if settings.polygon_api_key:
            try:
                articles, sources = await self._fetch_polygon(ticker, settings.polygon_api_key)
                all_articles.extend(articles)
                all_sources.extend(sources)
            except Exception as exc:
                logger.warning("Polygon.io fetch failed for %s: %s", ticker, exc)

        # --- Finnhub (supplementary) ---
        if settings.finnhub_api_key:
            try:
                articles, sources = await self._fetch_finnhub(ticker, settings.finnhub_api_key)
                all_articles.extend(articles)
                all_sources.extend(sources)
            except Exception as exc:
                logger.warning("Finnhub fetch failed for %s: %s", ticker, exc)

        # --- NewsAPI (fallback when no Polygon/Finnhub results) ---
        if not all_articles and settings.news_api_key:
            try:
                articles, sources = await self._fetch_newsapi(ticker, settings.news_api_key)
                all_articles.extend(articles)
                all_sources.extend(sources)
            except Exception as exc:
                logger.warning("NewsAPI fetch failed for %s: %s", ticker, exc)

        # --- Web search (supplement with Tavily) ---
        if settings.tavily_api_key:
            try:
                search_results = await web_search.search_multiple(
                    queries=[
                        f"{ticker} stock news latest",
                        f"{ticker} analyst upgrade downgrade",
                    ],
                    api_key=settings.tavily_api_key,
                    max_results_per_query=3,
                )
                seen_urls = {a.get("url", "") for a in all_articles}
                for r in search_results:
                    if r.url not in seen_urls:
                        all_articles.append({
                            "title": r.title,
                            "description": r.snippet,
                            "source_name": "Web Search",
                            "published_utc": r.published_date or "",
                            "url": r.url,
                        })
                        all_sources.append(Source(
                            title=r.title,
                            url=r.url,
                            source_type="Web Search",
                            date=r.published_date,
                        ))
                        seen_urls.add(r.url)
            except Exception as exc:
                logger.warning("Web search failed for %s: %s", ticker, exc)

        if all_articles:
            # Deduplicate by title (keep first occurrence)
            seen_titles: set[str] = set()
            deduped: list[dict] = []
            for art in all_articles:
                title = art.get("title", "")
                if title not in seen_titles:
                    seen_titles.add(title)
                    deduped.append(art)
            return deduped[:15], all_sources

        logger.warning("No news sources returned results for %s", ticker)
        return [], []

    # ------------------------------------------------------------------
    # Polygon.io
    # ------------------------------------------------------------------

    async def _fetch_polygon(
        self, ticker: str, api_key: str
    ) -> tuple[list[dict], list[Source]]:
        """Fetch from ``GET https://api.polygon.io/v2/reference/news``."""
        params = {
            "ticker": ticker.upper(),
            "limit": 10,
            "order": "desc",
            "sort": "published_utc",
            "apiKey": api_key,
        }

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(POLYGON_NEWS_URL, params=params)
            if resp.status_code != 200:
                logger.warning("Polygon.io returned %s for %s", resp.status_code, ticker)
                return [], []

            data = resp.json()
            results = data.get("results", [])

            articles: list[dict] = []
            sources: list[Source] = []
            for item in results:
                articles.append({
                    "title": item.get("title", "Untitled"),
                    "description": item.get("description", ""),
                    "source_name": item.get("publisher", {}).get("name", "Unknown"),
                    "published_utc": item.get("published_utc", ""),
                    "url": item.get("article_url", ""),
                })
                if item.get("article_url"):
                    sources.append(Source(
                        title=item.get("title", "Untitled"),
                        url=item["article_url"],
                        source_type="News Article (Polygon)",
                        date=item.get("published_utc"),
                    ))

            return articles, sources

    # ------------------------------------------------------------------
    # Finnhub (supplementary)
    # ------------------------------------------------------------------

    async def _fetch_finnhub(
        self, ticker: str, api_key: str
    ) -> tuple[list[dict], list[Source]]:
        """Fetch from ``GET https://finnhub.io/api/v1/company-news``."""
        today = datetime.now(UTC).date()
        from_date = (today - timedelta(days=30)).isoformat()
        to_date = today.isoformat()

        params = {
            "symbol": ticker.upper(),
            "from": from_date,
            "to": to_date,
            "token": api_key,
        }

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(FINNHUB_NEWS_URL, params=params)
            if resp.status_code != 200:
                logger.warning("Finnhub returned %s for %s", resp.status_code, ticker)
                return [], []

            items = resp.json()
            if not isinstance(items, list):
                return [], []

            articles: list[dict] = []
            sources: list[Source] = []
            for item in items[:10]:
                dt_str = ""
                if item.get("datetime"):
                    try:
                        dt_str = datetime.fromtimestamp(item["datetime"], tz=UTC).isoformat()
                    except (ValueError, OSError):
                        dt_str = str(item["datetime"])

                articles.append({
                    "title": item.get("headline", "Untitled"),
                    "description": item.get("summary", ""),
                    "source_name": item.get("source", "Unknown"),
                    "published_utc": dt_str,
                    "url": item.get("url", ""),
                })
                if item.get("url"):
                    sources.append(Source(
                        title=item.get("headline", "Untitled"),
                        url=item["url"],
                        source_type="News Article (Finnhub)",
                        date=dt_str,
                    ))

            return articles, sources

    # ------------------------------------------------------------------
    # NewsAPI (fallback)
    # ------------------------------------------------------------------

    async def _fetch_newsapi(
        self, ticker: str, api_key: str
    ) -> tuple[list[dict], list[Source]]:
        """Fetch from ``GET https://newsapi.org/v2/everything``."""
        params = {
            "q": ticker,
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": 10,
            "apiKey": api_key,
        }

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(NEWS_API_URL, params=params)
            if resp.status_code != 200:
                logger.warning("NewsAPI returned %s", resp.status_code)
                return [], []

            data = resp.json()
            articles = data.get("articles", [])

            sources = [
                Source(
                    title=a.get("title", "Untitled"),
                    url=a.get("url", ""),
                    source_type="News Article",
                    date=a.get("publishedAt"),
                )
                for a in articles
                if a.get("url")
            ]

            return articles, sources
