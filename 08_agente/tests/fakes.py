"""Test doubles for the graph ports: no MCP server, no LLM, no network.

FakeScoring mimics code we own, so it is only for cases the real system cannot
produce on demand; test_mcp_integration.py keeps its payload honest (AGT-011).
"""
from __future__ import annotations

from typing import Any

from triage.ports import LLMError, ScoringError


class FakeScoring:
    """ScoringPort double that returns canned MCP-like payloads and records calls."""

    def __init__(self, score: float = 0.85, explain_score: float | None = None,
                 avisos: list[str] | None = None, error: str | None = None,
                 resumen: str = "Resumen de prueba.", factores: list[dict[str, Any]] | None = None) -> None:
        self._score = score
        self._explain_score = score if explain_score is None else explain_score
        self._avisos = avisos or []
        self._resumen = resumen
        self._factores = factores or []
        self._error = error
        self.calls: list[str] = []
        # Exactly what the MCP would have received, to check the input guardrail.
        self.leads: list[dict[str, Any]] = []

    async def score(self, lead: dict[str, Any]) -> dict[str, Any]:
        self.calls.append("score")
        self.leads.append(dict(lead))
        if self._error:
            raise ScoringError(self._error)
        return {"id": lead["id"], "score": self._score,
                "prediccion": int(self._score >= 0.39), "avisos": [], "umbral": 0.39}

    async def explain(self, lead: dict[str, Any]) -> dict[str, Any]:
        self.calls.append("explain")
        return {"id": lead["id"], "score": self._explain_score,
                "prediccion": int(self._explain_score >= 0.39), "umbral": 0.39,
                "score_referencia": 0.292, "resumen": self._resumen,
                "factores_principales": list(self._factores), "variables_no_mostradas": 0,
                "avisos": list(self._avisos), "como_leerlo": "Guía de prueba."}


class FakeLLM:
    """LLMClient double that returns the queued notes in order and records prompts.

    A queued LLMError is raised instead of returned, like a provider failure or a refusal.
    """

    def __init__(self, notes: list[str | LLMError] | None = None) -> None:
        self._notes = list(notes or ["Nota de prueba."])
        self.prompts: list[str] = []
        self.systems: list[str] = []
        self.models: list[str] = []

    async def complete(self, system: str, prompt: str, model: str) -> str:
        self.prompts.append(prompt)
        self.systems.append(system)
        self.models.append(model)
        nota = self._notes.pop(0) if len(self._notes) > 1 else self._notes[0]
        if isinstance(nota, LLMError):
            raise nota
        return nota
