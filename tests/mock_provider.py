"""MockProvider — implements LLMProvider ABC with configurable responses.

Used in all unit tests so no real API keys are needed.
"""
from __future__ import annotations

from typing import AsyncIterator

from backend.providers.base import LLMProvider


class MockProvider(LLMProvider):
    """Test double for any LLM provider.

    Args:
        response_text: The fixed string to return from complete().
        stream_chunks: Optional list of chunks for stream(). Defaults to
                       splitting response_text into words.
    """

    def __init__(
        self,
        response_text: str = "Mock LLM response",
        stream_chunks: list[str] | None = None,
    ) -> None:
        self._response_text = response_text
        self._stream_chunks = stream_chunks or response_text.split()
        self.complete_calls: list[tuple[str, str]] = []
        self.stream_calls: list[tuple[str, str]] = []

    async def complete(self, system: str, user: str) -> str:
        self.complete_calls.append((system, user))
        return self._response_text

    async def stream(self, system: str, user: str) -> AsyncIterator[str]:
        self.stream_calls.append((system, user))
        for chunk in self._stream_chunks:
            yield chunk

    def provider_name(self) -> str:
        return "mock"
