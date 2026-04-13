"""SynthesisAgent — combines fundamental + news data into a structured JSON memo."""
from __future__ import annotations

import json
import logging

from backend.agents.base import BaseAgent, EventCallback
from backend.models.schemas import (
    Confidence,
    MemoSection,
    ResearchMemo,
    Source,
)
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

SYNTHESIS_SYSTEM = """You are a senior equity research analyst at a top investment bank.
Given the fundamental analysis and news analysis below, produce a structured research memo
in STRICT JSON format with the following schema:

{
  "company_name": "<string>",
  "summary": "<2-3 sentence executive summary>",
  "sections": [
    {
      "heading": "<section title>",
      "body": "<detailed analysis>",
      "confidence": "high" | "medium" | "low"
    }
  ],
  "catalysts": ["<catalyst 1>", "<catalyst 2>", ...],
  "risks": ["<risk 1>", "<risk 2>", ...],
  "overall_confidence": "high" | "medium" | "low"
}

Required sections (include at minimum):
1. Financial Performance
2. Competitive Position
3. Growth Outlook
4. News & Catalysts
5. Risk Assessment

Rules:
- Every claim must be grounded in the provided data
- Do NOT invent numbers or facts not in the input
- Confidence = "high" only when multiple data points corroborate
- Return ONLY valid JSON — no markdown, no commentary"""


class SynthesisAgent(BaseAgent):
    """Combines fundamental and news analyses into a structured ResearchMemo."""

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        super().__init__(provider, on_event)

    async def run(self, state: dict) -> dict:
        ticker = state["ticker"]
        await self.emit_running(f"Synthesising research memo for {ticker}")

        try:
            user_prompt = self._build_prompt(state)

            raw = await self._provider.complete(
                system=SYNTHESIS_SYSTEM,
                user=user_prompt,
            )

            memo = self._parse_memo(raw, state)
            state["memo"] = memo.model_dump(mode="json")
            await self.emit_done(f"Research memo complete for {ticker}")

        except Exception as exc:
            logger.exception("SynthesisAgent failed for %s", ticker)
            await self.emit_failed(str(exc))
            # Produce a fallback memo
            state["memo"] = self._fallback_memo(state).model_dump(mode="json")

        return state

    def _build_prompt(self, state: dict) -> str:
        parts = [f"Ticker: {state['ticker']}\n"]

        if state.get("fundamental_summary"):
            parts.append(f"=== FUNDAMENTAL ANALYSIS ===\n{state['fundamental_summary']}\n")

        if state.get("news_summary"):
            parts.append(f"=== NEWS ANALYSIS ===\n{state['news_summary']}\n")

        if state.get("catalysts"):
            parts.append("=== IDENTIFIED CATALYSTS ===\n" + "\n".join(f"- {c}" for c in state["catalysts"]) + "\n")

        return "\n".join(parts)

    def _parse_memo(self, raw: str, state: dict) -> ResearchMemo:
        """Parse the LLM's JSON output into a ResearchMemo."""
        # Strip markdown fences if present
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        if text.startswith("json"):
            text = text[4:].strip()

        data = json.loads(text)

        # Collect all sources
        all_sources = []
        for key in ("fundamental_sources", "news_sources"):
            for s in state.get(key, []):
                if isinstance(s, dict):
                    all_sources.append(Source(**s))
                elif isinstance(s, Source):
                    all_sources.append(s)

        sections = []
        for s in data.get("sections", []):
            sections.append(MemoSection(
                heading=s.get("heading", "Untitled"),
                body=s.get("body", ""),
                confidence=Confidence(s.get("confidence", "medium")),
                sources=all_sources,
            ))

        return ResearchMemo(
            ticker=state["ticker"],
            company_name=data.get("company_name", state["ticker"]),
            provider=state.get("provider", "unknown"),
            summary=data.get("summary", "No summary available."),
            sections=sections,
            catalysts=data.get("catalysts", state.get("catalysts", [])),
            risks=data.get("risks", []),
            overall_confidence=Confidence(data.get("overall_confidence", "medium")),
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
            catalysts=state.get("catalysts", []),
            risks=["Synthesis agent failed — review raw data"],
            overall_confidence=Confidence.LOW,
        )
