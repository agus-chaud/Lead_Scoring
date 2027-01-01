"""Behaviour of the triage graph wiring, using fake ports (no MCP, no LLM)."""
from __future__ import annotations

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage.config import cargar_ajustes
from triage.graph import triage_lead

# Every critical field present, so the note is the LLM text alone (no data to request).
LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}


async def test_happy_path_returns_level_and_llm_note():
    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=FakeLLM(["Contactar hoy."]))

    assert resultado["estado"] == "ok"
    assert resultado["nivel"] == "contactar_ya"
    assert resultado["nota"] == f"Qué hacer: {cargar_ajustes().acciones['contactar_ya']}\n\nPor qué: Contactar hoy."
    assert resultado["fuente_nota"] == "llm"


@pytest.mark.parametrize(("score", "nivel"), [
    (0.70, "contactar_ya"), (0.6999, "seguimiento"), (0.39, "seguimiento"), (0.3899, "descartar"),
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
    assert resultado["nota"].endswith("Por qué: Contactar hoy.")
    assert "nota vacía" in llm.prompts[1]
