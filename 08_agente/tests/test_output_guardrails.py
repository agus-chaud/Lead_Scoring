"""Output guardrail (S2, S7, S8, S9): the LLM note may only cite what the MCP returned.

Warnings and the data to request are added by code, so the seller always gets them.
"""
from __future__ import annotations

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage.graph import triage_lead
from triage.guardrails_entrada import MOTIVOS_CRITICOS

LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}
RESUMEN = "Probabilidad de compra estimada: 85,0%. Lo que más pesa: tiempo_en_site_total = 120 (x1,87)."


async def _run(notas, lead=LEAD, **scoring):
    llm = FakeLLM(notas)
    resultado = await triage_lead(lead, scoring=FakeScoring(resumen=RESUMEN, **scoring), llm=llm)
    return resultado, llm


async def test_note_that_only_cites_mcp_facts_passes():
    nota = "Contactar ya: 85,0% de probabilidad; el tiempo_en_site_total (120) la multiplica por 1,87."

    resultado, llm = await _run([nota], score=0.85)

    assert resultado["fuente_nota"] == "llm"
    assert nota in resultado["nota"]
    assert len(llm.prompts) == 1


@pytest.mark.parametrize(("cifra", "pasa"), [
    ("1,8", True), ("1,9", True), ("1,87", True), ("1,7", False), ("2", False),
], ids=["trunca_2do_decimal", "redondea_2do_decimal", "exacta", "cambia_1er_decimal", "cambia_entero"])
async def test_second_decimal_differences_are_forgiven_but_not_the_first(cifra, pasa):
    resultado, _ = await _run([f"El tiempo_en_site_total la multiplica por {cifra}.", "Contactar ya."], score=0.85)

    assert (resultado["intentos_nota"] == 1) is pasa


async def test_invented_number_fails_and_the_retry_is_told_which_one():
    resultado, llm = await _run(["Tiene 92% de chances.", "Contactar ya con 85,0%."], score=0.85)

    assert "92" in llm.prompts[1]
    assert resultado["fuente_nota"] == "llm"
    assert "92%" not in resultado["nota"]


async def test_invented_variable_fails():
    resultado, llm = await _run(["El presupuesto_anual es alto.", "Contactar ya."], score=0.85)

    assert "presupuesto_anual" in llm.prompts[1]
    assert "presupuesto_anual" not in resultado["nota"]


async def test_note_that_names_another_level_fails():
    resultado, llm = await _run(["Conviene descartar este lead.", "Contactar ya."], score=0.85)

    assert "descartar" in llm.prompts[1]
    assert "descartar" not in resultado["nota"]


async def test_two_unsafe_notes_end_in_the_template_without_their_text():
    resultado, _ = await _run(["Tiene 92%.", "Tiene 93%."], score=0.85)

    assert resultado["fuente_nota"] == "plantilla"
    assert "92" not in resultado["nota"] and "93" not in resultado["nota"]


async def test_input_and_mcp_warnings_are_always_in_the_note_even_if_the_llm_omits_them():
    aviso_mcp = "Faltan datos de: ocupacion."

    resultado, _ = await _run(["Contactar ya."], lead={**LEAD, "ocupacion": "Retired"},
                              score=0.85, avisos=[aviso_mcp])

    avisos_en_nota = resultado["nota"].split("Avisos:")[1]
    assert "`Retired`" in avisos_en_nota
    assert aviso_mcp in avisos_en_nota


async def test_provisional_note_opens_with_each_field_to_request_and_why():
    lead = {k: v for k, v in LEAD.items() if k != "origen"}

    resultado, _ = await _run(["Contactar ya."], lead=lead, score=0.92)

    primera_parte = resultado["nota"].split("Contactar ya.")[0]
    assert "provisional" in primera_parte and "volver a puntuar" in primera_parte
    assert f"origen: {MOTIVOS_CRITICOS['origen']}" in primera_parte


async def test_template_also_lists_the_fields_to_request_and_the_warnings():
    lead = {k: v for k, v in LEAD.items() if k != "origen"}
    aviso = "Faltan datos de: ocupacion."

    resultado, _ = await _run(["", ""], lead=lead, score=0.92, avisos=[aviso])

    assert resultado["fuente_nota"] == "plantilla"
    assert f"origen: {MOTIVOS_CRITICOS['origen']}" in resultado["nota"]
    assert aviso in resultado["nota"]
    assert "92,0%" in resultado["nota"]
