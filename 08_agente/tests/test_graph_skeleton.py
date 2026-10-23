"""Behaviour of the triage graph wiring, using fake ports (no MCP, no LLM)."""
from __future__ import annotations

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage.graph import build_graph, triage_lead

# Every critical field present, so the note is the LLM text alone (no data to request).
LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}


async def _visited_nodes(graph, lead) -> list[str]:
    return [node async for update in graph.astream({"lead_entrada": lead}, stream_mode="updates")
            for node in update]


async def test_happy_path_visits_every_step_in_order():
    graph = build_graph(scoring=FakeScoring(score=0.85), llm=FakeLLM(["Contactar hoy."]))

    assert await _visited_nodes(graph, LEAD) == [
        "validar_entrada", "puntuar", "explicar", "decidir", "redactar_nota", "guardrail_salida",
    ]


async def test_happy_path_returns_level_and_llm_note():
    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=FakeLLM(["Contactar hoy."]))

    assert resultado["estado"] == "ok"
    assert resultado["nivel"] == "contactar_ya"
    assert resultado["nota"] == "Contactar hoy."
    assert resultado["fuente_nota"] == "llm"


@pytest.mark.parametrize(("score", "nivel"), [
    (0.70, "contactar_ya"), (0.6999, "seguimiento"), (0.30, "seguimiento"), (0.2999, "descartar"),
])
async def test_level_follows_provisional_thresholds(score, nivel):
    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=score), llm=FakeLLM())

    assert resultado["nivel"] == nivel


async def test_lead_without_integer_id_is_rejected_before_scoring():
    scoring, llm = FakeScoring(), FakeLLM()

    resultado = await triage_lead({"origen": "API"}, scoring=scoring, llm=llm)

    assert resultado["estado"] == "rechazado"
    assert "id" in resultado["motivo"]
    assert scoring.calls == []
    assert llm.prompts == []


async def test_score_mismatch_between_tools_stops_before_llm():
    llm = FakeLLM()

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85, explain_score=0.40), llm=llm)

    assert resultado["estado"] == "error"
    assert "no coincide" in resultado["motivo"]
    assert llm.prompts == []


async def test_scoring_failure_ends_with_its_reason_and_skips_the_llm():
    llm = FakeLLM()

    resultado = await triage_lead(LEAD, scoring=FakeScoring(error="La API no está disponible."), llm=llm)

    assert resultado["estado"] == "error"
    assert resultado["motivo"] == "La API no está disponible."
    assert llm.prompts == []


async def test_failed_note_is_retried_once_with_the_failures_as_feedback():
    llm = FakeLLM(["", "Contactar hoy."])

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert resultado["intentos_nota"] == 2
    assert resultado["fuente_nota"] == "llm"
    assert resultado["nota"] == "Contactar hoy."
    assert "nota vacía" in llm.prompts[1]


async def test_two_failed_notes_fall_back_to_deterministic_template():
    llm = FakeLLM(["", ""])

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert len(llm.prompts) == 2
    assert resultado["fuente_nota"] == "plantilla"
    assert "contactar_ya" in resultado["nota"]
    assert "85,0%" in resultado["nota"]


async def test_mcp_warnings_are_kept_in_the_result():
    aviso = "Faltan datos de: ocupacion."

    resultado = await triage_lead(LEAD, scoring=FakeScoring(avisos=[aviso]), llm=FakeLLM())

    assert aviso in resultado["avisos"]
