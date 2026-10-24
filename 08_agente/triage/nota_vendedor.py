"""What the seller reads: plain names, plain warnings and the fixed note layout (AGT-026, AGT-027).

The state and the result keep the technical text (field names, MCP warnings) for auditing;
only the delivered note is translated. Seller-facing strings are in neutral Spanish.
"""
from __future__ import annotations

import re

# Model fields as a non-technical seller would name them.
NOMBRES_VENDEDOR = {
    "origen": "forma de registro",
    "fuente": "canal de llegada",
    "no_enviar_email": "pedido de no recibir emails",
    "visitas_total": "cantidad de visitas al sitio",
    "tiempo_en_site_total": "tiempo en el sitio",
    "paginas_vistas_visita": "páginas vistas por visita",
    "ult_actividad": "última actividad",
    "ambito": "área de interés",
    "ocupacion": "ocupación",
    "score_actividad": "puntaje de actividad",
    "score_perfil": "puntaje de perfil",
    "descarga_lm": "descarga del material",
}
# Why each critical field is needed, in seller words; same facts as MOTIVOS_CRITICOS (ficha del modelo).
MOTIVOS_VENDEDOR = {
    "origen": "es de lo que más pesa en el puntaje; sin este dato, el puntaje es solo una estimación.",
    "no_enviar_email": "sin este dato el modelo supone que acepta emails, y el puntaje es solo una estimación.",
    "descarga_lm": "sin este dato el modelo supone que no lo descargó, y el puntaje es solo una estimación.",
    "tiempo_en_site_total": "es de lo que más pesa en el puntaje; sin este dato, el modelo usa un valor típico.",
    "ult_actividad": "es de lo que más pesa en el puntaje; sin este dato, el puntaje es menos preciso.",
}

# The technical warnings this project produces, and how each one reads for a seller.
_FALTANTES = re.compile(r"^Faltan datos de: (.+?)\. ")
_LEAKAGE = re.compile(r"^(.+?): el rendimiento del modelo depende")
_NO_RECONOCIDO = re.compile(r"^El valor de `(\w+)` no es reconocido")
_NO_VISTO = re.compile(r"^`(.+?)` en `(\w+)` es un valor real que el modelo no vio")
_DESCARTADO = re.compile(r"^Se descartó el campo `(.*)`: el modelo no lo usa\.$")


def nombre(campo: str) -> str:
    return NOMBRES_VENDEDOR.get(campo, campo)


def _lista(campos: str) -> str:
    nombres = [nombre(c.strip()) for c in campos.split(",")]
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]


def traducir_aviso(aviso: str) -> str:
    """One warning in seller words; an unknown warning is kept as it is rather than lost."""
    if m := _FALTANTES.match(aviso):
        return f"Nos faltan estos datos: {_lista(m.group(1))}. El puntaje es un poco menos preciso."
    if m := _LEAKAGE.match(aviso):
        return (f"Parte del puntaje se apoya en estos datos: {_lista(m.group(1))}. A veces se cargan "
                "después del primer contacto, así que tomalo con cautela.")
    if m := _NO_RECONOCIDO.match(aviso):
        return f"No reconocimos el valor cargado en «{nombre(m.group(1))}»; lo tomamos como dato faltante."
    if m := _NO_VISTO.match(aviso):
        return (f"«{m.group(1)}» en «{nombre(m.group(2))}» es un valor nuevo para el modelo; "
                "lo tomamos como dato faltante.")
    if m := _DESCARTADO.match(aviso):
        return f"Ignoramos el campo «{m.group(1)}», que el modelo no usa."
    return aviso


def impacto(multiplicador: float, cifra) -> str:
    """The odds multiplier as an effect on the chances, with the number written by code."""
    if 0.95 <= multiplicador <= 1.05:
        return "casi no cambia sus chances"
    if multiplicador > 1:
        return f"multiplica sus chances por {cifra(multiplicador)}"
    return f"divide sus chances por {cifra(1 / multiplicador)}"


def armar_nota(accion: str, cuerpo: str, pedir_datos: list[dict[str, str]], avisos: list[str]) -> str:
    """Fixed layout: what to do (and data to request), why, and what to keep in mind."""
    que_hacer = f"Qué hacer: {accion}"
    if pedir_datos:
        lineas = "\n".join(f"- {nombre(p['campo'])}: {MOTIVOS_VENDEDOR[p['campo']]}" for p in pedir_datos)
        que_hacer += ("\nEl puntaje es provisional: antes de decidir, conseguí estos datos y volvé a puntuar "
                      f"el lead.\n{lineas}")
    partes = [que_hacer, f"Por qué: {cuerpo.strip()}"]
    if avisos:
        partes.append("Tené en cuenta:\n" + "\n".join(f"- {traducir_aviso(a)}" for a in avisos))
    return "\n\n".join(partes)
