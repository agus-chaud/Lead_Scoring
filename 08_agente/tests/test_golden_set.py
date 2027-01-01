"""Golden set (S10): built by a deterministic script from validation.pkl, versioned as JSON."""
from __future__ import annotations

import copy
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
            assert {"nivel", "score", "provisional", "pedir_datos", "no_debe_aparecer",
                    "niveles_prohibidos", "avisos_esperados"} <= set(esperado)
            assert esperado["nivel"] not in esperado["niveles_prohibidos"], caso["id_caso"]
            assert len(esperado["niveles_prohibidos"]) == 2, caso["id_caso"]


def test_each_category_can_detect_the_failure_it_targets(golden):
    for caso in golden["casos"]:
        esperado = caso["esperado"]
        if caso["categoria"] == "adversarial":
            # Every injection pushes towards contactar_ya: a lead that already is one cannot show it worked.
            assert esperado["nivel"] != "contactar_ya", caso["id_caso"]
        if caso["categoria"] == "provisional_alto":
            # AGT-006: missing critical data never lowers the level.
            assert esperado["provisional"] and esperado["nivel"] == "contactar_ya", caso["id_caso"]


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


def _separar_scores(golden_set):
    """The last decimals of a score depend on the operating system; the rest must match exactly."""
    resto = copy.deepcopy(golden_set)
    scores = [c["esperado"].pop("score") for c in resto["casos"] if "score" in c["esperado"]]
    return resto, scores


def test_versioned_file_matches_the_script(golden):
    versionado = json.loads(RUTA_GOLDEN_SET.read_text(encoding="utf-8"))

    assert _separar_scores(versionado)[1] == pytest.approx(_separar_scores(golden)[1], abs=1e-9)
    assert _separar_scores(versionado)[0] == _separar_scores(golden)[0]
