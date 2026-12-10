import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.adaptadores.claude_code import ClaudeCode

from ..conftest import Dobles
from .contrato_agente import ContratoAgente, Guion, pedido

pytestmark = pytest.mark.integration


@pytest.fixture
def agente() -> ClaudeCode:
    return ClaudeCode()


@pytest.fixture
def guion(dobles: Dobles) -> Guion:
    def fijar(datos: dict[str, Any]) -> None:
        dobles.guion_claude.write_text(json.dumps(datos), encoding="utf-8")

    return fijar


class TestClaudeCode(ContratoAgente):
    pass


def test_arma_la_linea_de_comandos_y_manda_el_prompt_por_stdin(
    agente: ClaudeCode, guion: Guion, tmp_path: Path
) -> None:
    registro = tmp_path / "registro.json"
    guion({"registro": str(registro)})
    sistema = tmp_path / "builder.md"
    sistema.write_text("reglas", encoding="utf-8")
    p = pedido(
        tmp_path,
        prompt="hacé T001 «ya»",
        prompt_sistema=sistema,
        dirs_extra=(tmp_path / "ronda-0",),
        herramientas_permitidas=("Read", "Bash(git commit:*)"),
        herramientas_denegadas=("Bash(git push:*)", "WebFetch"),
        sesion_a_retomar="s-1",
    )
    assert agente.ejecutar(p, tmp_path / "agente.log").ok
    visto = json.loads(registro.read_text(encoding="utf-8"))
    argv = visto["argv"]
    assert argv[0] == "-p"
    for opcion, valor in (
        ("--output-format", "stream-json"),
        ("--model", "modelo-de-prueba"),
        ("--append-system-prompt-file", str(sistema)),
        ("--add-dir", str(tmp_path / "ronda-0")),
        ("--allowedTools", "Read,Bash(git commit:*)"),
        ("--disallowedTools", "Bash(git push:*),WebFetch"),
        ("--resume", "s-1"),
    ):
        assert argv[argv.index(opcion) + 1] == valor
    assert "--verbose" in argv
    assert visto["stdin"] == "hacé T001 «ya»"


def test_si_el_agente_no_esta_instalado_devuelve_ok_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    r = ClaudeCode().ejecutar(pedido(tmp_path), tmp_path / "agente.log")
    assert not r.ok and r.error
