from pathlib import Path
from typing import Any

import pytest

from fabrica import cli
from fabrica.aplicacion import casos_uso
from fabrica.config import ConfiguracionInvalida
from fabrica.dominio.tasks_md import SpecInvalida, TasksMdInvalido


@pytest.fixture
def llamadas(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[tuple[str, tuple[Any, ...]]]:
    """Reemplaza cada caso de uso por uno que anota sus argumentos y devuelve un código propio."""
    monkeypatch.chdir(tmp_path)
    registro: list[tuple[str, tuple[Any, ...]]] = []
    for codigo, nombre in enumerate(("run", "status", "rework", "merged", "board"), start=10):

        def falso(*args: Any, _n: str = nombre, _c: int = codigo) -> int:
            registro.append((_n, args))
            return _c

        monkeypatch.setattr(casos_uso, nombre, falso)
    return registro


CASOS = [
    (["run", "001", "us1"], 10, ("run", ("001", "us1", False))),
    (["run", "001-nucleo", "setup", "--aprobar"], 10, ("run", ("001-nucleo", "setup", True))),
    (["status"], 11, ("status", (None,))),
    (["status", "001-US1-b1"], 11, ("status", ("001-US1-b1",))),
    (["rework", "001-US1-b1"], 12, ("rework", ("001-US1-b1", None))),
    (["rework", "001-US1-b1", "usar la fecha"], 12, ("rework", ("001-US1-b1", "usar la fecha"))),
    (["merged", "001-US1-b1"], 13, ("merged", ("001-US1-b1",))),
    (["board"], 14, ("board", (None,))),
    (["board", "--puerto", "9000"], 14, ("board", (9000,))),
]


@pytest.mark.parametrize(("argv", "codigo", "llamada"), CASOS, ids=[" ".join(c[0]) for c in CASOS])
def test_cada_subcomando_llama_a_su_caso_de_uso(
    llamadas: list[tuple[str, tuple[Any, ...]]],
    tmp_path: Path,
    argv: list[str],
    codigo: int,
    llamada: tuple[str, tuple[Any, ...]],
) -> None:
    assert cli.main(argv) == codigo
    nombre, args = llamada
    assert llamadas == [(nombre, (tmp_path, *args))]


@pytest.mark.parametrize(
    "error",
    [
        ConfiguracionInvalida("gate.comandos", "necesita al menos un comando"),
        TasksMdInvalido(Path("tasks.md"), 12, "tarea mal formada"),
        SpecInvalida("no hay ninguna carpeta specs/009-*"),
    ],
    ids=["config", "tasks.md", "spec"],
)
def test_error_de_configuracion_sale_con_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    def falla(*args: Any) -> int:
        raise error

    monkeypatch.setattr(casos_uso, "status", falla)
    assert cli.main(["status"]) == 1
    assert str(error) in capsys.readouterr().err


@pytest.mark.parametrize("argv", [[], ["volar"], ["run", "001"], ["board", "--puerto", "x"]])
def test_error_de_uso_sale_con_1(argv: list[str]) -> None:
    assert cli.main(argv) == 1
