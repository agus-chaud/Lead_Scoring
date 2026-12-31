"""What the API does with input the model cannot score reliably."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.scoring import CATEGORIAS

RAIZ = Path(__file__).resolve().parents[2]
LEAD = json.loads((Path(__file__).resolve().parent / "test_payload.json").read_text(encoding="utf-8-sig"))[0]
client = TestClient(app)


@pytest.mark.parametrize("ruta", ["/predict", "/explain"])
def test_una_lista_vacia_se_rechaza_con_422(ruta):
    assert client.post(ruta, json=[]).status_code == 422


@pytest.mark.parametrize("ruta", ["/predict", "/explain"])
@pytest.mark.parametrize(
    "campo",
    ["visitas_total", "tiempo_en_site_total", "paginas_vistas_visita", "score_actividad", "score_perfil"],
)
def test_un_numero_negativo_se_rechaza_con_422_y_nombra_el_campo(ruta, campo):
    r = client.post(ruta, json=[{**LEAD, campo: -1}])

    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][-1] == campo


def test_una_categoria_desconocida_avisa_solo_en_su_lead_y_sin_repetir_el_texto():
    raro = {**LEAD, "id": 2, "ocupacion": "texto raro"}

    normal, avisado = client.post("/predict", json=[LEAD, raro]).json()

    assert normal["avisos"] == []
    assert len(avisado["avisos"]) == 1 and "ocupacion" in avisado["avisos"][0]
    assert "texto raro" not in avisado["avisos"][0]
    explicacion = client.post("/explain", json=[raro]).json()[0]
    assert explicacion["banderas"]["valores_no_reconocidos"] == ["ocupacion"]


def test_un_dato_faltante_no_se_informa_como_desconocido():
    lead = {k: v for k, v in LEAD.items() if k != "ocupacion"} | {"ambito": None}
    assert client.post("/predict", json=[lead]).json()[0]["avisos"] == []


def test_google_en_minuscula_es_el_mismo_valor_que_google():
    minuscula, mayuscula = client.post(
        "/predict", json=[{**LEAD, "fuente": "google"}, {**LEAD, "fuente": "Google"}]
    ).json()
    assert minuscula == mayuscula and minuscula["avisos"] == []


def test_las_categorias_son_las_de_los_datos_de_entrenamiento():
    train = pd.read_pickle(RAIZ / "02_datos/03_Entrenamiento/01_train_tablon_integrado.pkl")
    esperadas = {c: set(train[c].dropna()) for c in CATEGORIAS}
    esperadas["fuente"].discard("google")  # same value as "Google"
    assert {c: set(v) for c, v in CATEGORIAS.items()} == esperadas
