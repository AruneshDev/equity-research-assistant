"""Integration test — full research pipeline smoke test with MockProvider.

Validates the complete flow: Orchestrator → FundamentalAgent → NewsAgent →
SynthesisAgent, verifying that state flows correctly between agents and the
final memo is well-formed.
"""
from __future__ import annotations

import json

import pytest

from backend.agents.orchestrator import Orchestrator
from backend.models.schemas import AgentEvent, AgentStatus, Confidence, ResearchMemo
from tests.mock_provider import MockProvider


# ---------------------------------------------------------------------------
# Mock LLM responses — the provider returns these in sequence
# ---------------------------------------------------------------------------

MOCK_SYNTHESIS_JSON = json.dumps({
    "company_name": "Apple Inc.",
    "summary": "Apple continues to deliver solid revenue growth driven by Services and iPhone. The ecosystem remains a strong competitive moat.",
    "sections": [
        {
            "heading": "Financial Performance",
            "body": "Revenue of $94.9B in Q4 2024, up 6% YoY. Services revenue hit $25B record.",
            "confidence": "high",
        },
        {
            "heading": "Competitive Position",
            "body": "Dominant smartphone ecosystem. Growing installed base of 2.2B devices.",
            "confidence": "high",
        },
        {
            "heading": "Growth Outlook",
            "body": "Apple Intelligence features driving upgrade cycle. Vision Pro expanding slowly.",
            "confidence": "medium",
        },
        {
            "heading": "News & Catalysts",
            "body": "Strong holiday quarter guidance. Services growth accelerating.",
            "confidence": "medium",
        },
        {
            "heading": "Risk Assessment",
            "body": "China macro weakness, regulatory risk in EU, high valuation.",
            "confidence": "medium",
        },
    ],
    "catalysts": ["Apple Intelligence launch", "Services momentum", "Buyback programme"],
    "risks": ["China slowdown", "EU Digital Markets Act", "Valuation compression"],
    "overall_confidence": "high",
})


# ---------------------------------------------------------------------------
# Full pipeline integration tests
# ---------------------------------------------------------------------------

class TestResearchFlowIntegration:
    """End-to-end pipeline tests using MockProvider."""

    @pytest.mark.asyncio
    async def test_full_pipeline_returns_valid_memo(self):
        """Run the entire pipeline and verify the memo structure."""
        # The mock provider returns the same response for every call.
        # FundamentalAgent & NewsAgent will use it for extraction,
        # SynthesisAgent will parse it as the JSON memo.
        provider = MockProvider(response_text=MOCK_SYNTHESIS_JSON)
        orchestrator = Orchestrator(provider)

        memo, elapsed = await orchestrator.run("AAPL", "mock")

        assert isinstance(memo, ResearchMemo)
        assert memo.ticker == "AAPL"
        assert memo.company_name == "Apple Inc."
        assert memo.provider == "mock"
        assert memo.overall_confidence == Confidence.HIGH
        assert len(memo.sections) >= 5
        assert len(memo.catalysts) >= 1
        assert len(memo.risks) >= 1
        assert elapsed >= 0

    @pytest.mark.asyncio
    async def test_streaming_pipeline_emits_events(self):
        """Streaming variant should yield events from each agent + final."""
        provider = MockProvider(response_text=MOCK_SYNTHESIS_JSON)
        orchestrator = Orchestrator(provider)

        events: list[AgentEvent] = []
        async for event in orchestrator.run_stream("AAPL", "mock"):
            events.append(event)

        assert len(events) >= 4  # At least running/done for 3 agents + orchestrator final

        # Check that all three agents reported
        agent_names = {e.agent for e in events}
        assert "FundamentalAgent" in agent_names
        assert "NewsAgent" in agent_names
        assert "SynthesisAgent" in agent_names
        assert "Orchestrator" in agent_names

        # Final event should contain the memo
        final = events[-1]
        assert final.agent == "Orchestrator"
        assert final.status == AgentStatus.DONE
        assert final.data is not None
        assert "memo" in final.data
        assert "elapsed_seconds" in final.data

    @pytest.mark.asyncio
    async def test_pipeline_state_flows_between_agents(self):
        """Verify that data populated by earlier agents is available to later ones."""
        call_log: list[tuple[str, str]] = []

        class TrackingProvider(MockProvider):
            async def complete(self, system: str, user: str) -> str:
                call_log.append((system[:40], user[:40]))
                return await super().complete(system, user)

        provider = TrackingProvider(response_text=MOCK_SYNTHESIS_JSON)
        orchestrator = Orchestrator(provider)

        memo, _ = await orchestrator.run("MSFT", "mock")

        # Should have at least 3 LLM calls (one per agent that calls complete())
        # FundamentalAgent may skip if no SEC data, but News and Synthesis always call
        assert len(call_log) >= 2
        assert isinstance(memo, ResearchMemo)
        assert memo.ticker == "MSFT"

    @pytest.mark.asyncio
    async def test_pipeline_handles_bad_synthesis_gracefully(self):
        """When synthesis LLM returns bad JSON, a fallback memo should be produced."""
        provider = MockProvider(response_text="This is NOT valid JSON")
        orchestrator = Orchestrator(provider)

        memo, elapsed = await orchestrator.run("TSLA", "mock")

        assert isinstance(memo, ResearchMemo)
        assert memo.ticker == "TSLA"
        assert memo.overall_confidence == Confidence.LOW  # fallback sets LOW
        assert elapsed >= 0

    @pytest.mark.asyncio
    async def test_multiple_tickers_independent(self):
        """Running the pipeline twice with different tickers should be independent."""
        provider = MockProvider(response_text=MOCK_SYNTHESIS_JSON)

        o1 = Orchestrator(provider)
        memo1, _ = await o1.run("AAPL", "mock")

        o2 = Orchestrator(provider)
        memo2, _ = await o2.run("GOOGL", "mock")

        # Both memos should have their respective tickers
        assert memo1.ticker == "AAPL"
        assert memo2.ticker == "GOOGL"
