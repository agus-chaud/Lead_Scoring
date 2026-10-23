"""Ports: the only ways the graph reaches the scoring model and an LLM (AGT-008)."""
from __future__ import annotations

from typing import Any, Protocol


class ScoringPort(Protocol):
    """Scores and explains one validated lead. The real adapter is the MCP client."""

    def score(self, lead: dict[str, Any]) -> dict[str, Any]: ...

    def explain(self, lead: dict[str, Any]) -> dict[str, Any]: ...


class LLMClient(Protocol):
    """Provider-agnostic text completion."""

    def complete(self, system: str, prompt: str, model: str) -> str: ...
