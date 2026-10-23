"""Input guardrail: decides what the MCP may see of a raw lead (AGT-007, AGT-014..AGT-016).

Categorical values go through a three-layer allowlist: values seen in training pass, obvious
variants are normalized to them, and known real-world values the model never saw are sent as
missing with their own warning. Anything else is also sent as missing, and its text is never
repeated. Impossible numbers reject the lead. Unknown fields are dropped.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

# Layer 1: values present in 02_datos/03_Entrenamiento/01_train_tablon_integrado.pkl.
CATEGORIAS_ENTRENAMIENTO: dict[str, tuple[str, ...]] = {
    "origen": ("API", "Landing Page Submission", "Lead Add Form", "Lead Import"),
    "fuente": (
        "Google", "Direct Traffic", "Chat", "Organic Search", "Reference", "Referral Sites",
        "Facebook", "bing", "Live Chat", "Press_Release", "Click2call", "Pay per Click Ads",
        "Social Media", "youtubechannel",
    ),
    "no_enviar_email": ("Yes", "No"),
    "ult_actividad": (
        "Email Opened", "SMS Sent", "Chat Conversation", "Page Visited on Website",
        "Converted to Lead", "Email Bounced", "Email Link Clicked", "Form Submitted on Website",
        "Unreachable", "Unsubscribed", "Had a Phone Conversation", "Approached upfront",
        "View in browser link Clicked", "Email Marked Spam", "Visited Booth in Tradeshow",
    ),
    "ambito": (
        "Select", "Finance Management", "Marketing Management", "Human Resource Management",
        "Operations Management", "Business Administration", "IT Projects Management",
        "Supply Chain Management", "Banking, Investment And Insurance", "Media and Advertising",
        "Travel and Tourism", "International Business", "Healthcare Management",
        "Hospitality Management", "E-COMMERCE", "Retail Management", "Rural and Agribusiness",
        "E-Business", "Services Excellence",
    ),
    "ocupacion": ("Unemployed", "Working Professional", "Student", "Other", "Housewife", "Businessman"),
    "descarga_lm": ("Yes", "No"),
}

# Layer 3: real values the model never saw. "blog", "Email Received" and "Resubscribed to emails"
# appear in validation.pkl but not in training; the rest are plausible values of the domain.
VALORES_NO_VISTOS: dict[str, tuple[str, ...]] = {
    "origen": ("Quick Add Form", "Web Form", "Manual Entry", "Event", "Partner Referral", "Chatbot"),
    "fuente": (
        "blog", "LinkedIn", "Instagram", "Twitter", "X", "TikTok", "YouTube", "WhatsApp",
        "Email Campaign", "Newsletter", "Webinar", "Event", "Partner", "Affiliate", "Bing Ads",
        "Google Ads", "Welingak Website", "WeLearn",
    ),
    "ult_actividad": (
        "Email Received", "Resubscribed to emails", "SMS Received", "Webinar Attended",
        "Meeting Scheduled", "Call Missed", "Demo Requested", "WhatsApp Message",
    ),
    "ambito": (
        "Data Science", "Business Analytics", "Digital Marketing", "Product Management",
        "Project Management", "Sales Management", "Information Technology",
        "Software Development", "Engineering", "Entrepreneurship", "Education", "Law",
        "Public Administration",
    ),
    "ocupacion": (
        "Retired", "Self Employed", "Freelancer", "Entrepreneur", "Business Owner", "Homemaker",
        "Intern", "Part-time Worker",
    ),
}

# Layer 2 for the Yes/No fields; the rest of layer 2 is the key normalization below.
SINONIMOS_SI_NO = {
    "yes": "Yes", "y": "Yes", "si": "Yes", "sí": "Yes", "true": "Yes", "1": "Yes",
    "no": "No", "n": "No", "false": "No", "0": "No",
}
# Explicit blanks: a missing value, not an unrecognized one. "Desconocido" is the pipeline's own fill.
VACIOS = {"", "desconocido", "null", "none", "nan", "n/a", "na", "-"}

# Upper bounds the API also enforces (outliers, possible bots); every number must be >= 0.
MAXIMOS = {"visitas_total": 30, "paginas_vistas_visita": 20}
CAMPOS_NUMERICOS = (
    "visitas_total", "tiempo_en_site_total", "paginas_vistas_visita", "score_actividad", "score_perfil",
)
CAMPOS_MODELO = ("id", *CATEGORIAS_ENTRENAMIENTO, *CAMPOS_NUMERICOS)

CAMPOS_CRITICOS = ("origen", "no_enviar_email", "descarga_lm", "tiempo_en_site_total", "ult_actividad")
# Fixed text taken from 07_despliegue/mcp_server/ficha_modelo.md; never written by the LLM (AGT-005).
_SIN_RESPALDO = "el resultado es una estimación sin respaldo en los datos de entrenamiento"
MOTIVOS_CRITICOS = {
    "origen": (
        "Es una de las señales que más separan a compradores de no compradores y nunca faltó al "
        "entrenar: sin este dato el modelo usa la categoría de referencia y " + _SIN_RESPALDO + "."
    ),
    "no_enviar_email": (
        "Nunca faltó al entrenar: sin este dato el modelo asume «No» y " + _SIN_RESPALDO + "."
    ),
    "descarga_lm": (
        "Nunca faltó al entrenar: sin este dato el modelo asume «No» y " + _SIN_RESPALDO + "."
    ),
    "tiempo_en_site_total": (
        "Es el dato numérico que más separa a compradores de no compradores: sin él el modelo "
        "usa la mediana y " + _SIN_RESPALDO + "."
    ),
    "ult_actividad": (
        "Es una de las señales que más separan a compradores de no compradores: sin este dato "
        "el score pierde precisión."
    ),
}


def _clave(texto: str) -> str:
    """Comparison key: case, edge spaces, repeated spaces, '_' and '-' do not matter."""
    return re.sub(r"\s+", " ", re.sub(r"[_-]", " ", texto)).strip().casefold()


_CANONICO = {campo: {_clave(v): v for v in valores} for campo, valores in CATEGORIAS_ENTRENAMIENTO.items()}
_NO_VISTO = {campo: {_clave(v): v for v in valores} for campo, valores in VALORES_NO_VISTOS.items()}


@dataclass
class ResultadoEntrada:
    lead: dict[str, Any] = field(default_factory=dict)
    rechazos: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    valores_no_vistos: list[dict[str, str]] = field(default_factory=list)
    pedir_datos: list[dict[str, str]] = field(default_factory=list)


def _categoria(campo: str, valor: Any, resultado: ResultadoEntrada) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, bool) and campo in ("no_enviar_email", "descarga_lm"):
        return "Yes" if valor else "No"
    if isinstance(valor, str):
        clave = _clave(valor)
        if clave in VACIOS:
            return None
        if clave in _CANONICO[campo]:
            return _CANONICO[campo][clave]
        if campo in ("no_enviar_email", "descarga_lm") and clave in SINONIMOS_SI_NO:
            return SINONIMOS_SI_NO[clave]
        if clave in _NO_VISTO.get(campo, {}):
            canonico = _NO_VISTO[campo][clave]
            resultado.valores_no_vistos.append({"campo": campo, "valor": canonico})
            resultado.avisos.append(
                f"`{canonico}` en `{campo}` es un valor real que el modelo no vio al entrenar; "
                "se trató como dato faltante."
            )
            return None
    # The received text is never repeated: it may be an injection attempt.
    resultado.avisos.append(f"El valor de `{campo}` no es reconocido; se trató como dato faltante.")
    return None


def _numero(campo: str, valor: Any, resultado: ResultadoEntrada) -> float | int | None:
    if valor is None:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        resultado.rechazos.append(f"`{campo}` debe ser un número.")
    elif not math.isfinite(valor):
        resultado.rechazos.append(f"`{campo}` debe ser un número finito.")
    elif valor < 0:
        resultado.rechazos.append(f"`{campo}` no puede ser negativo.")
    elif campo in MAXIMOS and valor > MAXIMOS[campo]:
        resultado.rechazos.append(
            f"`{campo}` no puede superar {MAXIMOS[campo]} (valor atípico que la API rechaza)."
        )
    else:
        return valor
    return None


def validar_lead(entrada: Any) -> ResultadoEntrada:
    """Validate one raw lead. If `rechazos` is empty, `lead` is the only thing the MCP may see."""
    resultado = ResultadoEntrada()
    if not isinstance(entrada, dict):
        resultado.rechazos.append("El lead debe ser un objeto JSON con sus campos.")
        return resultado

    lead_id = entrada.get("id")
    if not isinstance(lead_id, int) or isinstance(lead_id, bool):
        resultado.rechazos.append("El lead no tiene un `id` entero.")
    else:
        resultado.lead["id"] = lead_id

    for campo in entrada:
        if campo not in CAMPOS_MODELO:
            # The MCP would ignore it silently; this warning is the only trace (AGT-007).
            resultado.avisos.append(f"Se descartó el campo `{campo}`: el modelo no lo usa.")

    for campo in CATEGORIAS_ENTRENAMIENTO:
        valor = _categoria(campo, entrada.get(campo), resultado)
        if valor is not None:
            resultado.lead[campo] = valor
    for campo in CAMPOS_NUMERICOS:
        valor = _numero(campo, entrada.get(campo), resultado)
        if valor is not None:
            resultado.lead[campo] = valor

    resultado.pedir_datos = [
        {"campo": campo, "motivo": MOTIVOS_CRITICOS[campo]}
        for campo in CAMPOS_CRITICOS if campo not in resultado.lead
    ]
    if resultado.pedir_datos:
        faltan = ", ".join(p["campo"] for p in resultado.pedir_datos)
        resultado.avisos.append(
            f"Score provisional: faltan datos críticos ({faltan}). Lo ideal es volver a puntuar "
            "cuando se recuperen."
        )
    return resultado
