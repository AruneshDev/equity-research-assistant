"""Chat + session Pydantic v2 schemas."""
from __future__ import annotations

import enum
from datetime import UTC, datetime
from typing import Optional
from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Role(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessage(BaseModel):
    """A single message in the conversation."""
    role: Role
    content: str
    timestamp: datetime = Field(default_factory=_utcnow)


class ChatSession(BaseModel):
    """Persisted chat session row."""
    id: str
    ticker: str
    provider: str
    model: str = ""
    memo_json: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class CreateSessionRequest(BaseModel):
    """Request to create a new chat session bound to a memo."""
    ticker: str
    provider: str = "anthropic"
    memo_json: str = Field(description="Serialised ResearchMemo JSON")


class CreateSessionResponse(BaseModel):
    """Response after creating a chat session."""
    session_id: str


class ChatRequest(BaseModel):
    """Request to send a chat message."""
    session_id: str
    message: str = Field(..., min_length=1)
    provider: str = "anthropic"


class ChatStreamEvent(BaseModel):
    """Single SSE event during chat reply streaming."""
    event: str = Field(description="token | done | error")
    content: str = ""


class ChatHistoryResponse(BaseModel):
    """Full conversation history for a session."""
    session_id: str
    ticker: str
    messages: list[ChatMessage] = Field(default_factory=list)
