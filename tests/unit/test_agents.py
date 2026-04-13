"""Unit tests for agents + provider contract using MockProvider.

No real API calls are made — every test uses MockProvider.
"""
from __future__ import annotations

import json

import pytest

from backend.agents.fundamental_agent import FundamentalAgent
from backend.agents.news_agent import NewsAgent
from backend.agents.synthesis_agent import SynthesisAgent
from backend.agents.orchestrator import Orchestrator
from backend.models.schemas import AgentStatus, ResearchMemo
from tests.mock_provider import MockProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MOCK_FUNDAMENTAL_RESPONSE = """Revenue for Q3 2024 was $35.1 billion, up 94% year-over-year.
Gross margin expanded to 75%. Operating income was $21.9 billion.
Cash and equivalents totaled $18.3 billion. Long-term debt was $8.5 billion.
Free cash flow was $16.8 billion for the quarter.
Management guided Q4 revenue to $37.5 billion."""

MOCK_NEWS_RESPONSE = """Summary: Recent news coverage has been overwhelmingly positive.
Key catalysts:
- New Blackwell GPU architecture driving strong data centre demand
- Major cloud providers increasing capital expenditure on AI infrastructure
- Partnership with leading automaker for autonomous driving chips
Notable sentiment shifts:
- Analyst upgrades from multiple Wall Street firms"""

MOCK_SYNTHESIS_RESPONSE = json.dumps({
    "company_name": "NVIDIA Corporation",
    "summary": "NVIDIA continues to dominate the AI chip market with record revenue growth. Strong demand for data centre GPUs and the Blackwell architecture positions the company for continued outperformance.",
    "sections": [
        {
            "heading": "Financial Performance",
            "body": "Revenue of $35.1B in Q3 2024, up 94% YoY. Gross margin at 75%.",
            "confidence": "high",
        },
        {
            "heading": "Competitive Position",
            "body": "Dominant market share in AI training chips. Blackwell architecture extends lead.",
            "confidence": "high",
        },
        {
            "heading": "Growth Outlook",
            "body": "Management guided Q4 to $37.5B revenue. Cloud capex trends remain strong.",
            "confidence": "medium",
        },
        {
            "heading": "News & Catalysts",
            "body": "Multiple analyst upgrades. Partnerships expanding into automotive.",
            "confidence": "medium",
        },
        {
            "heading": "Risk Assessment",
            "body": "Export controls, customer concentration, and valuation are key risks.",
            "confidence": "medium",
        },
    ],
    "catalysts": [
        "Blackwell GPU launch",
        "Cloud capex growth",
        "Autonomous driving partnerships",
    ],
    "risks": [
        "US-China export controls",
        "Customer concentration in big tech",
        "High valuation multiples",
    ],
    "overall_confidence": "high",
})


# ---------------------------------------------------------------------------
# MockProvider contract tests
# ---------------------------------------------------------------------------

class TestMockProvider:
    """Verify MockProvider implements the LLMProvider ABC correctly."""

    @pytest.mark.asyncio
    async def test_complete_returns_configured_text(self):
        provider = MockProvider(response_text="hello world")
        result = await provider.complete(system="sys", user="usr")
        assert result == "hello world"

    @pytest.mark.asyncio
    async def test_complete_records_calls(self):
        provider = MockProvider()
        await provider.complete(system="s1", user="u1")
        await provider.complete(system="s2", user="u2")
        assert len(provider.complete_calls) == 2
        assert provider.complete_calls[0] == ("s1", "u1")

    @pytest.mark.asyncio
    async def test_stream_yields_chunks(self):
        provider = MockProvider(response_text="a b c")
        tokens = [t async for t in provider.stream(system="sys", user="usr")]
        assert tokens == ["a", "b", "c"]

    def test_provider_name(self):
        assert MockProvider().provider_name() == "mock"


# ---------------------------------------------------------------------------
# Agent tests
# ---------------------------------------------------------------------------

