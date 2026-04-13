"""Chat router — session management + streaming replies."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.chat.chat_service import ChatService
from backend.config import Settings, get_settings
from backend.db.database import get_db
from backend.db.session_repo import SessionRepository
from backend.models.chat_schemas import (
    ChatHistoryResponse,
    ChatRequest,
    ChatStreamEvent,
    CreateSessionRequest,
    CreateSessionResponse,
)
from backend.providers import get_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _build_service(db, provider_name: str, settings: Settings) -> ChatService:
    repo = SessionRepository(db)
    provider = get_provider(provider_name, settings)
    return ChatService(repo, provider)


@router.post("/session", response_model=CreateSessionResponse)
async def create_session(
    request: CreateSessionRequest,
    settings: Settings = Depends(get_settings),
    db=Depends(get_db),
) -> CreateSessionResponse:
    """Create a new chat session bound to a memo."""
    service = _build_service(db, request.provider, settings)
    session_id = await service.create_session(request.ticker, request.memo_json, request.provider)
    return CreateSessionResponse(session_id=session_id)


@router.get("/{session_id}/history", response_model=ChatHistoryResponse)
async def get_history(
    session_id: str,
    db=Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatHistoryResponse:
    """Load full conversation history for a session."""
    # We need any provider just for the service constructor — history doesn't need LLM
    service = _build_service(db, "anthropic", settings)
    ticker, sid, messages = await service.get_history(session_id)
    return ChatHistoryResponse(session_id=sid, ticker=ticker, messages=messages)


@router.post("/stream")
async def stream_chat(
    request: ChatRequest,
    settings: Settings = Depends(get_settings),
    db=Depends(get_db),
) -> StreamingResponse:
    """Send a message and stream the reply over SSE."""
    service = _build_service(db, request.provider, settings)

    async def event_generator():
        try:
            async for token in service.reply_stream(request.session_id, request.message):
                event = ChatStreamEvent(event="token", content=token)
                yield f"data: {json.dumps(event.model_dump())}\n\n"
            yield f"data: {json.dumps(ChatStreamEvent(event='done').model_dump())}\n\n"
        except Exception as exc:
            logger.exception("Chat stream error")
            error_event = ChatStreamEvent(event="error", content=str(exc))
            yield f"data: {json.dumps(error_event.model_dump())}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
