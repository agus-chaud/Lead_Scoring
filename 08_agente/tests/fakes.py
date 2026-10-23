"""Test doubles for the graph ports: no MCP server, no LLM, no network."""
from __future__ import annotations

from typing import Any


class FakeScoring:
    """ScoringPort double that returns canned MCP-like payloads and records calls."""

    def __init__(self, score: float = 0.85, explain_score: float | None = None,
                 avisos: list[str] | None = None) -> None:
        self._score = score
        self._explain_score = score if explain_score is None else explain_score
        self._avisos = avisos or []
        self.calls: list[str] = []

    def score(self, lead: dict[str, Any]) -> dict[str, Any]:
        self.calls.append("score")
        return {"id": lead["id"], "score": self._score,
                "prediccion": int(self._score >= 0.5), "umbral": 0.5}

    def explain(self, lead: dict[str, Any]) -> dict[str, Any]:
        self.calls.append("explain")
        return {"id": lead["id"], "score": self._explain_score,
                "prediccion": int(self._explain_score >= 0.5), "umbral": 0.5,
                "score_referencia": 0.294, "factores_principales": [],
                "avisos": list(self._avisos)}


class FakeLLM:
    """LLMClient double that returns the queued notes in order and records prompts."""

    def __init__(self, notes: list[str] | None = None) -> None:
        self._notes = list(notes or ["Nota de prueba."])
        self.prompts: list[str] = []

    def complete(self, system: str, prompt: str, model: str) -> str:
        self.prompts.append(prompt)
        return self._notes.pop(0) if len(self._notes) > 1 else self._notes[0]
