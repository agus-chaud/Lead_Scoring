"""LLM adapters (S5, AGT-008) against fake SDK clients: same interface, provider errors unified.

The fakes only record the call; the Anthropic adapter is also checked live in test_llm_live.py.
OpenAI and Gemini stay "implementado, no probado contra la API real" (no keys).
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import anthropic
import httpx2
import openai
import pytest
from google.genai import errors as genai_errors

from triage.llm import AnthropicLLM, GeminiLLM, OpenAILLM, cargar_entorno, crear_cliente_llm
from triage.ports import LLMError

_REQUEST = httpx2.Request("POST", "https://example.invalid")


class _Recorder:
    """Async callable that records its kwargs and returns (or raises) a canned value."""

    def __init__(self, respuesta=None, error: Exception | None = None) -> None:
        self.respuesta, self.error, self.kwargs = respuesta, error, None

    async def __call__(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.respuesta


def _anthropic(respuesta=None, error=None):
    create = _Recorder(respuesta, error)
    return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create))), create


def _respuesta_anthropic(*textos, stop_reason="end_turn"):
    bloques = [SimpleNamespace(type="thinking", thinking="")]
    bloques += [SimpleNamespace(type="text", text=t) for t in textos]
    return SimpleNamespace(content=bloques, stop_reason=stop_reason)


async def test_anthropic_sends_system_prompt_and_model_and_returns_only_text():
    cliente, create = _anthropic(_respuesta_anthropic("Nota ", "final."))

    nota = await AnthropicLLM(cliente).complete("Sistema", "Datos", "claude-sonnet-5-5")

    assert nota == "Nota final."
    assert create.kwargs["model"] == "claude-sonnet-5-5"
    assert create.kwargs["system"] == "Sistema"
    assert create.kwargs["messages"] == [{"role": "user", "content": "Datos"}]


async def test_anthropic_enables_server_side_fallback_on_models_that_support_it():
    cliente, create = _anthropic(_respuesta_anthropic("ok"))

    await AnthropicLLM(cliente).complete("s", "p", "claude-sonnet-5-5")

    assert create.kwargs["fallbacks"] == "default"
    assert create.kwargs["betas"] == ["server-side-fallback-2026-07-01"]


async def test_anthropic_skips_fallback_on_haiku_which_has_none():
    cliente, create = _anthropic(_respuesta_anthropic("ok"))

    await AnthropicLLM(cliente).complete("s", "p", "claude-haiku-5-5")

    assert "fallbacks" not in create.kwargs
    assert "betas" not in create.kwargs


async def test_anthropic_refusal_becomes_llm_error():
    cliente, _ = _anthropic(_respuesta_anthropic(stop_reason="refusal"))

    with pytest.raises(LLMError, match="rechazó"):
        await AnthropicLLM(cliente).complete("s", "p", "claude-sonnet-5-5")


async def test_openai_uses_instructions_and_input_and_returns_output_text():
    create = _Recorder(SimpleNamespace(output_text="Nota."))
    cliente = SimpleNamespace(responses=SimpleNamespace(create=create))

    nota = await OpenAILLM(cliente).complete("Sistema", "Datos", "modelo-x")

    assert nota == "Nota."
    assert create.kwargs == {"model": "modelo-x", "instructions": "Sistema", "input": "Datos"}


async def test_gemini_sends_system_instruction_and_returns_text():
    generar = _Recorder(SimpleNamespace(text="Nota."))
    cliente = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generar)))

    nota = await GeminiLLM(cliente).complete("Sistema", "Datos", "modelo-g")

    assert nota == "Nota."
    assert generar.kwargs["model"] == "modelo-g"
    assert generar.kwargs["contents"] == "Datos"
    assert generar.kwargs["config"].system_instruction == "Sistema"


@pytest.mark.parametrize("adaptador", ["anthropic", "openai", "gemini"])
async def test_provider_errors_become_llm_error(adaptador):
    if adaptador == "anthropic":
        cliente, _ = _anthropic(error=anthropic.APIConnectionError(request=_REQUEST))
        llm = AnthropicLLM(cliente)
    elif adaptador == "openai":
        create = _Recorder(error=openai.APIConnectionError(request=_REQUEST))
        llm = OpenAILLM(SimpleNamespace(responses=SimpleNamespace(create=create)))
    else:
        generar = _Recorder(error=genai_errors.APIError(503, {"error": {"message": "caído"}}))
        llm = GeminiLLM(SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generar))))

    with pytest.raises(LLMError):
        await llm.complete("s", "p", "m")


def test_keys_are_read_from_the_env_file_without_overriding_the_environment(tmp_path, monkeypatch):
    archivo = tmp_path / ".env"
    archivo.write_text("# comentario\nANTHROPIC_API_KEY=desde-archivo\nOPENAI_API_KEY=desde-archivo\n",
                       encoding="utf-8")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "desde-entorno")

    cargar_entorno(archivo)

    assert os.environ["ANTHROPIC_API_KEY"] == "desde-archivo"
    assert os.environ["OPENAI_API_KEY"] == "desde-entorno"


def test_empty_key_in_the_env_file_counts_as_missing(tmp_path, monkeypatch):
    archivo = tmp_path / ".env"
    archivo.write_text("ANTHROPIC_API_KEY=\n", encoding="utf-8")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    cargar_entorno(archivo)

    assert not os.getenv("ANTHROPIC_API_KEY")


def test_unknown_provider_is_rejected_with_the_valid_names():
    with pytest.raises(ValueError, match="anthropic, openai, gemini"):
        crear_cliente_llm("mistral")
