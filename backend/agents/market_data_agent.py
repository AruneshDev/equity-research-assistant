"""MarketDataAgent — fetches real-time price, ratios, and peer data via FMP."""
from __future__ import annotations

import logging

from backend.agents.base import BaseAgent, EventCallback
from backend.config import get_settings
from backend.providers.base import LLMProvider
from backend.tools import market_data

logger = logging.getLogger(__name__)


class MarketDataAgent(BaseAgent):
    """Pure data-retrieval agent — no LLM call.

    Fetches current price, valuation ratios, sector/industry, and peer
    companies from Financial Modeling Prep.  Stores the result in
    ``state["market_snapshot"]`` as a dict.
    """

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        settings = get_settings()
        await self.emit_running(f"Fetching market data for {ticker}")

        try:
            snapshot = await market_data.get_snapshot(ticker, settings.fmp_api_key)

            if snapshot is None:
                await self.emit_done("No market data available (FMP key missing or request failed)")
                state["market_snapshot"] = None
                return state

            state["market_snapshot"] = snapshot.to_dict()

            # Fetch peer snapshots for valuation comparison
            if snapshot.peers:
                peer_snaps = await market_data.get_peer_snapshots(
                    snapshot.peers, settings.fmp_api_key, max_peers=4
                )
                state["peer_snapshots"] = [p.to_dict() for p in peer_snaps]
            else:
                state["peer_snapshots"] = []

            price_str = f"${snapshot.price:.2f}" if snapshot.price else "N/A"
            mcap_str = _format_market_cap(snapshot.market_cap) if snapshot.market_cap else "N/A"
            await self.emit_done(
                f"Market data loaded: {ticker} @ {price_str}, MCap {mcap_str}, "
                f"{len(state.get('peer_snapshots', []))} peers"
            )

        except Exception as exc:
            logger.exception("MarketDataAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            state["market_snapshot"] = None
            state["peer_snapshots"] = []

        return state


def _format_market_cap(value: float | None) -> str:
    if value is None:
        return "N/A"
    if value >= 1e12:
        return f"${value / 1e12:.1f}T"
    if value >= 1e9:
        return f"${value / 1e9:.1f}B"
    if value >= 1e6:
        return f"${value / 1e6:.0f}M"
    return f"${value:,.0f}"
