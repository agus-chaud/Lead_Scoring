"""What the note writer receives (S2, S7, S8): only facts from the MCP and the guardrail, ready to cite."""
from __future__ import annotations

import json
import re

from tests.fakes import FakeLLM, FakeScoring
from triage.graph import triage_lead
from triage.ports import LLMError

LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}


def _datos(prompt: str) -> dict:
    """The JSON block the note writer receives."""
    return json.loads(prompt[prompt.index("{"):prompt.rindex("}") + 1])


async def test_note_writer_gets_level_and_score_already_formatted():
    llm = FakeLLM()

    await triage_lead(LEAD, scoring=FakeScoring(score=0.8512), llm=llm)

    datos = _datos(llm.prompts[0])
    assert datos["nivel"] == "contactar_ya"
    assert datos["score_porcentaje"] == "85,1%"
    assert llm.models == ["claude-sonnet-5-5"]


async def test_every_number_the_note_writer_gets_is_already_formatted():
    # Shape of a real explain_score factor: raw floats with many decimals.
    factor = {"variable": "score_perfil", "valor": 14.666666666666666, "contribucion_logit": -0.7505948316,
              "efecto": "baja", "multiplicador_odds": 0.47212370249371016}
    llm = FakeLLM()

    await triage_lead(LEAD, scoring=FakeScoring(score=0.9081234, factores=[factor]), llm=llm)

    datos = _datos(llm.prompts[0])
    assert re.findall(r"\d+[.,]\d{3,}", json.dumps(datos)) == []
    # Plain words for a seller: no technical variable name, the multiplier as an effect.
    assert datos["factores"] == [
        {"dato": "puntaje de perfil", "valor": "14,67", "efecto": "baja",
         "impacto": "divide sus chances por 2,12"}
    ]


async def test_provider_failure_is_retried_and_then_falls_back_to_the_template():
    llm = FakeLLM([LLMError("La API del LLM no respondió."), LLMError("La API del LLM no respondió.")])

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert len(llm.prompts) == 2
    assert resultado["estado"] == "ok"
    assert resultado["fuente_nota"] == "plantilla"
    assert "no respondió" in llm.prompts[1]


async def test_provider_failure_then_success_keeps_the_llm_note():
    llm = FakeLLM([LLMError("Rechazo del modelo."), "Contactar hoy."])

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert resultado["nota"].endswith("Por qué: Contactar hoy.")
    assert resultado["fuente_nota"] == "llm"
