"""LLMClient adapters for Anthropic, OpenAI and Gemini (S5, AGT-008, AGT-018).

Each adapter hides one SDK behind `complete(system, prompt, model)` and turns every provider
failure into LLMError, so the graph never imports an SDK. API keys come from each SDK's own
environment variables (ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY).
OpenAI and Gemini: implementado, no probado contra la API real.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from triage.ports import LLMClient, LLMError

# Git-ignored file where the user pastes the keys; a variable already in the environment wins.
RUTA_ENV = Path(__file__).resolve().parents[1] / ".env"
# A short note: generous enough that the cap never truncates it.
MAX_TOKENS_NOTA = 4000
# Models that accept server-side refusal fallback; Haiku 5.5 has none.
MODELOS_CON_FALLBACK = {"claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


class AnthropicLLM:
    def __init__(self, cliente: Any | None = None) -> None:
        if cliente is None:
            import anthropic

            cliente = anthropic.AsyncAnthropic()
        self._cliente = cliente

    async def complete(self, system: str, prompt: str, model: str) -> str:
        import anthropic

        extra: dict[str, Any] = {}
        if model in MODELOS_CON_FALLBACK:
            # On a policy decline the API retries on a fallback model inside the same call.
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            respuesta = await self._cliente.beta.messages.create(
                model=model,
                max_tokens=MAX_TOKENS_NOTA,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                # Thinking cannot be disabled on current models; a short note needs little of it.
                output_config={"effort": "medium"},
                **extra,
            )
        except anthropic.APIError as exc:
            raise LLMError(f"El proveedor anthropic no respondió ({type(exc).__name__}).") from exc
        if respuesta.stop_reason == "refusal":
            raise LLMError("El modelo rechazó redactar la nota.")
        return "".join(bloque.text for bloque in respuesta.content if bloque.type == "text")


class OpenAILLM:
    def __init__(self, cliente: Any | None = None) -> None:
        if cliente is None:
            import openai

            cliente = openai.AsyncOpenAI()
        self._cliente = cliente

    async def complete(self, system: str, prompt: str, model: str) -> str:
        import openai

        try:
            respuesta = await self._cliente.responses.create(model=model, instructions=system, input=prompt)
        except openai.OpenAIError as exc:
            raise LLMError(f"El proveedor openai no respondió ({type(exc).__name__}).") from exc
        return respuesta.output_text


class GeminiLLM:
    def __init__(self, cliente: Any | None = None) -> None:
        if cliente is None:
            from google import genai

            cliente = genai.Client()
        self._cliente = cliente

    async def complete(self, system: str, prompt: str, model: str) -> str:
        from google.genai import errors, types

        try:
            respuesta = await self._cliente.aio.models.generate_content(
                model=model, contents=prompt, config=types.GenerateContentConfig(system_instruction=system)
            )
        except errors.APIError as exc:
            raise LLMError(f"El proveedor gemini no respondió ({type(exc).__name__}).") from exc
        return respuesta.text or ""


_ADAPTADORES = {"anthropic": AnthropicLLM, "openai": OpenAILLM, "gemini": GeminiLLM}


def cargar_entorno(ruta: Path = RUTA_ENV) -> None:
    """Copy the keys of the .env file into the environment, without overriding what is set.

    An empty value ("ANTHROPIC_API_KEY=") is skipped, so the key still counts as missing.
    """
    for clave, valor in dotenv_values(ruta).items():
        if valor and clave not in os.environ:
            os.environ[clave] = valor


def crear_cliente_llm(proveedor: str = "anthropic") -> LLMClient:
    """Build the adapter for a provider name; the SDK reads its key from the environment."""
    if proveedor not in _ADAPTADORES:
        raise ValueError(f"Proveedor desconocido: elegí uno de {', '.join(_ADAPTADORES)}.")
    cargar_entorno()
    return _ADAPTADORES[proveedor]()
