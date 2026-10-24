"""Fixtures that start the real Lead Scoring API and connect to the real MCP server."""
from __future__ import annotations

import asyncio

import pytest

from evals.servicios import api_local
from triage.mcp_scoring import McpScoring


@pytest.fixture(scope="session")
def api_url():
    """Run the FastAPI service once per test session, as the README starts it."""
    try:
        with api_local() as url:
            yield url
    except RuntimeError as exc:
        pytest.fail(str(exc))


@pytest.fixture(scope="session")
async def mcp_scoring(api_url):
    """One MCP stdio connection for the whole session: starting the server takes seconds.

    pytest-asyncio runs fixture setup and teardown in different tasks, but anyio (under
    the MCP client) must enter and exit the connection in the same task. A dedicated
    owner task holds the connection open until the session ends.
    """
    lista, cerrar, conexion = asyncio.Event(), asyncio.Event(), {}

    async def duena() -> None:
        async with McpScoring.connect(api_url=api_url) as scoring:
            conexion["scoring"] = scoring
            lista.set()
            await cerrar.wait()

    tarea = asyncio.create_task(duena())
    espera = asyncio.create_task(lista.wait())
    await asyncio.wait({tarea, espera}, return_when=asyncio.FIRST_COMPLETED)
    if tarea.done():
        espera.cancel()
        tarea.result()  # re-raises why the connection failed
    yield conexion["scoring"]
    cerrar.set()
    await tarea
