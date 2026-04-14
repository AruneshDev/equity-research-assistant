"""Orchestrator — linear pipeline: MarketDataAgent → FundamentalAgent → NewsAgent → MarketOddsAgent → SynthesisAgent."""
from __future__ import annotations

import logging
import time
from typing import AsyncIterator

from backend.agents.base import EventCallback
from backend.agents.fundamental_agent import FundamentalAgent
from backend.agents.market_data_agent import MarketDataAgent
from backend.agents.market_odds_agent import MarketOddsAgent
from backend.agents.news_agent import NewsAgent
from backend.agents.synthesis_agent import SynthesisAgent
from backend.models.schemas import AgentEvent, ResearchMemo
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)


class Orchestrator:
    """Runs the 3-agent pipeline sequentially.

    LangGraph-compatible structure: each agent reads from and writes to
    a shared state dict.
    """

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        self._provider = provider
        self._on_event = on_event

    async def run(self, ticker: str, provider_name: str) -> tuple[ResearchMemo, float]:
        """Execute the full pipeline and return (memo, elapsed_seconds)."""
        start = time.time()

        state: dict = {"ticker": ticker.upper(), "provider": provider_name}

        agents = [
            MarketDataAgent(self._provider, self._on_event),
            FundamentalAgent(self._provider, self._on_event),
            NewsAgent(self._provider, self._on_event),
            MarketOddsAgent(self._provider, self._on_event),
            SynthesisAgent(self._provider, self._on_event),
        ]

        for agent in agents:
            state = await agent.run(state)

        elapsed = round(time.time() - start, 2)

        memo_data = state.get("memo", {})
        memo = ResearchMemo(**memo_data) if isinstance(memo_data, dict) else memo_data

        return memo, elapsed

    async def run_stream(self, ticker: str, provider_name: str) -> AsyncIterator[AgentEvent]:
        """Execute the pipeline, yielding AgentEvents as they occur.

        The final event contains the completed memo in its data field.
        """
        events: list[AgentEvent] = []

        async def collect_event(event: AgentEvent) -> None:
            events.append(event)

        start = time.time()
        state: dict = {"ticker": ticker.upper(), "provider": provider_name}

        agents = [
            MarketDataAgent(self._provider, collect_event),
            FundamentalAgent(self._provider, collect_event),
            NewsAgent(self._provider, collect_event),
            MarketOddsAgent(self._provider, collect_event),
            SynthesisAgent(self._provider, collect_event),
        ]

        for agent in agents:
            state = await agent.run(state)
            # Yield all events collected during this agent's run
            while events:
                yield events.pop(0)

        elapsed = round(time.time() - start, 2)
        memo_data = state.get("memo", {})

        # Final event with the memo
        yield AgentEvent(
            agent="Orchestrator",
            status="done",  # type: ignore[arg-type]
            message=f"Pipeline complete in {elapsed}s",
            data={"memo": memo_data, "elapsed_seconds": elapsed},
        )
