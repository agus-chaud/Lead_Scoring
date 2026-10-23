"""Agent configuration. Thresholds are provisional, pending business approval (AGT-004, DEC-013).

They live in 08_agente/umbrales.json so they can change without touching code (AGT-017).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

RUTA_UMBRALES = Path(__file__).resolve().parents[1] / "umbrales.json"
CLAVES_UMBRALES = ("umbral_contactar_ya", "umbral_seguimiento")


@dataclass(frozen=True)
class TriageConfig:
    umbral_contactar_ya: float
    umbral_seguimiento: float
    # One LLM attempt plus one retry, then the deterministic template (AGT-009).
    max_intentos_nota: int = 2
    modelo_nota: str = "claude-sonnet-5-5"
    # Absolute tolerance when comparing the score of score_lead and explain_score.
    tolerancia_score: float = 1e-9

    def __post_init__(self) -> None:
        # A wrong file must stop the agent, not misclassify leads silently.
        for clave in CLAVES_UMBRALES:
            valor = getattr(self, clave)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                raise ValueError(f"`{clave}` debe ser un número.")
            if not 0 <= valor <= 1:
                raise ValueError(f"`{clave}` debe estar entre 0 y 1.")
        if self.umbral_seguimiento >= self.umbral_contactar_ya:
            raise ValueError("`umbral_seguimiento` debe ser menor que `umbral_contactar_ya`.")


def cargar_ajustes(ruta: Path | None = None) -> TriageConfig:
    """Read the thresholds file; keys starting with "_" are notes for people."""
    datos = json.loads((ruta or RUTA_UMBRALES).read_text(encoding="utf-8"))
    umbrales = {clave: valor for clave, valor in datos.items() if not clave.startswith("_")}
    desconocidas = sorted(set(umbrales) - set(CLAVES_UMBRALES))
    if desconocidas:
        raise ValueError(f"Claves desconocidas en el archivo de umbrales: {', '.join(desconocidas)}.")
    faltantes = [clave for clave in CLAVES_UMBRALES if clave not in umbrales]
    if faltantes:
        raise ValueError(f"Faltan en el archivo de umbrales: {', '.join(faltantes)}.")
    return TriageConfig(**umbrales)
