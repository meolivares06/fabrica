import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso
from fabrica.dominio.modelos import Ok, ResultadoEtapa
from fabrica.infra.lock import adquirir
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from ..fakes.repos import git
from .conftest import TASKS, Proyecto, crear_proyecto

pytestmark = pytest.mark.integration

ID = "001-US1-b1"
RAMA = "fabrica/001-US1-b1"
TASKS_MD = "specs/001-demo/tasks.md"


@dataclass
class RevisarNula:
    """`revisar` llega con US3; el pipeline la exige (FR-015)."""

    nombre: str = "revisar"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        return Ok()


@pytest.fixture(autouse=True)
def revisar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(arranque.ETAPAS, "revisar", RevisarNula)


def _respuesta(monkeypatch: pytest.MonkeyPatch, texto: str) -> list[str]:
    preguntas: list[str] = []

    def input_falso(prompt: str = "") -> str:
        preguntas.append(prompt)
        return texto

    monkeypatch.setattr("builtins.input", input_falso)
    return preguntas


def _almacen(p: Proyecto) -> AlmacenJson:
    return AlmacenJson(p.raiz / ".fabrica" / "estado")


def _ramas(p: Proyecto) -> str:
    return git(p.raiz, "branch", "-a") + git(p.repos.remoto, "branch")


def _builder(dobles: Dobles, p: Proyecto, informe: dict[str, Any] | None = None) -> None:
    hechas = TASKS.replace("- [ ] T002 ", "- [X] T002 ")
    guion = {
        "commits": [
            {
                "mensaje": "test: saludo (T002)\n\nTDD: rojo",
                "archivos": {
                    "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n",
                    TASKS_MD: hechas,
                },
            },
            {
                "mensaje": "feat: saludo (T003)\n\nTDD: verde",
                "archivos": {
                    "app/saludo.py": "HOLA = 'hola'\n",
                    TASKS_MD: hechas.replace("- [ ] T003 ", "- [X] T003 "),
                },
            },
        ]
        if informe is None
        else [],
        "informe": {
            "ruta": str(p.raiz / ".fabrica" / "estado" / ID / "ronda-0" / "informe.json"),
            "contenido": informe or {"estado": "hecho", "tareas": ["T002", "T003"]},
        },
    }
    dobles.guion_claude.write_text(json.dumps(guion), encoding="utf-8")


def test_sin_aprobacion_muestra_el_plan_y_no_crea_rama(
    proyecto: Proyecto, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    preguntas = _respuesta(monkeypatch, "n")
    assert casos_uso.run(proyecto.raiz, "001", "us1", aprobar=False) == 4
    assert preguntas
    salida = capsys.readouterr().out
    for esperado in ("T002", "T003", RAMA, "lint"):
        assert esperado in salida
    assert "T004" not in salida
    assert "fabrica/" not in _ramas(proyecto)
    assert _almacen(proyecto).listar() == []


def test_con_aprobar_recorre_el_pipeline_y_deja_un_pr_en_borrador(
    proyecto: Proyecto, dobles: Dobles, monkeypatch: pytest.MonkeyPatch
) -> None:
    preguntas = _respuesta(monkeypatch, "n")
    _builder(dobles, proyecto)
    assert casos_uso.run(proyecto.raiz, "001", "US1", aprobar=True) == 0
    assert preguntas == []

    (pr,) = json.loads(dobles.estado_gh.read_text("utf-8"))["prs"]
    assert (pr["headRefName"], pr["baseRefName"], pr["isDraft"]) == (RAMA, "main", True)
    tasks = git(proyecto.repos.remoto, "show", f"{RAMA}:{TASKS_MD}")
    assert "- [X] T002" in tasks and "- [X] T003" in tasks and "- [ ] T004" in tasks

    almacen = _almacen(proyecto)
    t = almacen.cargar(ID)
    assert t is not None
    assert t.plan_aprobado_en is not None
    assert t.pr is not None and t.pr.url == pr["url"]
    assert t.bloque.tareas == ("T002", "T003")
    etapas = [e.datos["etapa"] for e in almacen.eventos(ID) if e.tipo == "etapa_terminada"]
    assert etapas == [
        "preparar",
        "gate_base",
        "construir",
        "verificar",
        "gate",
        "publicar",
        "revisar",
    ]
    tipos = [e.tipo for e in almacen.eventos(ID)]
    assert tipos[:2] == ["trabajo_creado", "plan_aprobado"]
    assert "pr_abierto" in tipos


def test_un_bloqueo_sale_con_2_y_run_de_nuevo_no_crea_otro_trabajo(
    proyecto: Proyecto,
    dobles: Dobles,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    preguntas = _respuesta(monkeypatch, "s")
    _builder(dobles, proyecto, {"estado": "bloqueado", "pregunta": "¿El saludo lleva nombre?"})
    assert casos_uso.run(proyecto.raiz, "001", "US1", aprobar=False) == 2
    assert len(preguntas) == 1
    assert "¿El saludo lleva nombre?" in capsys.readouterr().out
    assert casos_uso.run(proyecto.raiz, "001", "US1", aprobar=False) == 2
    assert len(preguntas) == 1
    assert _almacen(proyecto).listar() == [ID]


def test_una_unidad_sin_tareas_pendientes_no_crea_trabajo(tmp_path: Path) -> None:
    hecha = TASKS.replace("- [ ] T002 ", "- [X] T002 ").replace("- [ ] T003 ", "- [X] T003 ")
    p = crear_proyecto(tmp_path, tasks=hecha)
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    assert _almacen(p).listar() == []
    assert "fabrica/" not in _ramas(p)


def test_una_fase_sin_historia_pendiente_en_la_base_impide_empezar(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = crear_proyecto(tmp_path, tasks=TASKS.replace("- [X] T001 ", "- [ ] T001 "))
    # En el checkout local ya figura hecha, pero manda la rama base.
    (p.raiz / TASKS_MD).write_text(TASKS, encoding="utf-8")
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 1
    assert "setup" in capsys.readouterr().err
    assert _almacen(p).listar() == []


def test_otro_proceso_con_el_trabajo_sale_con_3(proyecto: Proyecto, dobles: Dobles) -> None:
    _builder(dobles, proyecto)
    with adquirir(_almacen(proyecto).carpeta(ID)):
        assert casos_uso.run(proyecto.raiz, "001", "US1", aprobar=True) == 3


def test_una_unidad_inexistente_sale_con_1(proyecto: Proyecto) -> None:
    assert casos_uso.run(proyecto.raiz, "001", "US9", aprobar=True) == 1
