"""Agent configuration. Thresholds are provisional, pending business approval (AGT-004, DEC-013)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TriageConfig:
    umbral_contactar_ya: float = 0.70
    umbral_seguimiento: float = 0.30
    # One LLM attempt plus one retry, then the deterministic template (AGT-009).
    max_intentos_nota: int = 2
    modelo_nota: str = "claude-sonnet-5-5"
    # Absolute tolerance when comparing the score of score_lead and explain_score.
    tolerancia_score: float = 1e-9
