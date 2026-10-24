"""ScoringPort adapter: talks to the Lead Scoring MCP server over stdio (S4, DEC-018).

The agent never imports the model: every score comes from the MCP tools, which call the API.
"""
from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from triage.ports import ScoringError

SERVER_PATH = Path(__file__).resolve().parents[2] / "07_despliegue" / "mcp_server" / "server.py"
DEFAULT_API_URL = "http://127.0.0.1:8000"
# Upper bound for one tool call, so a stuck server cannot hang the agent.
TOOL_TIMEOUT = timedelta(seconds=30)


class McpScoring:
    def __init__(self, session: ClientSession) -> None:
        self._session = session

    @classmethod
    @asynccontextmanager
    async def connect(cls, api_url: str | None = None,
                      server_path: Path = SERVER_PATH) -> AsyncIterator[McpScoring]:
        """Start the MCP server as a subprocess and keep one session open while in use."""
        # The server only gets a minimal environment plus the API URL: no LLM keys leak into it.
        url = api_url or os.getenv("SCORING_API_URL", DEFAULT_API_URL)
        params = StdioServerParameters(
            command=sys.executable, args=[str(server_path)], env={"SCORING_API_URL": url}
        )
        async with stdio_client(params) as (lectura, escritura):
            async with ClientSession(lectura, escritura) as session:
                await session.initialize()
                yield cls(session)

    async def score(self, lead: dict[str, Any]) -> dict[str, Any]:
        return await self._call("score_lead", lead)

    async def explain(self, lead: dict[str, Any]) -> dict[str, Any]:
        return await self._call("explain_score", lead)

    async def _call(self, tool: str, lead: dict[str, Any]) -> dict[str, Any]:
        resultado = await self._session.call_tool(tool, lead, read_timeout_seconds=TOOL_TIMEOUT)
        if resultado.isError:
            texto = " ".join(getattr(parte, "text", "") for parte in resultado.content)
            raise ScoringError(texto.strip() or f"La herramienta {tool} falló sin detalle.")
        if resultado.structuredContent is None:
            raise ScoringError(f"La herramienta {tool} no devolvió datos estructurados.")
        return resultado.structuredContent
