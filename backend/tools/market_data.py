"""Financial Modeling Prep (FMP) market data wrapper — uses the /stable/ API."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

FMP_STABLE = "https://financialmodelingprep.com/stable"


@dataclass
class MarketSnapshot:
    """Real-time market data for a single ticker."""
    ticker: str = ""
    company_name: str = ""
    price: float | None = None
    market_cap: float | None = None
    pe_ratio: float | None = None
    pb_ratio: float | None = None
    ev_ebitda: float | None = None
    dividend_yield: float | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    avg_volume: int | None = None
    beta: float | None = None
    sector: str = ""
    industry: str = ""
    exchange: str = ""
    revenue_ttm: float | None = None
    eps_ttm: float | None = None
    peers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "company_name": self.company_name,
            "price": self.price,
            "market_cap": self.market_cap,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio,
            "ev_ebitda": self.ev_ebitda,
            "dividend_yield": self.dividend_yield,
            "fifty_two_week_high": self.fifty_two_week_high,
            "fifty_two_week_low": self.fifty_two_week_low,
            "avg_volume": self.avg_volume,
            "beta": self.beta,
            "sector": self.sector,
            "industry": self.industry,
            "exchange": self.exchange,
            "revenue_ttm": self.revenue_ttm,
            "eps_ttm": self.eps_ttm,
            "peers": self.peers,
        }


async def get_snapshot(ticker: str, api_key: str) -> MarketSnapshot | None:
    """Fetch a market snapshot from FMP's stable API.

    Uses /stable/profile for core data and /stable/ratios-ttm for valuation.
    Returns None if the API key is missing or the request fails.
    """
    if not api_key:
        logger.warning("No FMP API key configured — skipping market data")
        return None

    sym = ticker.upper()
    params = {"symbol": sym, "apikey": api_key}

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # 1. Company profile
            resp = await client.get(f"{FMP_STABLE}/profile", params=params)
            if resp.status_code != 200:
                logger.warning("FMP profile returned %s for %s", resp.status_code, sym)
                return None

            data = resp.json()
            if not data or not isinstance(data, list):
                return None

            profile = data[0]

            # Parse 52-week range "189.81-288.62"
            range_str = profile.get("range", "")
            low, high = None, None
            if range_str and "-" in range_str:
                parts = range_str.split("-")
                low = _float(parts[0].strip())
                high = _float(parts[-1].strip())

            # 2. TTM ratios for P/E, P/B, EV/EBITDA
            pe, pb, ev_ebitda, eps = None, None, None, None
            try:
                ratios_resp = await client.get(f"{FMP_STABLE}/ratios-ttm", params=params)
                if ratios_resp.status_code == 200:
                    ratios_data = ratios_resp.json()
                    if ratios_data and isinstance(ratios_data, list):
                        r = ratios_data[0]
                        pe = _float(r.get("peRatioTTM"))
                        pb = _float(r.get("priceToBookRatioTTM"))
                        ev_ebitda = _float(r.get("enterpriseValueOverEBITDATTM"))
                        eps = _float(r.get("epsTTM"))
            except Exception as exc:
                logger.warning("FMP ratios-ttm failed for %s: %s", sym, exc)

            # 3. Peers
            peers: list[str] = []
            try:
                peers_resp = await client.get(f"{FMP_STABLE}/stock-peers", params=params)
                if peers_resp.status_code == 200:
                    peers_data = peers_resp.json()
                    if peers_data and isinstance(peers_data, list):
                        peers = [p.get("symbol", "") for p in peers_data if p.get("symbol")][:6]
            except Exception as exc:
                logger.warning("FMP peers fetch failed for %s: %s", sym, exc)

            return MarketSnapshot(
                ticker=sym,
                company_name=profile.get("companyName", sym),
                price=_float(profile.get("price")),
                market_cap=_float(profile.get("marketCap") or profile.get("mktCap")),
                pe_ratio=pe,
                pb_ratio=pb,
                ev_ebitda=ev_ebitda,
                dividend_yield=_float(profile.get("lastDividend") or profile.get("lastDiv")),
                fifty_two_week_high=high,
                fifty_two_week_low=low,
                avg_volume=_int(profile.get("averageVolume") or profile.get("volAvg")),
                beta=_float(profile.get("beta")),
                sector=profile.get("sector", ""),
                industry=profile.get("industry", ""),
                exchange=profile.get("exchange", ""),
                revenue_ttm=None,
                eps_ttm=eps,
                peers=peers,
            )

    except Exception as exc:
        logger.warning("FMP snapshot failed for %s: %s", sym, exc)
        return None


async def get_peer_snapshots(
    peers: list[str], api_key: str, max_peers: int = 4
) -> list[MarketSnapshot]:
    """Fetch snapshots for peer companies."""
    results: list[MarketSnapshot] = []
    for peer in peers[:max_peers]:
        snap = await get_snapshot(peer, api_key)
        if snap:
            results.append(snap)
    return results


def _float(val) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _int(val) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None
