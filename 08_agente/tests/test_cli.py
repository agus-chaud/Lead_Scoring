"""CLI `python -m triage --input lead.json` (S12, AGT-002): a thin layer over triage_lead."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes import FakeLLM
from tests.test_mcp_integration import LEAD
from triage.__main__ import main

EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "lead.json"


def _archivo(tmp_path, contenido: str):
    ruta = tmp_path / "lead.json"
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


@pytest.mark.integration
@pytest.mark.parametrize("como_json", [False, True], ids=["nota", "json"])
def test_readme_example_lead_prints_the_note_or_the_full_result_and_exits_0(capsys, api_url, como_json):
    # The same file the README tells people to use, so the documented command keeps working.
    args = ["--input", str(EJEMPLO), "--api-url", api_url]

    codigo = main(args + (["--json"] if como_json else []), llm=FakeLLM(["Nota de prueba."]))

    salida = capsys.readouterr().out
    assert codigo == 0
    if como_json:
        resultado = json.loads(salida)
        assert resultado["estado"] == "ok" and resultado["nota"].startswith("Qué hacer:")
    else:
        assert salida.startswith("Qué hacer:") and "Por qué: Nota de prueba." in salida


@pytest.mark.integration
def test_rejected_lead_prints_the_reason_and_exits_1(tmp_path, capsys, api_url):
    ruta = _archivo(tmp_path, json.dumps({**LEAD, "visitas_total": 31}))

    codigo = main(["--input", str(ruta), "--api-url", api_url], llm=FakeLLM())

    assert codigo == 1
    assert "visitas_total" in capsys.readouterr().err


def test_file_that_is_not_json_exits_1_with_a_clear_message(tmp_path, capsys):
    codigo = main(["--input", str(_archivo(tmp_path, "esto no es json"))], llm=FakeLLM())

    assert codigo == 1
    assert "no es un JSON válido" in capsys.readouterr().err
