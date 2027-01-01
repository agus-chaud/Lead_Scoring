"""The shared rules (reglas.json) and the figures reentrenar.py writes in the model card."""
from __future__ import annotations

import numpy as np
import pandas as pd

import reentrenar
import reglas


def test_la_ficha_tiene_las_cifras_de_la_ultima_evaluacion():
    ficha = reentrenar.FICHA_PATH.read_text(encoding="utf-8")
    assert reentrenar.cifras_actuales() in ficha, "la ficha tiene cifras viejas: ejecutá reentrenar.py"


def test_reemplazar_cifras_solo_cambia_el_bloque_marcado():
    ficha = f"antes\n{reentrenar.INICIO}\nviejo\n{reentrenar.FIN}\ndespués\n"

    nueva = reentrenar.reemplazar_cifras(ficha, "nuevo")

    assert nueva == ficha.replace("viejo", "nuevo")


def test_los_extremos_se_separan_por_cualquiera_de_los_maximos_y_un_faltante_se_acepta():
    df = pd.DataFrame({
        "visitas_total": [30, 31, 1, np.nan], "paginas_vistas_visita": [20, 1, 21, np.nan],
    })

    aceptados, rechazados = reglas.prepara_datos(df)

    assert list(aceptados.index) == [0, 3]
    assert list(rechazados.index) == [1, 2]
    assert set(rechazados["motivo_rechazo"]) == {"extremo_aprobado"}


def test_la_ficha_menciona_los_maximos_vigentes():
    ficha = reentrenar.FICHA_PATH.read_text(encoding="utf-8")
    assert f"más de {reglas.MAXIMOS['visitas_total']} visitas" in ficha
    assert f"más de {reglas.MAXIMOS['paginas_vistas_visita']} páginas" in ficha


def test_la_ficha_menciona_el_corte_vigente():
    ficha = reentrenar.FICHA_PATH.read_text(encoding="utf-8")
    assert f"Si el score llega a {reglas.UMBRAL:g}".replace(".", ",") in ficha
