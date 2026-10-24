"""Shared state that flows through the triage graph."""
from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

Nivel = Literal["contactar_ya", "seguimiento", "descartar"]


class TriageState(TypedDict, total=False):
    # Input exactly as received; never forwarded to the MCP or the LLM.
    lead_entrada: Any
    # Validated lead: the only version the MCP sees.
    lead: dict[str, Any]
    # Real values the model never saw, sent as missing: counted to watch for drift.
    valores_no_vistos: list[dict[str, str]]
    # Missing critical fields, each with its fixed reason (AGT-005).
    pedir_datos: list[dict[str, str]]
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
    # Why the provider gave no note on the last attempt; empty when it answered.
    error_llm: str
    fallas_guardrail: list[str]
