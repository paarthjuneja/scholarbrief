"""
ScholarBrief — Base Agent Class

All agents inherit from this. Provides:
- Shared store access
- WebSocket event broadcasting helpers
- Gemini client initialization
- Standardized emit methods
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from google import genai
from config import settings
from memory.store import SessionStore


class BaseAgent(ABC):
    """Abstract base for all ScholarBrief agents."""

    name: str = "base"
    description: str = ""

    def __init__(self, session_id: str, store: SessionStore):
        self.session_id = session_id
        self.store = store
        self._client = genai.Client(api_key=settings.gemini_api_key)

    # ─── Emit helpers ─────────────────────────────────────────────────────

    async def emit_start(self, message: str = "") -> None:
        await self.store.broadcast(self.session_id, {
            "type": "agent_start",
            "agent": self.name,
            "data": {"message": message or f"{self.name.title()} Agent starting..."},
        })

    async def emit_thought(self, message: str, data: Any = None) -> None:
        await self.store.broadcast(self.session_id, {
            "type": "agent_thought",
            "agent": self.name,
            "data": {"message": message, "extra": data},
        })

    async def emit_done(self, message: str = "", data: Any = None) -> None:
        await self.store.broadcast(self.session_id, {
            "type": "agent_done",
            "agent": self.name,
            "data": {"message": message or f"{self.name.title()} Agent complete.", "result": data},
        })

    async def emit_error(self, error: str) -> None:
        await self.store.broadcast(self.session_id, {
            "type": "error",
            "agent": self.name,
            "data": {"message": f"[{self.name}] Error: {error}"},
        })

    # ─── Gemini helper ────────────────────────────────────────────────────

    def generate(self, prompt: str, model: str | None = None) -> str:
        """Synchronous Gemini text generation."""
        response = self._client.models.generate_content(
            model=model or settings.gemini_model,
            contents=prompt,
        )
        return response.text

    async def agenerate(self, prompt: str, model: str | None = None) -> str:
        """Async wrapper for Gemini generation."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.generate, prompt, model)

    # ─── Abstract interface ───────────────────────────────────────────────

    @abstractmethod
    async def run(self, **kwargs) -> dict:
        """Execute the agent's task. Must call emit_start, emit_done."""
        ...
