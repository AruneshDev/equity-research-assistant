"""FundamentalAgent — SEC EDGAR retrieval + web search + LLM extraction."""
from __future__ import annotations

import logging
from datetime import UTC, datetime

import httpx

from backend.agents.base import BaseAgent, EventCallback
from backend.config import get_settings
from backend.models.schemas import Source
from backend.providers.base import LLMProvider
from backend.tools import web_search

logger = logging.getLogger(__name__)

SEC_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index?q={ticker}&dateRange=custom&startdt=2024-01-01&forms=10-K,10-Q"
SEC_FILING_URL = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-K&dateb=&owner=include&count=5&search_text=&action=getcompany"
COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"

EXTRACTION_SYSTEM = """You are a senior equity research analyst. Given the financial data below
(SEC filings and supplementary web research), extract a concise fundamental analysis covering:
1. Revenue and revenue growth trends (YoY, QoQ)
2. Profit margins (gross, operating, net) and trends
3. Key balance sheet items (cash, debt, equity)
4. Cash flow highlights
5. Recent earnings results and management guidance
6. Analyst consensus estimates if available

Be specific with numbers. Cite the filing period and data source. Keep it under 600 words."""


class FundamentalAgent(BaseAgent):
    """Retrieves SEC EDGAR filings and uses the LLM to extract fundamentals."""

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        await self.emit_running(f"Fetching SEC filings for {ticker}")

        try:
            filing_text, sources = await self._fetch_filings(ticker)
            state["filing_text"] = filing_text
            state["fundamental_sources"] = [s.model_dump() for s in sources]

            # Supplement with web search for recent earnings & estimates
            settings = get_settings()
            web_context = ""
            if settings.tavily_api_key:
                await self.emit_running("Searching web for earnings & analyst estimates")
                company_name = state.get("market_snapshot", {}).get("company_name", ticker) if state.get("market_snapshot") else ticker
                year = datetime.now(UTC).year
                search_results = await web_search.search_multiple(
                    queries=[
                        f"{company_name} {ticker} latest earnings results {year}",
                        f"{company_name} {ticker} analyst estimates consensus",
                    ],
                    api_key=settings.tavily_api_key,
                    max_results_per_query=3,
                )
                for r in search_results:
                    sources.append(Source(
                        title=r.title,
                        url=r.url,
                        source_type="Web Search",
                        date=r.published_date,
                    ))
                    web_context += f"\n\n--- Web: {r.title} ---\n{r.snippet}"

                state["fundamental_sources"] = [s.model_dump() for s in sources]

            if not filing_text and not web_context:
                await self.emit_done("No SEC filings or web data found — skipping extraction")
                state["fundamental_summary"] = f"No recent SEC filings found for {ticker}."
                return state

            await self.emit_running("Extracting fundamental data via LLM")
            user_prompt = f"Ticker: {ticker}\n\n"
            if filing_text:
                user_prompt += f"=== SEC FILING DATA ===\n{filing_text[:12000]}\n\n"
            if web_context:
                user_prompt += f"=== SUPPLEMENTARY WEB RESEARCH ===\n{web_context[:6000]}\n"

            summary = await self._provider.complete(
                system=EXTRACTION_SYSTEM,
                user=user_prompt,
            )
            state["fundamental_summary"] = summary
            await self.emit_done(f"Fundamental analysis complete for {ticker}")

        except Exception as exc:
            logger.exception("FundamentalAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            state["fundamental_summary"] = f"Error retrieving fundamentals: {exc}"

        return state

    async def _fetch_filings(self, ticker: str) -> tuple[str, list[Source]]:
        """Fetch recent filing data from SEC EDGAR."""
        headers = {"User-Agent": "equity-research-assistant research@example.com"}
        sources: list[Source] = []
        text_parts: list[str] = []

        async with httpx.AsyncClient(timeout=15, headers=headers) as client:
            # Try company facts (XBRL) first — more structured
            cik = await self._resolve_cik(client, ticker)
            if cik:
                try:
                    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        data = resp.json()
                        entity_name = data.get("entityName", ticker)
                        facts = data.get("facts", {})

                        # Extract US-GAAP facts
                        us_gaap = facts.get("us-gaap", {})
                        for concept in [
                            "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                            "NetIncomeLoss", "GrossProfit", "OperatingIncomeLoss",
                            "CashAndCashEquivalentsAtCarryingValue",
                            "LongTermDebt", "StockholdersEquity",
                            "NetCashProvidedByUsedInOperatingActivities",
                        ]:
                            if concept in us_gaap:
                                units = us_gaap[concept].get("units", {})
                                usd = units.get("USD", [])
                                if usd:
                                    recent = sorted(usd, key=lambda x: x.get("end", ""), reverse=True)[:4]
                                    for item in recent:
                                        text_parts.append(
                                            f"{concept}: {item.get('val', 'N/A')} "
                                            f"(period: {item.get('start', '?')} to {item.get('end', '?')}, "
                                            f"form: {item.get('form', '?')})"
                                        )

                        sources.append(Source(
                            title=f"{entity_name} SEC XBRL Facts",
                            url=url,
                            source_type="SEC Filing",
                        ))
                except Exception as exc:
                    logger.warning("XBRL fetch failed for %s: %s", ticker, exc)

            # Fallback: full-text search
            if not text_parts:
                try:
                    search_url = f"https://efts.sec.gov/LATEST/search-index?q=%22{ticker}%22&forms=10-K,10-Q&dateRange=custom&startdt=2024-01-01"
                    resp = await client.get(search_url)
                    if resp.status_code == 200:
                        text_parts.append(f"SEC full-text search results for {ticker}: (limited data available)")
                        sources.append(Source(
                            title=f"{ticker} SEC Filing Search",
                            url=f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-K",
                            source_type="SEC Filing",
                        ))
                except Exception:
                    pass

        return "\n".join(text_parts), sources

    async def _resolve_cik(self, client: httpx.AsyncClient, ticker: str) -> str | None:
        """Resolve a ticker to a zero-padded CIK number."""
        try:
            resp = await client.get(COMPANY_TICKERS_URL)
            if resp.status_code != 200:
                return None
            data = resp.json()
            for entry in data.values():
                if entry.get("ticker", "").upper() == ticker.upper():
                    return str(entry["cik_str"]).zfill(10)
        except Exception as exc:
            logger.warning("CIK resolution failed for %s: %s", ticker, exc)
        return None
