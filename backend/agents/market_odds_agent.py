"""MarketOddsAgent — fetches prediction market signals from Polymarket CLOB API."""
from __future__ import annotations

import logging

import httpx

from backend.agents.base import BaseAgent, EventCallback
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

CLOB_BASE = "https://clob.polymarket.com"
GAMMA_BASE = "https://gamma-api.polymarket.com"


class MarketOddsAgent(BaseAgent):
    """Pure data-retrieval agent — fetches Polymarket prediction markets.

    No LLM call needed. The Polymarket CLOB API is fully public with no
    authentication required. Searches for markets related to the company
    or broader macro events that could affect the stock.
    """

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        company_name = ""
        if state.get("market_snapshot"):
            company_name = state["market_snapshot"].get("company_name", "")
        if not company_name:
            company_name = ticker

        await self.emit_running(f"Fetching prediction market signals for {ticker}")

        try:
            signals = await self._fetch_markets(ticker, company_name)
            state["polymarket_signals"] = signals

            if signals:
                await self.emit_done(
                    f"Found {len(signals)} active prediction markets for {ticker}"
                )
            else:
                # Try broader macro searches
                macro_signals = await self._fetch_macro_markets()
                state["polymarket_signals"] = macro_signals
                await self.emit_done(
                    f"No company-specific markets found; loaded {len(macro_signals)} macro signals"
                )

        except Exception as exc:
            logger.exception("MarketOddsAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            state["polymarket_signals"] = []

        return state

    async def _fetch_markets(self, ticker: str, company_name: str) -> list[dict]:
        """Search Polymarket for markets related to the company."""
        all_signals: list[dict] = []

        # Search queries: ticker, company name, and simplified name
        search_terms = [ticker]
        if company_name and company_name != ticker:
            search_terms.append(company_name)
            # Try first word of company name (e.g. "NVIDIA" from "NVIDIA Corporation")
            first_word = company_name.split()[0] if company_name else ""
            if first_word and first_word != company_name:
                search_terms.append(first_word)

        seen_ids: set[str] = set()

        for term in search_terms:
            results = await self._search_gamma(term)
            for market in results:
                market_id = market.get("id", market.get("condition_id", ""))
                if market_id and market_id not in seen_ids:
                    seen_ids.add(market_id)
                    signal = self._parse_market(market)
                    if signal:
                        all_signals.append(signal)

        return all_signals[:5]  # Cap at 5 signals

    async def _fetch_macro_markets(self) -> list[dict]:
        """Fetch broad macro markets (Fed policy, market events)."""
        macro_queries = ["Federal Reserve rate", "stock market", "recession"]
        all_signals: list[dict] = []
        seen_ids: set[str] = set()

        for query in macro_queries:
            results = await self._search_gamma(query)
            for market in results[:2]:
                market_id = market.get("id", market.get("condition_id", ""))
                if market_id and market_id not in seen_ids:
                    seen_ids.add(market_id)
                    signal = self._parse_market(market)
                    if signal:
                        all_signals.append(signal)

        return all_signals[:3]

    async def _search_gamma(self, query: str) -> list[dict]:
        """Search via Polymarket's Gamma API (more reliable for search)."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    f"{GAMMA_BASE}/markets",
                    params={"slug_size": "5", "limit": "5", "active": "true", "closed": "false", "q": query},
                )
                if resp.status_code != 200:
                    logger.warning("Gamma API returned %s for query: %s", resp.status_code, query)
                    return []
                data = resp.json()
                return data if isinstance(data, list) else []
        except Exception as exc:
            logger.warning("Gamma API search failed for '%s': %s", query, exc)
            return []

    def _parse_market(self, market: dict) -> dict | None:
        """Parse a Polymarket market into a signal dict."""
        question = market.get("question", "")
        if not question:
            return None

        # Extract probability from outcomes/tokens
        yes_price = 0.5  # default
        outcomes = market.get("outcomes", [])
        if outcomes and isinstance(outcomes, list):
            # Gamma API returns outcomes as strings with prices in outcomePrices
            prices = market.get("outcomePrices", "")
            if isinstance(prices, str) and prices:
                try:
                    import json
                    price_list = json.loads(prices)
                    if price_list:
                        yes_price = float(price_list[0])
                except (ValueError, IndexError):
                    pass
            elif isinstance(prices, list) and prices:
                try:
                    yes_price = float(prices[0])
                except (ValueError, IndexError):
                    pass

        # Volume
        volume = 0.0
        vol_raw = market.get("volume", market.get("volumeNum", 0))
        try:
            volume = float(vol_raw)
        except (ValueError, TypeError):
            pass

        end_date = market.get("endDate", market.get("end_date_iso", ""))

        return {
            "question": question,
            "yes_price": round(yes_price, 2),
            "volume_usd": round(volume, 2),
            "end_date": end_date or "",
            "divergence": None,
            "divergence_flag": "",
        }
