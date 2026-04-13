"""LLMProvider abstract base class.

Every concrete provider (Anthropic, OpenAI, Groq) implements this interface.
Agents depend ONLY on this ABC — never on any SDK directly.
"""
from __future__ import annotations

import abc
from typing import AsyncIterator


class LLMProvider(abc.ABC):
    """Unified interface for LLM completions."""

    @abc.abstractmethod
    async def complete(self, system: str, user: str) -> str:
        """Return a single full completion string."""

    @abc.abstractmethod
    async def stream(self, system: str, user: str) -> AsyncIterator[str]:
        """Yield incremental tokens as they arrive."""

    @abc.abstractmethod
    def provider_name(self) -> str:
        """Human-readable name, e.g. 'anthropic'."""
