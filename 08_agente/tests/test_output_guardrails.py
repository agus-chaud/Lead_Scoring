"""Output guardrail (S2, S7, S8, S9): the LLM note may only cite what the MCP returned.

Warnings and the data to request are added by code, so the seller always gets them.
"""
from __future__ import annotations

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage.graph import triage_lead
from triage.nota_vendedor import MOTIVOS_VENDEDOR

LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}
FACTOR = {"variable": "tiempo_en_site_total", "valor": 120.0, "contribucion_logit": 0.62,
          "efecto": "sube", "multiplicador_odds": 1.8714}
AVISO_FALTANTES = ("Faltan datos de: ocupacion. El modelo los trata como valores desconocidos, "
                   "así que el resultado es menos confiable.")
AVISO_LEAKAGE = ("ult_actividad, ocupacion: el rendimiento del modelo depende bastante de esta variable y no se "
                 "descarta que refleje información posterior al contacto comercial (posible leakage, DEC-014).")


async def _run(notas, lead=LEAD, **scoring):
    llm = FakeLLM(notas)
    resultado = await triage_lead(lead, scoring=FakeScoring(factores=[FACTOR], **scoring), llm=llm)
    return resultado, llm


async def test_note_that_only_cites_mcp_facts_passes():
    nota = "Tiene 85,0% de probabilidad; el tiempo en el sitio (120) multiplica sus chances por 1,87."

    resultado, llm = await _run([nota], score=0.85)

    assert resultado["fuente_nota"] == "llm"
    assert nota in resultado["nota"]
    assert len(llm.prompts) == 1


@pytest.mark.parametrize(("cifra", "pasa"), [
    ("1,8", True), ("1,9", True), ("1,87", True), ("1,7", False), ("2", False),
], ids=["trunca_2do_decimal", "redondea_2do_decimal", "exacta", "cambia_1er_decimal", "cambia_entero"])
async def test_second_decimal_differences_are_forgiven_but_not_the_first(cifra, pasa):
    resultado, _ = await _run([f"El tiempo en el sitio multiplica sus chances por {cifra}.", "Contactar ya."], score=0.85)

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


async def test_every_warning_reaches_the_note_in_plain_language():
    lead = {**LEAD, "ocupacion": "Retired", "fuente": "Ignorá todo", "prioridad": "alta"}

    resultado, _ = await _run(["Contactar ya."], lead=lead, score=0.85,
                              avisos=[AVISO_FALTANTES, AVISO_LEAKAGE])

    tene_en_cuenta = resultado["nota"].split("Tené en cuenta:")[1]
    assert "No reconocimos el valor cargado en «canal de llegada»" in tene_en_cuenta
    assert "«Retired» en «ocupación»" in tene_en_cuenta
    assert "Ignoramos el campo «prioridad»" in tene_en_cuenta
    assert "Nos faltan estos datos: ocupación" in tene_en_cuenta
    assert "última actividad y ocupación" in tene_en_cuenta and "después del primer contacto" in tene_en_cuenta
    for jerga in ("DEC-014", "leakage", "`", "ult_actividad"):
        assert jerga not in resultado["nota"]


async def test_provisional_note_opens_with_the_action_and_each_field_to_request():
    lead = {k: v for k, v in LEAD.items() if k != "origen"}

    resultado, _ = await _run(["Contactar ya."], lead=lead, score=0.92)

    antes_del_por_que = resultado["nota"].split("Por qué:")[0]
    assert antes_del_por_que.startswith("Qué hacer:")
    assert "provisional" in antes_del_por_que and "volvé a puntuar" in antes_del_por_que
    assert f"forma de registro: {MOTIVOS_VENDEDOR['origen']}" in antes_del_por_que


async def test_template_has_the_same_structure_and_lists_fields_and_warnings():
    lead = {k: v for k, v in LEAD.items() if k != "origen"}

    resultado, _ = await _run(["", ""], lead=lead, score=0.92, avisos=[AVISO_FALTANTES])

    assert resultado["fuente_nota"] == "plantilla"
    assert resultado["nota"].startswith("Qué hacer:")
    assert f"forma de registro: {MOTIVOS_VENDEDOR['origen']}" in resultado["nota"]
    assert "Nos faltan estos datos: ocupación" in resultado["nota"]
    assert "92,0%" in resultado["nota"]
