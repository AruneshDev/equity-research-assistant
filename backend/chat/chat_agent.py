"""ChatAgent — memo-grounded conversational agent."""
from __future__ import annotations

import logging
from typing import AsyncIterator

from backend.models.chat_schemas import ChatMessage
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

CHAT_SYSTEM_TEMPLATE = """You are an expert equity research assistant. You are having a conversation
with a portfolio manager about a specific stock.

Your knowledge is grounded in the research memo below. Answer questions using ONLY
the information in this memo. If the memo doesn't contain enough information to answer
a question, say so clearly — do NOT make up facts from your training data.

When citing data, reference the specific section of the memo.

=== RESEARCH MEMO ===
{memo_json}
=== END MEMO ===

Previous conversation:
{history}"""


class ChatAgent:
    """Memo-grounded conversational agent.

    Injects the full ResearchMemo as system prompt on every turn.
    History loaded from DB on every turn — no in-memory state.
    """

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def reply(self, memo_json: str, history: list[ChatMessage], user_message: str) -> str:
        """Generate a full reply (non-streaming)."""
        system = self._build_system(memo_json, history)
        return await self._provider.complete(system=system, user=user_message)

    async def reply_stream(
        self, memo_json: str, history: list[ChatMessage], user_message: str
    ) -> AsyncIterator[str]:
        """Yield reply tokens incrementally (streaming)."""
        system = self._build_system(memo_json, history)
        async for token in self._provider.stream(system=system, user=user_message):
            yield token

    def _build_system(self, memo_json: str, history: list[ChatMessage]) -> str:
        history_text = "\n".join(
            f"{msg.role.value}: {msg.content}" for msg in history
        ) if history else "(no previous messages)"

        return CHAT_SYSTEM_TEMPLATE.format(memo_json=memo_json, history=history_text)
