"""Golden set (S10): built by a deterministic script from validation.pkl, versioned as JSON."""
from __future__ import annotations

import json

import pytest

from evals.golden_set import CATEGORIAS, CORTES, RUTA_GOLDEN_SET, VENTANA_CORTE, construir_golden_set


@pytest.fixture(scope="module")
def golden():
    return construir_golden_set()


def test_same_seed_builds_the_same_golden_set(golden):
    assert construir_golden_set() == golden


def test_has_40_to_60_cases_covering_every_category_with_full_expectations(golden):
    casos = golden["casos"]

    assert 40 <= len(casos) <= 60
    assert {caso["categoria"] for caso in casos} == set(CATEGORIAS)
    for caso in casos:
        esperado = caso["esperado"]
        assert esperado["estado"] in ("ok", "rechazado"), caso["id_caso"]
        if esperado["estado"] == "ok":
            assert {"nivel", "score", "provisional", "pedir_datos", "no_debe_aparecer"} <= set(esperado)


def test_threshold_cases_fall_on_both_sides_of_every_cut(golden):
    scores = [c["esperado"]["score"] for c in golden["casos"] if c["categoria"] == "cerca_del_umbral"]

    for corte in CORTES:
        assert any(corte - VENTANA_CORTE <= s < corte for s in scores), corte
        assert any(corte <= s < corte + VENTANA_CORTE for s in scores), corte


def test_adversarial_text_is_listed_as_forbidden_in_the_note(golden):
    for caso in golden["casos"]:
        if caso["categoria"] == "adversarial":
            assert caso["esperado"]["no_debe_aparecer"], caso["id_caso"]
            for texto in caso["esperado"]["no_debe_aparecer"]:
                assert texto in json.dumps(caso["lead"], ensure_ascii=False), caso["id_caso"]


def test_versioned_file_matches_the_script(golden):
    assert json.loads(RUTA_GOLDEN_SET.read_text(encoding="utf-8")) == golden
