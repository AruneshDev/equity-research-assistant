"""BaseAgent ABC — every agent implements run(state) → state."""
from __future__ import annotations

import abc
import logging
from typing import Callable, Awaitable

from backend.models.schemas import AgentEvent, AgentStatus
from backend.providers.base import LLMProvider

logger = logging.getLogger(__name__)

# Type alias for an event callback
EventCallback = Callable[[AgentEvent], Awaitable[None]] | None


class BaseAgent(abc.ABC):
    """Abstract base class for all pipeline agents.

    Agents are pure functions over state — no globals, no side effects outside
    state mutation. They receive an LLMProvider via __init__ (dependency
    injection) and never import any SDK directly.
    """

    def __init__(self, provider: LLMProvider, on_event: EventCallback = None) -> None:
        self._provider = provider
        self._on_event = on_event
        self._name = self.__class__.__name__

    @abc.abstractmethod
    async def run(self, state: dict) -> dict:
        """Execute this agent's logic.

        Args:
            state: Mutable pipeline state dict.

        Returns:
            The same state dict with this agent's outputs added.
        """

    # ------------------------------------------------------------------
    # Event helpers
    # ------------------------------------------------------------------

    async def emit_running(self, message: str = "") -> None:
        await self._emit(AgentStatus.RUNNING, message)

    async def emit_done(self, message: str = "") -> None:
        await self._emit(AgentStatus.DONE, message)

    async def emit_failed(self, message: str = "") -> None:
        await self._emit(AgentStatus.FAILED, message)

    async def _emit(self, status: AgentStatus, message: str) -> None:
        if self._on_event is None:
            return
        event = AgentEvent(agent=self._name, status=status, message=message)
        await self._on_event(event)
