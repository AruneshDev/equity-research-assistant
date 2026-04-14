"""SynthesisAgent — combines fundamental + news + market data into a professional research memo."""
from __future__ import annotations

import json
import logging

from backend.agents.base import BaseAgent, EventCallback
from backend.models.schemas import (
    CatalystRisk,
    Confidence,
    KeyStatistics,
    MemoSection,
    PolymarketSignal,
    ResearchMemo,
    Source,
    ValuationComparison,
)
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

SYNTHESIS_SYSTEM = """You are a senior equity research analyst at a top-tier investment bank.
Produce a professional sell-side equity research memo in STRICT JSON format.

Required JSON schema:
{
  "company_name": "<string>",
  "investment_thesis": "<1-2 sentence thesis statement — bullish, bearish, or neutral>",
  "summary": "<3-4 sentence executive summary covering key findings>",
  "sections": [
    {
      "heading": "<section title>",
      "body": "<detailed analysis with specific numbers and citations [n]>",
      "confidence": "high" | "medium" | "low",
      "citation_indices": [1, 2, 3]
    }
  ],
  "catalysts": [
    {
      "description": "<catalyst description>",
      "category": "<e.g. product, regulatory, macro, competitive>",
      "probability": "high" | "medium" | "low",
      "impact": "high" | "medium" | "low"
    }
  ],
  "risks": [
    {
      "description": "<risk description>",
      "category": "<e.g. regulatory, competitive, execution, macro>",
      "probability": "high" | "medium" | "low",
      "impact": "high" | "medium" | "low"
    }
  ],
  "overall_confidence": "high" | "medium" | "low",
  "methodology_note": "<1-2 sentences on data sources and limitations>"
}

Required sections (in order):
1. Financial Performance — revenue trends, margins, profitability with YoY/QoQ growth rates
2. Competitive Position — market share, competitive advantages/moats, peer comparison
3. Valuation Analysis — current multiples vs. peers and historical range, fair value assessment
4. Growth Outlook — forward catalysts, TAM expansion, management guidance
5. Recent Developments — latest news, earnings, analyst actions

Rules:
- Reference sources by [n] index numbers matching the SOURCE REGISTRY below
- Every claim MUST be grounded in the provided data — do NOT invent numbers
- Include specific dollar amounts, percentages, and growth rates where available
- Confidence = "high" only when multiple data points corroborate from different sources
- Confidence = "low" when data is sparse or from a single unverified source
- Return ONLY valid JSON — no markdown fences, no commentary outside JSON"""


