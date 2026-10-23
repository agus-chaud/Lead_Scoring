"""Behaviour of the triage graph wiring, using fake ports (no MCP, no LLM)."""
from __future__ import annotations

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage.graph import build_graph, triage_lead

LEAD = {"id": 660737, "origen": "API", "tiempo_en_site_total": 120}


def _visited_nodes(graph, lead) -> list[str]:
    return [node for update in graph.stream({"lead_entrada": lead}, stream_mode="updates")
            for node in update]


def test_happy_path_visits_every_step_in_order():
    graph = build_graph(scoring=FakeScoring(score=0.85), llm=FakeLLM(["Contactar hoy."]))

    assert _visited_nodes(graph, LEAD) == [
        "validar_entrada", "puntuar", "explicar", "decidir", "redactar_nota", "guardrail_salida",
    ]


def test_happy_path_returns_level_and_llm_note():
    resultado = triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=FakeLLM(["Contactar hoy."]))

    assert resultado["estado"] == "ok"
    assert resultado["nivel"] == "contactar_ya"
    assert resultado["nota"] == "Contactar hoy."
    assert resultado["fuente_nota"] == "llm"


@pytest.mark.parametrize(("score", "nivel"), [
    (0.70, "contactar_ya"), (0.6999, "seguimiento"), (0.30, "seguimiento"), (0.2999, "descartar"),
])
def test_level_follows_provisional_thresholds(score, nivel):
    resultado = triage_lead(LEAD, scoring=FakeScoring(score=score), llm=FakeLLM())

    assert resultado["nivel"] == nivel


def test_lead_without_integer_id_is_rejected_before_scoring():
    scoring, llm = FakeScoring(), FakeLLM()

    resultado = triage_lead({"origen": "API"}, scoring=scoring, llm=llm)

    assert resultado["estado"] == "rechazado"
    assert "id" in resultado["motivo"]
    assert scoring.calls == []
    assert llm.prompts == []


def test_score_mismatch_between_tools_stops_before_llm():
    llm = FakeLLM()

    resultado = triage_lead(LEAD, scoring=FakeScoring(score=0.85, explain_score=0.40), llm=llm)

    assert resultado["estado"] == "error"
    assert "no coincide" in resultado["motivo"]
    assert llm.prompts == []


def test_failed_note_is_retried_once_with_the_failures_as_feedback():
    llm = FakeLLM(["", "Contactar hoy."])

    resultado = triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert resultado["intentos_nota"] == 2
    assert resultado["fuente_nota"] == "llm"
    assert resultado["nota"] == "Contactar hoy."
    assert "nota vacía" in llm.prompts[1]


def test_two_failed_notes_fall_back_to_deterministic_template():
    llm = FakeLLM(["", ""])

    resultado = triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=llm)

    assert len(llm.prompts) == 2
    assert resultado["fuente_nota"] == "plantilla"
    assert "contactar_ya" in resultado["nota"]
    assert "85,0%" in resultado["nota"]


def test_mcp_warnings_are_kept_in_the_result():
    aviso = "Faltan datos de: ocupacion."

    resultado = triage_lead(LEAD, scoring=FakeScoring(avisos=[aviso]), llm=FakeLLM())

    assert aviso in resultado["avisos"]
