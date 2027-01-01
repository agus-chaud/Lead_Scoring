"""Genera docs/img/compradores_alcanzados.png desde la evaluación guardada del modelo.

Necesita matplotlib (pip install matplotlib). Ejecutalo después de reentrenar:
    python docs/generar_grafico.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
EVALUACION = ROOT / "06_resultados" / "Modelizacion" / "evaluacion_validacion.json"
SALIDA = ROOT / "docs" / "img" / "compradores_alcanzados.png"

TINTA, TINTA_SUAVE, AZUL, GRIS = "#191919", "#666666", "#257de0", "#b4b4b4"


def main() -> None:
    evaluacion = json.loads(EVALUACION.read_text(encoding="utf-8"))
    metricas = evaluacion["metricas"]
    contactados = metricas["proporcion_predicha_compra"]
    # Contactar al azar a una parte de los leads alcanza, en promedio, a esa misma parte de los compradores.
    filas = [("Eligiendo con el modelo", metricas["recall"], AZUL), ("Eligiendo al azar", contactados, GRIS)]
    leads = f"{evaluacion['filas_evaluadas']:,}".replace(",", ".")

    fig, ax = plt.subplots(figsize=(10, 3.9), dpi=160)
    fig.subplots_adjust(left=0.27, right=0.95, top=0.68, bottom=0.14)
    for posicion, (_, valor, color) in enumerate(filas):
        ax.barh(posicion, valor, height=0.5, color=color)
        ax.text(valor + 0.012, posicion, f"{valor:.0%}".replace("%", " %"), va="center", fontsize=20,
                fontweight="bold", color=TINTA)
    ax.set_yticks(range(len(filas)), [nombre for nombre, _, _ in filas], fontsize=14, color=TINTA)
    ax.set_ylim(1.5, -0.5)
    ax.set_xlim(0, 1)
    ax.set_xticks([])
    ax.tick_params(length=0)
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.spines["left"].set_color(GRIS)

    fig.text(0.03, 0.9, f"Contactando a 4 de cada 10 personas, se llega al {metricas['recall']:.0%}".replace("%", " %")
             + " de los compradores", fontsize=18, fontweight="bold", color=TINTA)
    fig.text(0.03, 0.79, "Parte de los compradores a la que se llega con la misma cantidad de contactos",
             fontsize=13, color=TINTA_SUAVE)
    fig.text(0.03, 0.04, f"Medido en {leads} personas que el modelo no había visto. Algunos de sus datos quizás se cargan después del primer contacto.",
             fontsize=11, color=TINTA_SUAVE)
    if round(contactados * 10) != 4:
        raise ValueError(f"Se contacta al {contactados:.0%}: actualizá el título del gráfico.")
    fig.savefig(SALIDA, facecolor="white")


if __name__ == "__main__":
    main()
