"""Output guardrail: the LLM note may only cite facts it was given (S2, S9, AGT-020).

`datos` is the JSON the note writer received: MCP response plus input-guardrail facts. A number
or a snake_case variable name that does not appear there was invented or computed by the LLM.
Warnings and the data to request are not left to the LLM: `armar_nota` adds them (S7, S8).
"""
from __future__ import annotations

import json
import re
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

_NUMERO = re.compile(r"\d+(?:[.,]\d+)?")
_UN_DECIMAL = Decimal("0.1")
_VARIABLE = re.compile(r"\b[a-z]+(?:_[a-z]+)+\b")
# How each level can be named in a note; spaces or underscores are both accepted.
_NIVELES = {
    "contactar_ya": re.compile(r"\bcontactar[ _]ya\b", re.IGNORECASE),
    "seguimiento": re.compile(r"\bseguimiento\b", re.IGNORECASE),
    "descartar": re.compile(r"\bdescartar\b", re.IGNORECASE),
}


def _numeros(texto: str) -> set[Decimal]:
    """Every number in the text, plus its one-decimal forms (truncated and rounded).

    A note may write 1,8 or 1,9 for 1,83: a difference in the second decimal is forgiven,
    a difference in the first one is not (AGT-020).
    """
    numeros = set()
    for crudo in _NUMERO.findall(texto):
        valor = Decimal(crudo.replace(",", "."))
        numeros |= {valor, valor.quantize(_UN_DECIMAL, ROUND_DOWN), valor.quantize(_UN_DECIMAL, ROUND_HALF_UP)}
    return numeros


def niveles_mencionados(texto: str) -> list[str]:
    """Levels a text names, in the fixed order contactar_ya, seguimiento, descartar."""
    return [nivel for nivel, patron in _NIVELES.items() if patron.search(texto)]


def check_note(nota: str, datos: dict[str, Any]) -> list[str]:
    """Return the reasons the note cannot be delivered; empty means it passes."""
    if not nota.strip():
        return ["nota vacía"]
    fuente = json.dumps(datos, ensure_ascii=False)
    fallas = []
    permitidos = _numeros(fuente)
    inventados = sorted({n for n in _NUMERO.findall(nota) if Decimal(n.replace(",", ".")) not in permitidos})
    if inventados:
        fallas.append(f"citó números que no están en los datos: {', '.join(inventados)}")
    variables = sorted(set(_VARIABLE.findall(nota)) - set(_VARIABLE.findall(fuente)))
    if variables:
        fallas.append(f"nombró variables que no están en los datos: {', '.join(variables)}")
    otros = [nivel for nivel in niveles_mencionados(nota) if nivel != datos["nivel"]]
    if otros:
        fallas.append(f"menciona el nivel {', '.join(otros)}, pero el nivel decidido es {datos['nivel']}")
    return fallas


def armar_nota(cuerpo: str, pedir_datos: list[dict[str, str]], avisos: list[str]) -> str:
    """Final note: data to request first (provisional lead), then the body, then every warning."""
    partes = []
    if pedir_datos:
        lineas = "\n".join(f"- {p['campo']}: {p['motivo']}" for p in pedir_datos)
        partes.append(
            "Score provisional: faltan datos críticos. Lo ideal es volver a puntuar el lead cuando "
            f"se recuperen. Datos a pedir:\n{lineas}"
        )
    partes.append(cuerpo.strip())
    if avisos:
        partes.append("Avisos:\n" + "\n".join(f"- {aviso}" for aviso in avisos))
    return "\n\n".join(partes)