class TestFundamentalAgent:
    """Test FundamentalAgent with mocked LLM (SEC calls are real but idempotent)."""

    @pytest.mark.asyncio
    async def test_run_populates_state(self):
        provider = MockProvider(response_text=MOCK_FUNDAMENTAL_RESPONSE)
        events: list = []

        async def on_event(e):
            events.append(e)

        agent = FundamentalAgent(provider, on_event=on_event)
        state = {"ticker": "NVDA"}
        result = await agent.run(state)

        assert "fundamental_summary" in result
        assert result["fundamental_summary"]  # non-empty
        assert any(e.status == AgentStatus.RUNNING for e in events)


class TestNewsAgent:
    """Test NewsAgent with mocked LLM (no NEWS_API_KEY needed)."""

    @pytest.mark.asyncio
    async def test_run_without_api_key(self):
        """With no API key, the agent returns empty results gracefully."""
        provider = MockProvider(response_text=MOCK_NEWS_RESPONSE)
        agent = NewsAgent(provider)
        state = {"ticker": "NVDA"}
        result = await agent.run(state)

        assert "news_summary" in result
        assert "catalysts" in result


class TestSynthesisAgent:
    """Test SynthesisAgent JSON parsing and memo construction."""

    @pytest.mark.asyncio
    async def test_run_produces_memo(self):
        provider = MockProvider(response_text=MOCK_SYNTHESIS_RESPONSE)
        agent = SynthesisAgent(provider)
        state = {
            "ticker": "NVDA",
            "provider": "mock",
            "fundamental_summary": MOCK_FUNDAMENTAL_RESPONSE,
            "news_summary": MOCK_NEWS_RESPONSE,
            "catalysts": ["Blackwell GPU launch"],
            "fundamental_sources": [],
            "news_sources": [],
        }
        result = await agent.run(state)

        assert "memo" in result
        memo = ResearchMemo(**result["memo"])
        assert memo.ticker == "NVDA"
        assert memo.company_name == "NVIDIA Corporation"
        assert len(memo.sections) >= 5
        assert memo.overall_confidence.value == "high"

    @pytest.mark.asyncio
    async def test_fallback_memo_on_bad_json(self):
        """When LLM returns invalid JSON, a fallback memo is produced."""
        provider = MockProvider(response_text="This is not JSON at all")
        agent = SynthesisAgent(provider)
        state = {
            "ticker": "AAPL",
            "provider": "mock",
            "fundamental_summary": "Some data",
            "news_summary": "Some news",
            "catalysts": [],
            "fundamental_sources": [],
            "news_sources": [],
        }
        result = await agent.run(state)

        assert "memo" in result
        memo = ResearchMemo(**result["memo"])
        assert memo.ticker == "AAPL"
        assert memo.overall_confidence.value == "low"


# ---------------------------------------------------------------------------
# Orchestrator tests
# ---------------------------------------------------------------------------

class TestOrchestrator:
    """Test the full pipeline with MockProvider."""

    @pytest.mark.asyncio
    async def test_run_returns_memo(self):
        provider = MockProvider(response_text=MOCK_SYNTHESIS_RESPONSE)
        orchestrator = Orchestrator(provider)
        memo, elapsed = await orchestrator.run("NVDA", "mock")

        # The synthesis agent should parse the mock JSON successfully
        assert isinstance(memo, ResearchMemo)
        assert elapsed >= 0

    @pytest.mark.asyncio
    async def test_run_stream_yields_events(self):
        provider = MockProvider(response_text=MOCK_SYNTHESIS_RESPONSE)
        orchestrator = Orchestrator(provider)

        events = []
        async for event in orchestrator.run_stream("NVDA", "mock"):
            events.append(event)

        assert len(events) > 0
        # Last event should be from Orchestrator with done status
        last = events[-1]
        assert last.agent == "Orchestrator"
        assert last.data is not None
        assert "memo" in last.data
