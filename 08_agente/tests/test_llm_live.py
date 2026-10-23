"""The Anthropic adapter against the real API. Costs a few cents; skipped without ANTHROPIC_API_KEY.

The key may come from the environment or from 08_agente/.env.
"""
from __future__ import annotations

import os

import pytest

from triage.llm import cargar_entorno, crear_cliente_llm

cargar_entorno()

pytestmark = [
    pytest.mark.live_llm,
    pytest.mark.skipif(not os.getenv("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY no está definida"),
]


async def test_anthropic_answers_through_the_common_interface():
    llm = crear_cliente_llm("anthropic")

    respuesta = await llm.complete("Respondé solo con la palabra pedida.", "Escribí: listo", "claude-sonnet-5-5")

    assert "listo" in respuesta.lower()