class SynthesisAgent(BaseAgent):
    """Combines fundamental, news, and market data into a professional ResearchMemo."""

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        await self.emit_running(f"Synthesising professional research memo for {ticker}")

        try:
            user_prompt, all_sources = self._build_prompt(state)

            raw = await self._provider.complete(
                system=SYNTHESIS_SYSTEM,
                user=user_prompt,
            )

            memo = self._parse_memo(raw, state, all_sources)
            state["memo"] = memo.model_dump(mode="json")
            await self.emit_done(f"Research memo complete for {ticker}")

        except Exception as exc:
            logger.exception("SynthesisAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            state["memo"] = self._fallback_memo(state).model_dump(mode="json")

        return state

    def _build_prompt(self, state: dict) -> tuple[str, list[Source]]:
        """Build the user prompt with all available data and a numbered source registry."""
        parts = [f"Ticker: {state['ticker']}\n"]

        # Market data
        snapshot = state.get("market_snapshot")
        if snapshot:
            parts.append("=== MARKET DATA ===")
            parts.append(f"Price: ${snapshot.get('price', 'N/A')}")
            parts.append(f"Market Cap: ${snapshot.get('market_cap', 'N/A'):,.0f}" if snapshot.get('market_cap') else "Market Cap: N/A")
            parts.append(f"P/E Ratio: {snapshot.get('pe_ratio', 'N/A')}")
            parts.append(f"P/B Ratio: {snapshot.get('pb_ratio', 'N/A')}")
            parts.append(f"Beta: {snapshot.get('beta', 'N/A')}")
            parts.append(f"EPS (TTM): {snapshot.get('eps_ttm', 'N/A')}")
            parts.append(f"Dividend Yield: {snapshot.get('dividend_yield', 'N/A')}")
            parts.append(f"52-Week Range: ${snapshot.get('fifty_two_week_low', 'N/A')} - ${snapshot.get('fifty_two_week_high', 'N/A')}")
            parts.append(f"Sector: {snapshot.get('sector', 'N/A')}")
            parts.append(f"Industry: {snapshot.get('industry', 'N/A')}")
            parts.append("")

            # Peer data
            peers = state.get("peer_snapshots", [])
            if peers:
                parts.append("=== PEER COMPARISON ===")
                for p in peers:
                    parts.append(
                        f"  {p.get('ticker', '?')}: P/E={p.get('pe_ratio', 'N/A')}, "
                        f"P/B={p.get('pb_ratio', 'N/A')}, "
                        f"MCap=${p.get('market_cap', 0):,.0f}" if p.get('market_cap') else
                        f"  {p.get('ticker', '?')}: P/E={p.get('pe_ratio', 'N/A')}, "
                        f"P/B={p.get('pb_ratio', 'N/A')}"
                    )
                parts.append("")

        # Fundamental analysis
        if state.get("fundamental_summary"):
            parts.append(f"=== FUNDAMENTAL ANALYSIS ===\n{state['fundamental_summary']}\n")

        # News analysis
        if state.get("news_summary"):
            parts.append(f"=== NEWS ANALYSIS ===\n{state['news_summary']}\n")

        # Catalysts
        if state.get("catalysts"):
            parts.append("=== IDENTIFIED CATALYSTS ===\n" + "\n".join(f"- {c}" for c in state["catalysts"]) + "\n")

        # Polymarket prediction market signals
        poly_signals = state.get("polymarket_signals", [])
        if poly_signals:
            parts.append("=== PREDICTION MARKET SIGNALS (Polymarket) ===")
            for sig in poly_signals:
                pct = sig.get("yes_price", 0.5) * 100
                vol = sig.get("volume_usd", 0)
                parts.append(f"- \"{sig.get('question', '?')}\" — {pct:.0f}% YES (${vol:,.0f} volume)")
            parts.append("Use these crowd-sourced probabilities to weight risk factors and catalysts.\n")

        # Build numbered source registry
        all_sources: list[Source] = []
        for key in ("fundamental_sources", "news_sources"):
            for s in state.get(key, []):
                if isinstance(s, dict):
                    all_sources.append(Source(**s))
                elif isinstance(s, Source):
                    all_sources.append(s)

        # Deduplicate by URL
        seen_urls: set[str] = set()
        deduped_sources: list[Source] = []
        for src in all_sources:
            if src.url not in seen_urls:
                seen_urls.add(src.url)
                deduped_sources.append(src)
        all_sources = deduped_sources

        if all_sources:
            parts.append("=== SOURCE REGISTRY ===")
            for i, src in enumerate(all_sources, 1):
                date_str = f" ({src.date})" if src.date else ""
                parts.append(f"[{i}] {src.title} — {src.source_type}{date_str} — {src.url}")
            parts.append("")

        return "\n".join(parts), all_sources

    def _parse_memo(self, raw: str, state: dict, all_sources: list[Source]) -> ResearchMemo:
        """Parse the LLM's JSON output into a ResearchMemo."""
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        if text.startswith("json"):
            text = text[4:].strip()

        logger.debug("SynthesisAgent raw LLM output (first 500 chars): %s", text[:500])
        data = _parse_json_lenient(text)

        # Build key statistics from market snapshot
        key_stats = None
        snapshot = state.get("market_snapshot")
        if snapshot:
            key_stats = KeyStatistics(
                price=snapshot.get("price"),
                market_cap=snapshot.get("market_cap"),
                market_cap_fmt=_format_market_cap(snapshot.get("market_cap")),
                pe_ratio=snapshot.get("pe_ratio"),
                pb_ratio=snapshot.get("pb_ratio"),
                ev_ebitda=snapshot.get("ev_ebitda"),
                dividend_yield=snapshot.get("dividend_yield"),
                fifty_two_week_high=snapshot.get("fifty_two_week_high"),
                fifty_two_week_low=snapshot.get("fifty_two_week_low"),
                avg_volume=snapshot.get("avg_volume"),
                beta=snapshot.get("beta"),
                sector=snapshot.get("sector", ""),
                industry=snapshot.get("industry", ""),
                revenue_ttm=snapshot.get("revenue_ttm"),
                eps_ttm=snapshot.get("eps_ttm"),
            )

        # Build valuation peers
        valuation_peers: list[ValuationComparison] = []
        for p in state.get("peer_snapshots", []):
            valuation_peers.append(ValuationComparison(
                ticker=p.get("ticker", ""),
                company_name=p.get("company_name", ""),
                pe_ratio=p.get("pe_ratio"),
                pb_ratio=p.get("pb_ratio"),
                ev_ebitda=p.get("ev_ebitda"),
                market_cap_fmt=_format_market_cap(p.get("market_cap")),
            ))

        # Parse sections
        sections = []
        for s in data.get("sections", []):
            sections.append(MemoSection(
                heading=s.get("heading", "Untitled"),
                body=s.get("body", ""),
                confidence=Confidence(s.get("confidence", "medium")),
                citation_indices=s.get("citation_indices", []),
                sources=[all_sources[i - 1] for i in s.get("citation_indices", [])
                         if 0 < i <= len(all_sources)],
            ))

        # Parse catalysts
        catalysts = []
        for c in data.get("catalysts", []):
            if isinstance(c, str):
                catalysts.append(CatalystRisk(description=c))
            elif isinstance(c, dict):
                catalysts.append(CatalystRisk(
                    description=c.get("description", ""),
                    category=c.get("category", ""),
                    probability=c.get("probability", ""),
                    impact=c.get("impact", ""),
                ))

        # Parse risks
        risks = []
        for r in data.get("risks", []):
            if isinstance(r, str):
                risks.append(CatalystRisk(description=r))
            elif isinstance(r, dict):
                risks.append(CatalystRisk(
                    description=r.get("description", ""),
                    category=r.get("category", ""),
                    probability=r.get("probability", ""),
                    impact=r.get("impact", ""),
                ))

        # Parse Polymarket signals
        poly_signals: list[PolymarketSignal] = []
        for sig in state.get("polymarket_signals", []):
            poly_signals.append(PolymarketSignal(
                question=sig.get("question", ""),
                yes_price=sig.get("yes_price", 0.5),
                volume_usd=sig.get("volume_usd", 0),
                end_date=sig.get("end_date", ""),
                divergence=sig.get("divergence"),
                divergence_flag=sig.get("divergence_flag", ""),
            ))

        return ResearchMemo(
            ticker=state["ticker"],
            company_name=data.get("company_name", state["ticker"]),
            provider=state.get("provider", "unknown"),
            investment_thesis=data.get("investment_thesis", ""),
            summary=data.get("summary", "No summary available."),
            key_statistics=key_stats,
            sections=sections,
            valuation_peers=valuation_peers,
            catalysts=catalysts,
            risks=risks,
            polymarket_signals=poly_signals,
            sources=all_sources,
            overall_confidence=Confidence(data.get("overall_confidence", "medium")),
            methodology_note=data.get("methodology_note", ""),
        )

    def _fallback_memo(self, state: dict) -> ResearchMemo:
        """Produce a minimal memo when synthesis fails."""
        return ResearchMemo(
            ticker=state["ticker"],
            company_name=state["ticker"],
            provider=state.get("provider", "unknown"),
            summary="Synthesis failed — see individual agent outputs below.",
            sections=[
                MemoSection(
                    heading="Fundamental Analysis",
                    body=state.get("fundamental_summary", "Not available"),
                    confidence=Confidence.LOW,
                ),
                MemoSection(
                    heading="News Analysis",
                    body=state.get("news_summary", "Not available"),
                    confidence=Confidence.LOW,
                ),
            ],
            catalysts=[],
            risks=[CatalystRisk(description="Synthesis agent failed — review raw data", category="system")],
            overall_confidence=Confidence.LOW,
        )


def _parse_json_lenient(text: str) -> dict:
    """Try to parse JSON, applying common fixes for LLM output quirks."""
    import re

    # First try strict parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fix 1: Remove trailing commas before } or ]
    fixed = re.sub(r",\s*([}\]])", r"\1", text)
    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        pass

    # Fix 2: Try to extract just the JSON object from surrounding text
    # Find the first { and last } — the LLM often wraps JSON in commentary
    first_brace = fixed.find("{")
    last_brace = fixed.rfind("}")
    if first_brace >= 0 and last_brace > first_brace:
        candidate = fixed[first_brace: last_brace + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            # Try removing trailing commas again on the extracted portion
            candidate_clean = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                return json.loads(candidate_clean)
            except json.JSONDecodeError:
                pass

    # Fix 3: Try to fix unescaped control characters in string values
    # Replace literal newlines/tabs inside JSON strings
    fixed3 = re.sub(r'(?<!\\)\n', r'\\n', fixed)
    fixed3 = re.sub(r'(?<!\\)\t', r'\\t', fixed3)
    try:
        return json.loads(fixed3)
    except json.JSONDecodeError:
        pass

    # Fix 4: Extract from first { to end, try progressively shorter
    if first_brace >= 0:
        depth = 0
        for i in range(first_brace, len(fixed)):
            if fixed[i] == "{":
                depth += 1
            elif fixed[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(fixed[first_brace: i + 1])
                    except json.JSONDecodeError:
                        break

    # Log the problematic output for debugging
    logger.error("JSON parse failed. Raw output (first 1000 chars): %s", text[:1000])

    # Give up — raise with original text for debugging
    raise json.JSONDecodeError("Could not parse LLM JSON output after repair attempts", text, 0)


def _format_market_cap(value: float | None) -> str:
    if value is None:
        return ""
    if value >= 1e12:
        return f"${value / 1e12:.1f}T"
    if value >= 1e9:
        return f"${value / 1e9:.1f}B"
    if value >= 1e6:
        return f"${value / 1e6:.0f}M"
    return f"${value:,.0f}"
