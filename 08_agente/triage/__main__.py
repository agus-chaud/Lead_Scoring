"""CLI over triage_lead (S12, AGT-002, AGT-028).

Run from 08_agente/ with the API already running (see the root README):
    ..\\.venv\\Scripts\\python.exe -m triage --input lead.json
    ..\\.venv\\Scripts\\python.exe -m triage --input lead.json --json

Exit code 0 when the lead got a note; 1 when it was rejected, the scoring failed or the input is unreadable.
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import sys
from pathlib import Path
from typing import Any

from triage.config import cargar_ajustes
from triage.graph import triage_lead
from triage.llm import crear_cliente_llm
from triage.mcp_scoring import DEFAULT_API_URL, McpScoring
from triage.ports import LLMClient


def _leer_lead(ruta: Path) -> Any:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"No existe el archivo {ruta}.") from None
    except json.JSONDecodeError:
        raise SystemExit(f"{ruta} no es un JSON válido.") from None


async def _ejecutar(args: argparse.Namespace, llm: LLMClient) -> dict[str, Any]:
    ajustes = cargar_ajustes()
    if args.modelo:
        ajustes = dataclasses.replace(ajustes, modelo_nota=args.modelo)
    lead = _leer_lead(Path(args.input))
    async with McpScoring.connect(api_url=args.api_url) as scoring:
        return await triage_lead(lead, scoring=scoring, llm=llm, ajustes=ajustes)


def main(argv: list[str] | None = None, *, llm: LLMClient | None = None) -> int:
    """Entry point; `llm` lets tests inject a double instead of a paid provider."""
    parser = argparse.ArgumentParser(prog="python -m triage",
                                     description="Clasifica un lead y redacta la nota para el vendedor.")
    parser.add_argument("--input", required=True, help="Archivo JSON con un lead (un objeto).")
    parser.add_argument("--json", action="store_true", help="Imprimir el resultado completo en JSON.")
    parser.add_argument("--api-url", default=None,
                        help=f"URL de la API de scoring (por defecto SCORING_API_URL o {DEFAULT_API_URL}).")
    parser.add_argument("--proveedor", default="anthropic", choices=["anthropic", "openai", "gemini"])
    parser.add_argument("--modelo", help="Modelo que redacta la nota (por defecto, el de la configuración).")
    args = parser.parse_args(argv)

    try:
        resultado = asyncio.run(_ejecutar(args, llm or crear_cliente_llm(args.proveedor)))
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2, default=str))
    elif resultado.get("estado") == "ok":
        print(resultado["nota"])
    if resultado.get("estado") != "ok":
        print(f"{resultado.get('estado')}: {resultado.get('motivo', '')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
