"""Thresholds live in umbrales.json (AGT-004, AGT-017): editable without code, validated on load."""
from __future__ import annotations

import json

import pytest

from tests.fakes import FakeLLM, FakeScoring
from triage import config
from triage.config import cargar_ajustes
from triage.graph import triage_lead
from triage.guardrails_entrada import REGLAS_PATH

LEAD = {"id": 660737, "origen": "API", "no_enviar_email": "No", "descarga_lm": "No",
        "tiempo_en_site_total": 120, "ult_actividad": "Email Opened"}


ACCIONES = {"contactar_ya": "Llamalo hoy.", "seguimiento": "Mandale el material.", "descartar": "No lo llames."}


def _archivo(tmp_path, **ajustes):
    ruta = tmp_path / "umbrales.json"
    ruta.write_text(json.dumps({"acciones": ACCIONES, **ajustes}), encoding="utf-8")
    return ruta


def test_follow_up_starts_at_the_cut_the_api_uses_to_recommend_contact():
    reglas = json.loads(REGLAS_PATH.read_text(encoding="utf-8"))

    assert cargar_ajustes().umbral_seguimiento == reglas["umbral_prediccion"]


async def test_changing_the_file_changes_the_level_and_the_action_without_touching_code(tmp_path):
    acciones = {**ACCIONES, "seguimiento": "Escribile por WhatsApp esta semana."}
    ajustes = cargar_ajustes(_archivo(tmp_path, umbral_contactar_ya=0.90, umbral_seguimiento=0.50,
                                      acciones=acciones))

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.85), llm=FakeLLM(), ajustes=ajustes)

    assert resultado["nivel"] == "seguimiento"
    assert resultado["nota"].startswith("Qué hacer: Escribile por WhatsApp esta semana.")


async def test_agent_uses_the_file_when_no_settings_are_passed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_UMBRALES",
                        _archivo(tmp_path, umbral_contactar_ya=0.40, umbral_seguimiento=0.20))

    resultado = await triage_lead(LEAD, scoring=FakeScoring(score=0.45), llm=FakeLLM())

    assert resultado["nivel"] == "contactar_ya"


@pytest.mark.parametrize(("umbrales", "mensaje"), [
    ({"umbral_contactar_ya": 0.70, "umbral_seguimiento": 0.80}, "menor"),
    ({"umbral_contactar_ya": 0.70, "umbral_seguimiento": 0.70}, "menor"),
    ({"umbral_contactar_ya": 1.20, "umbral_seguimiento": 0.30}, "entre 0 y 1"),
    ({"umbral_contactar_ya": 0.70, "umbral_seguimiento": -0.10}, "entre 0 y 1"),
    ({"umbral_contactar_ya": "0.70", "umbral_seguimiento": 0.30}, "número"),
    ({"umbral_contactar_ya": 0.70}, "umbral_seguimiento"),
    ({"umbral_contactar_ya": 0.70, "umbral_seguimiento": 0.30, "umbral_seguimeinto": 0.2}, "umbral_seguimeinto"),
    ({"umbral_contactar_ya": 0.70, "umbral_seguimiento": 0.30,
      "acciones": {"contactar_ya": "Llamalo hoy.", "seguimiento": "Mandale el material."}}, "acciones"),
], ids=["invertidos", "iguales", "mayor_a_1", "negativo", "texto", "falta_uno", "clave_mal_escrita",
        "falta_una_accion"])
def test_invalid_thresholds_stop_the_agent_with_a_clear_reason(tmp_path, umbrales, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        cargar_ajustes(_archivo(tmp_path, **umbrales))


def test_keys_starting_with_underscore_are_notes_and_are_ignored(tmp_path):
    ajustes = cargar_ajustes(_archivo(tmp_path, _estado="Pendiente", umbral_contactar_ya=0.7,
                                      umbral_seguimiento=0.3))

    assert ajustes.umbral_contactar_ya == 0.7
