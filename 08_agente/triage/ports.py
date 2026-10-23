"""Ports: the only ways the graph reaches the scoring model and an LLM (AGT-008).

Both are async because the MCP client is async and one connection is reused per run (AGT-013).
"""
from __future__ import annotations

from typing import Any, Protocol


class ScoringError(Exception):
    """The scoring side could not answer: API down, data rejected, tool failure."""


class LLMError(Exception):
    """The LLM provider could not give a note: API down, auth failure or a refusal."""


class ScoringPort(Protocol):
    """Scores and explains one validated lead. The real adapter is the MCP client."""

    async def score(self, lead: dict[str, Any]) -> dict[str, Any]: ...

    async def explain(self, lead: dict[str, Any]) -> dict[str, Any]: ...


class LLMClient(Protocol):
    """Provider-agnostic text completion."""

    async def complete(self, system: str, prompt: str, model: str) -> str: ...
