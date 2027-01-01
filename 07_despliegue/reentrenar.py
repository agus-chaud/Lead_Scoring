"""Retrain the production model and refresh everything that depends on it, in one command:

    python 07_despliegue/reentrenar.py

Steps: train the artifact, regenerate the reference of /explain, evaluate once on
validation.pkl and rewrite the performance figures of the model card. It stops at the first
step that fails.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
RESULTADOS = CARPETA.parent / "06_resultados" / "Modelizacion"
FICHA_PATH = CARPETA / "mcp_server" / "ficha_modelo.md"
INICIO = "<!-- cifras:inicio (las escribe 07_despliegue/reentrenar.py) -->"
FIN = "<!-- cifras:fin -->"
PASOS = [
    ("Entrenar el modelo", ["01_reentrenamiento.py"]),
    ("Regenerar la referencia de /explain", ["-m", "api.generar_referencia"]),
    ("Evaluar en validation.pkl", ["03_evaluar_validacion.py"]),
]


def _decimal(valor: float) -> str:
    return f"{valor:.3f}".replace(".", ",")


def _porcentaje(valor: float) -> str:
    return f"{valor * 100:.1f}%".replace(".", ",")


def _de_100(valor: float) -> int:
    return round(valor * 100)


def texto_cifras(evaluacion: dict, auc_cv: float) -> str:
    """The performance figures of the model card, in plain language."""
    m = evaluacion["metricas"]
    filas = f"{evaluacion['filas_evaluadas']:,}".replace(",", ".")
    top10, top20, top30 = (m[f"top_{n}pct"] for n in (10, 20, 30))
    umbral = f"{evaluacion['umbral']:g}".replace(".", ",")
    return f"""\
Medido una sola vez sobre {filas} leads que el modelo nunca vio (el 30% reservado para validar):

- **Capacidad de ordenar (AUC): {_decimal(m['roc_auc'])}.** Si tomás un lead que compró y uno que no, el modelo le da más score al comprador el {_porcentaje(m['roc_auc'])} de las veces. Durante el desarrollo, con validación cruzada, había dado {_decimal(auc_cv)}.
- **Si se prioriza por score:** entre el 10% de leads con más score compra el {_de_100(top10['tasa_compra'])}% y se capturan el {_de_100(top10['compradores_capturados'])}% de todos los compradores. En el 20% superior compra el {_de_100(top20['tasa_compra'])}% ({_de_100(top20['compradores_capturados'])}% de los compradores). En el 30% superior compra el {_de_100(top30['tasa_compra'])}% ({_de_100(top30['compradores_capturados'])}% de los compradores). Sin modelo, compra el {_porcentaje(m['tasa_base'])}.
- **Con el corte en {umbral}:** acierta {_de_100(m['accuracy'])} de cada 100 leads. De cada 100 que marca como compradores, {_de_100(m['precision'])} compran (precisión). De cada 100 compradores reales, detecta {_de_100(m['recall'])} (recall)."""


def cifras_actuales() -> str:
    evaluacion = json.loads((RESULTADOS / "evaluacion_validacion.json").read_text(encoding="utf-8"))
    config = json.loads((RESULTADOS / "config_mejor_modelo.json").read_text(encoding="utf-8"))
    return texto_cifras(evaluacion, config["metricas_cv"]["roc_auc_mean"])


def reemplazar_cifras(ficha: str, cifras: str) -> str:
    antes, resto = ficha.split(INICIO)
    _, despues = resto.split(FIN)
    return f"{antes}{INICIO}\n{cifras}\n{FIN}{despues}"


def main() -> None:
    for nombre, argumentos in PASOS:
        print(f"\n== {nombre}", flush=True)
        subprocess.run([sys.executable, *argumentos], cwd=CARPETA, check=True)
    print("\n== Actualizar las cifras de la ficha del modelo")
    ficha = FICHA_PATH.read_text(encoding="utf-8")
    FICHA_PATH.write_text(reemplazar_cifras(ficha, cifras_actuales()), encoding="utf-8")
    print(
        "\nListo. Falta a mano: las cifras del README y de docs/resultados.md, docs/generar_grafico.py y, si cambió config_mejor_modelo.json, "
        "la descripción del modelo en la ficha. Después corré los tests."
    )


if __name__ == "__main__":
    main()
