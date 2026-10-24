"""Triage graph wiring: which node runs after which, and who decides the branches."""
from __future__ import annotations

from functools import partial
from typing import Any

from langgraph.graph import END, START, StateGraph

from triage import nodes
from triage.config import TriageConfig, cargar_ajustes
from triage.ports import LLMClient, ScoringPort
from triage.state import TriageState


# Routers are plain code: the LLM never chooses the path.
def _ruta_validacion(state: TriageState) -> str:
    return "rechazar" if state.get("estado") == "rechazado" else "puntuar"


def _ruta_puntuacion(state: TriageState) -> str:
    return "fin" if state.get("estado") == "error" else "explicar"


def _ruta_consistencia(state: TriageState, ajustes: TriageConfig) -> str:
    if state.get("estado") == "error":
        return "fin"
    diferencia = abs(state["score"]["score"] - state["explicacion"]["score"])
    return "error_consistencia" if diferencia > ajustes.tolerancia_score else "decidir"


def _ruta_guardrail(state: TriageState, ajustes: TriageConfig) -> str:
    if not state["fallas_guardrail"]:
        return "fin"
    if state["intentos_nota"] < ajustes.max_intentos_nota:
        return "reintentar"
    return "plantilla"


def build_graph(scoring: ScoringPort, llm: LLMClient, ajustes: TriageConfig | None = None):
    """Compile the graph with its dependencies injected (AGT-008).

    The settings travel as `ajustes`: LangGraph reserves the parameter name `config`
    for its own RunnableConfig and would try to fill it.
    """
    ajustes = ajustes or cargar_ajustes()
    builder = StateGraph(TriageState)

    builder.add_node("validar_entrada", nodes.validar_entrada)
    builder.add_node("rechazar", nodes.rechazar)
    builder.add_node("puntuar", partial(nodes.puntuar, scoring=scoring))
    builder.add_node("explicar", partial(nodes.explicar, scoring=scoring))
    builder.add_node("error_consistencia", nodes.error_consistencia)
    builder.add_node("decidir", partial(nodes.decidir, ajustes=ajustes))
    builder.add_node("redactar_nota", partial(nodes.redactar_nota, llm=llm, ajustes=ajustes))
    builder.add_node("guardrail_salida", partial(nodes.guardrail_salida, ajustes=ajustes))
    builder.add_node("nota_plantilla", partial(nodes.nota_plantilla, ajustes=ajustes))

    builder.add_edge(START, "validar_entrada")
    builder.add_conditional_edges(
        "validar_entrada", _ruta_validacion, {"rechazar": "rechazar", "puntuar": "puntuar"}
    )
    builder.add_edge("rechazar", END)
    builder.add_conditional_edges("puntuar", _ruta_puntuacion, {"fin": END, "explicar": "explicar"})
    builder.add_conditional_edges(
        "explicar",
        partial(_ruta_consistencia, ajustes=ajustes),
        {"fin": END, "error_consistencia": "error_consistencia", "decidir": "decidir"},
    )
    builder.add_edge("error_consistencia", END)
    builder.add_edge("decidir", "redactar_nota")
    builder.add_edge("redactar_nota", "guardrail_salida")
    builder.add_conditional_edges(
        "guardrail_salida",
        partial(_ruta_guardrail, ajustes=ajustes),
        {"fin": END, "reintentar": "redactar_nota", "plantilla": "nota_plantilla"},
    )
    builder.add_edge("nota_plantilla", END)
    return builder.compile()


async def triage_lead(lead: dict[str, Any], *, scoring: ScoringPort, llm: LLMClient,
                      ajustes: TriageConfig | None = None) -> dict[str, Any]:
    """Run the triage graph for one lead and return the final state."""
    return await build_graph(scoring, llm, ajustes).ainvoke({"lead_entrada": lead})
