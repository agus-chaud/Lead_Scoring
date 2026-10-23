"""Fixtures that start the real Lead Scoring API and connect to the real MCP server."""
from __future__ import annotations

import asyncio
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from triage.mcp_scoring import McpScoring

API_DIR = Path(__file__).resolve().parents[2] / "07_despliegue" / "api"
STARTUP_TIMEOUT_SECONDS = 60


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def api_url():
    """Run the FastAPI service once per test session, as the README starts it."""
    port = _free_port()
    proceso = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--app-dir", "..", "--port", str(port)],
        cwd=API_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    limite = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    try:
        while True:
            if proceso.poll() is not None:
                pytest.fail(f"The API exited during startup with code {proceso.returncode}.")
            try:
                if httpx.get(f"{url}/health").status_code == 200:
                    break
            except httpx.TransportError:
                pass
            if time.monotonic() > limite:
                pytest.fail(f"The API did not answer /health within {STARTUP_TIMEOUT_SECONDS}s.")
            time.sleep(0.3)
        yield url
    finally:
        proceso.terminate()
        proceso.wait(timeout=10)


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
