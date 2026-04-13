"""Core Pydantic v2 schemas for the research pipeline."""
from __future__ import annotations

import enum
from datetime import UTC, datetime
from typing import Optional

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(UTC)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AgentStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class Confidence(str, enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ---------------------------------------------------------------------------
# LLM message types — used by providers + eval harness
# ---------------------------------------------------------------------------

class LLMMessage(BaseModel):
    """A single message in an LLM conversation."""
    role: str = Field(description="system | user | assistant")
    content: str


class LLMResponse(BaseModel):
    """Standardised response from any LLM provider."""
    content: str
    model: str = ""
    provider: str = ""
    usage: Optional[dict] = None  # e.g. {"input_tokens": 100, "output_tokens": 50}


# ---------------------------------------------------------------------------
# Agent events — streamed over SSE during pipeline execution
# ---------------------------------------------------------------------------

class AgentEvent(BaseModel):
    """Single SSE event emitted by an agent during pipeline execution."""
    agent: str
    status: AgentStatus
    message: str = ""
    timestamp: datetime = Field(default_factory=_utcnow)
    data: Optional[dict] = None


# ---------------------------------------------------------------------------
# Research request / response
# ---------------------------------------------------------------------------

class ResearchRequest(BaseModel):
    """Incoming request to run the research pipeline."""
    ticker: str = Field(..., min_length=1, max_length=10, description="Stock ticker symbol")
    provider: str = Field(default="anthropic", description="LLM provider to use")


class Source(BaseModel):
    """A cited source in the research memo."""
    title: str
    url: str
    source_type: str = Field(description="e.g. 'SEC Filing', 'News Article'")
    date: Optional[str] = None


class MemoSection(BaseModel):
    """A single section of the structured research memo."""
    heading: str
    body: str
    confidence: Confidence = Confidence.MEDIUM
    sources: list[Source] = Field(default_factory=list)


class ResearchMemo(BaseModel):
    """The final structured memo produced by the SynthesisAgent."""
    ticker: str
    company_name: str
    generated_at: datetime = Field(default_factory=_utcnow)
    provider: str
    model: str = Field(default="", description="Model name used for generation")
    summary: str = Field(description="2-3 sentence executive summary")
    sections: list[MemoSection] = Field(default_factory=list)
    catalysts: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    overall_confidence: Confidence = Confidence.MEDIUM


class ResearchResponse(BaseModel):
    """REST response wrapping the completed memo."""
    memo: ResearchMemo
    elapsed_seconds: float


# ---------------------------------------------------------------------------
# Eval result — returned by the evaluation harness
# ---------------------------------------------------------------------------

class EvalResult(BaseModel):
    """Result of a single evaluation run."""
    ticker: str
    question: str
    expected_answer: str
    generated_answer: str
    score: float = Field(ge=0.0, le=1.0)
    passed: bool
    reasoning: str = ""
    provider: str = ""
    model: str = ""


# ---------------------------------------------------------------------------
# Pipeline state — passed through agents
# ---------------------------------------------------------------------------

class PipelineState(BaseModel):
    """Mutable state dict carried through the agent pipeline."""
    ticker: str
    provider: str = "anthropic"

    # Populated by FundamentalAgent
    filing_text: str = ""
    fundamental_summary: str = ""
    fundamental_sources: list[Source] = Field(default_factory=list)

    # Populated by NewsAgent
    news_articles: list[dict] = Field(default_factory=list)
    news_summary: str = ""
    news_sources: list[Source] = Field(default_factory=list)
    catalysts: list[str] = Field(default_factory=list)

    # Populated by SynthesisAgent
    memo: Optional[ResearchMemo] = None
