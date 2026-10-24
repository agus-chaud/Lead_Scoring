"""Start the real Lead Scoring API locally, for the integration tests and the eval runner."""
from __future__ import annotations

import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

API_DIR = Path(__file__).resolve().parents[2] / "07_despliegue" / "api"
STARTUP_TIMEOUT_SECONDS = 60


def _puerto_libre() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def api_local() -> Iterator[str]:
    """Run the FastAPI service as the README starts it and yield its URL."""
    port = _puerto_libre()
    proceso = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--app-dir", "..", "--port", str(port)],
        cwd=API_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    limite = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    try:
        while True:
            if proceso.poll() is not None:
                raise RuntimeError(f"La API terminó al arrancar con código {proceso.returncode}.")
            try:
                if httpx.get(f"{url}/health").status_code == 200:
                    break
            except httpx.TransportError:
                pass
            if time.monotonic() > limite:
                raise RuntimeError(f"La API no respondió /health en {STARTUP_TIMEOUT_SECONDS} s.")
            time.sleep(0.3)
        yield url
    finally:
        proceso.terminate()
        proceso.wait(timeout=10)
