"""Shared state that flows through the triage graph."""
from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

Nivel = Literal["contactar_ya", "seguimiento", "descartar"]


class TriageState(TypedDict, total=False):
    # Input exactly as received; never forwarded to the MCP or the LLM.
    lead_entrada: dict[str, Any]
    # Validated lead: the only version the MCP sees.
    lead: dict[str, Any]
    estado: Literal["ok", "rechazado", "error"]
    motivo: str
    # Reducer: every node's warnings are appended instead of overwritten.
    avisos: Annotated[list[str], operator.add]
    score: dict[str, Any]
    explicacion: dict[str, Any]
    nivel: Nivel
    provisional: bool
    nota: str
    fuente_nota: Literal["llm", "plantilla"]
    intentos_nota: int
    fallas_guardrail: list[str]
