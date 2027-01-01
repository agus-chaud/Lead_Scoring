"""Rules shared by training, batch scoring, evaluation and the API.

The values live in reglas.json so the MCP server and the triage agent, which must not import
model code, read the same ones.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

_REGLAS = json.loads((Path(__file__).resolve().parent / "reglas.json").read_text(encoding="utf-8"))
# Contact cut for `prediccion`: it fits a team that can contact 40% of the leads, an assumption
# (DEC-013, 03_notebooks/10_Eleccion_del_Corte.ipynb).
UMBRAL: float = _REGLAS["umbral_prediccion"]
# A lead above any of these values is rejected (DEC-005).
MAXIMOS: dict[str, float] = _REGLAS["maximos"]


def prepara_datos(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the leads into accepted and rejected (extreme values), with the reason of rejection."""
    extremos = pd.Series(False, index=df.index)
    for columna, maximo in MAXIMOS.items():
        extremos |= df[columna] > maximo
    rechazados = df.loc[extremos].copy()
    rechazados["motivo_rechazo"] = "extremo_aprobado"
    return df.loc[~extremos].copy(), rechazados
