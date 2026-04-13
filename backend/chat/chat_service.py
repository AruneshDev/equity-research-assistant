"""ChatService — session lifecycle + LLM orchestration.

Orchestrates DB + LLM, but has no HTTP knowledge.
"""
from __future__ import annotations

import logging
from typing import AsyncIterator

from backend.chat.chat_agent import ChatAgent
from backend.db.session_repo import SessionRepository
from backend.models.chat_schemas import ChatMessage, Role
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)


class ChatService:
    """Manages chat sessions: creation, message persistence, LLM calls."""

    def __init__(self, repo: SessionRepository, provider: LLMProvider) -> None:
        self._repo = repo
        self._agent = ChatAgent(provider)

    async def create_session(self, ticker: str, memo_json: str, provider: str) -> str:
        """Create a new chat session bound to a memo."""
        return await self._repo.create_session(ticker, memo_json, provider)

    async def get_history(self, session_id: str) -> tuple[str, str, list[ChatMessage]]:
        """Return (ticker, session_id, messages) for a session."""
        session = await self._repo.get_session(session_id)
        if session is None:
            raise ValueError(f"Session {session_id} not found")
        messages = await self._repo.get_messages(session_id)
        return session["ticker"], session_id, messages

    async def reply(self, session_id: str, user_message: str) -> str:
        """Non-streaming reply: persist user msg, generate reply, persist reply."""
        session = await self._repo.get_session(session_id)
        if session is None:
            raise ValueError(f"Session {session_id} not found")

        # Persist user message
        await self._repo.add_message(session_id, Role.USER, user_message)

        # Load full history
        history = await self._repo.get_messages(session_id)

        # Generate reply
        reply_text = await self._agent.reply(
            memo_json=session["memo_json"],
            history=history,
            user_message=user_message,
        )

        # Persist assistant reply
        await self._repo.add_message(session_id, Role.ASSISTANT, reply_text)

        return reply_text

    async def reply_stream(self, session_id: str, user_message: str) -> AsyncIterator[str]:
        """Streaming reply: persist user msg, stream tokens, persist full reply."""
        session = await self._repo.get_session(session_id)
        if session is None:
            raise ValueError(f"Session {session_id} not found")

        # Persist user message
        await self._repo.add_message(session_id, Role.USER, user_message)

        # Load full history
        history = await self._repo.get_messages(session_id)

        # Stream reply tokens
        full_reply: list[str] = []
        async for token in self._agent.reply_stream(
            memo_json=session["memo_json"],
            history=history,
            user_message=user_message,
        ):
            full_reply.append(token)
            yield token

        # Persist complete assistant reply
        await self._repo.add_message(session_id, Role.ASSISTANT, "".join(full_reply))
