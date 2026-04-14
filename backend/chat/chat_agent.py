"""ChatAgent — memo-grounded conversational agent with web search capability."""
from __future__ import annotations

import logging
import re
from typing import AsyncIterator

from backend.models.chat_schemas import ChatMessage
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

# Marker the LLM outputs when it needs to search the web
SEARCH_MARKER_RE = re.compile(r"\[SEARCH:\s*(.+?)\]")

CHAT_SYSTEM_TEMPLATE = """You are an expert equity research assistant. You are having a conversation
with a portfolio manager about a specific stock.

Your knowledge is grounded in the research memo below. Answer questions primarily
using the information in this memo. When citing data, reference the specific section.

If the memo does not contain enough information to fully answer a question, you have
the ability to search the web. To trigger a web search, output EXACTLY this marker
on its own line (do NOT include any other text on that line):

[SEARCH: your search query here]

The system will run the search and provide results for you to use in your answer.
Only use this when the memo genuinely lacks the needed information.

=== RESEARCH MEMO ===
{memo_json}
=== END MEMO ===

Previous conversation:
{history}"""


class ChatAgent:
    """Memo-grounded conversational agent with optional web search.

    Injects the full ResearchMemo as system prompt on every turn.
    History loaded from DB on every turn — no in-memory state.

    When the LLM outputs a [SEARCH: query] marker, the ChatService
    detects it, runs a web search, and re-prompts with the results.
    """

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def reply(self, memo_json: str, history: list[ChatMessage], user_message: str) -> str:
        """Generate a full reply (non-streaming)."""
        system = self._build_system(memo_json, history)
        return await self._provider.complete(system=system, user=user_message)

    async def reply_with_context(
        self, memo_json: str, history: list[ChatMessage], user_message: str, web_context: str
    ) -> str:
        """Generate a reply with additional web search context."""
        system = self._build_system(memo_json, history)
        augmented_message = (
            f"{user_message}\n\n"
            f"=== WEB SEARCH RESULTS ===\n{web_context}\n=== END SEARCH RESULTS ===\n\n"
            f"Use these search results along with the memo to provide a comprehensive answer."
        )
        return await self._provider.complete(system=system, user=augmented_message)

    async def reply_stream(
        self, memo_json: str, history: list[ChatMessage], user_message: str
    ) -> AsyncIterator[str]:
        """Yield reply tokens incrementally (streaming)."""
        system = self._build_system(memo_json, history)
        async for token in self._provider.stream(system=system, user=user_message):
            yield token

    async def reply_stream_with_context(
        self, memo_json: str, history: list[ChatMessage], user_message: str, web_context: str
    ) -> AsyncIterator[str]:
        """Yield reply tokens with web search context."""
        system = self._build_system(memo_json, history)
        augmented_message = (
            f"{user_message}\n\n"
            f"=== WEB SEARCH RESULTS ===\n{web_context}\n=== END SEARCH RESULTS ===\n\n"
            f"Use these search results along with the memo to provide a comprehensive answer."
        )
        async for token in self._provider.stream(system=system, user=augmented_message):
            yield token

    def _build_system(self, memo_json: str, history: list[ChatMessage]) -> str:
        history_text = "\n".join(
            f"{msg.role.value}: {msg.content}" for msg in history
        ) if history else "(no previous messages)"

        return CHAT_SYSTEM_TEMPLATE.format(memo_json=memo_json, history=history_text)
