"""Proyecto git de ejemplo con `.fabrica/`, spec y tasks, y el contexto de una etapa."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.adaptadores.claude_code import ClaudeCode
from fabrica.adaptadores.gate_shell import GateShell
from fabrica.adaptadores.github_gh import GithubGh
from fabrica.config import cargar
from fabrica.dominio import tasks_md
from fabrica.dominio.eventos import ahora
from fabrica.dominio.modelos import Bloque, EstadoEtapa, Trabajo
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..fakes.repos import Repos, commit, crear_repos, git

NOMBRES = {"preparar", "gate_base", "construir", "verificar", "gate", "publicar", "revisar"}
PIPELINE = ["preparar", "gate_base", "construir", "verificar", "gate", "publicar", "revisar"]

SPEC = """# Feature Specification: Demo

## User Scenarios & Testing

### User Story 1 - Saludar (Priority: P1)

La persona pide un saludo y la app responde «hola» (FR-001).

### User Story 2 - Despedir (Priority: P2)

La app se despide (FR-002).

### Edge Cases

- Nombre vacío: saluda sin nombre.

## Requirements

- **FR-001**: La app MUST responder «hola»
  en minúsculas.
- **FR-002**: La app MUST despedirse.
"""

TASKS = """# Tasks: Demo

## Phase 1: Setup

- [X] T001 Crear el proyecto

## Phase 2: User Story 1 - Saludar (Priority: P1)

- [ ] T002 [US1] Prueba del saludo en tests/test_saludo.py (FR-001)
- [ ] T003 [US1] Implementar el saludo en app/saludo.py (FR-001)

## Phase 3: User Story 2 - Despedir (Priority: P2)

- [ ] T004 [US2] Implementar la despedida en app/despedida.py (FR-002)
"""


def py(codigo: str) -> str:
    """Comando de shell con este Python; `codigo` sin comillas dobles."""
    return f'"{sys.executable}" -c "{codigo}"'


def _comandos(comandos: list[tuple[str, str]], timeout_s: int = 60) -> str:
    filas = (
        f"{{ nombre = {json.dumps(n)}, cmd = {json.dumps(py(c))}, timeout_s = {timeout_s} }}"
        for n, c in comandos
    )
    return "[" + ", ".join(filas) + "]"


CMD_PRUEBAS = json.dumps(f'"{sys.executable}" -m pytest -p no:cacheprovider {{archivos}}')


def toml(
    gate: list[tuple[str, str]], preparacion: list[tuple[str, str]], pipeline: list[str]
) -> str:
    return f"""rama_base = "main"
pipeline = {json.dumps(pipeline)}

[preparacion]
depende_de = ["deps.txt"]
comandos = {_comandos(preparacion)}

[gate]
comandos = {_comandos(gate)}

[pruebas]
globs = ["tests/**/*.py"]
marcadores_debilitamiento = ['pytest\\.mark\\.skip']
puntuales = [{{ glob = "tests/**/*.py", cmd = {CMD_PRUEBAS}, timeout_s = 60 }}]

[modelos]
builder = "modelo-builder"
revisor = "modelo-revisor"

[agentes.builder]
prompt = "prompts/builder.md"
estandares = ["estandares/python.md"]
"""


@dataclass(frozen=True)
class Proyecto:
    repos: Repos

    @property
    def raiz(self) -> Path:
        return self.repos.local


def crear_proyecto(
    tmp: Path,
    gate: list[tuple[str, str]] | None = None,
    preparacion: list[tuple[str, str]] | None = None,
    pipeline: list[str] | None = None,
    tasks: str = TASKS,
) -> Proyecto:
    repos = crear_repos(tmp)
    commit(
        repos.local,
        {
            ".gitignore": ".fabrica/estado/\n__pycache__/\n",
            ".fabrica/fabrica.toml": toml(
                gate if gate is not None else [("lint", "print('lint ok')")],
                preparacion or [],
                pipeline or PIPELINE,
            ),
            ".fabrica/prompts/builder.md": "Instrucciones del proyecto: usa snake_case.\n",
            ".fabrica/estandares/python.md": "Estándar: funciones cortas.\n",
            "deps.txt": "requests==1\n",
            "specs/001-demo/spec.md": SPEC,
            "specs/001-demo/plan.md": "# Plan\n",
            "specs/001-demo/tasks.md": tasks,
        },
        "chore: proyecto de ejemplo",
    )
    git(repos.local, "push", "-q", "origin", repos.base)
    return Proyecto(repos)


@pytest.fixture
def proyecto(tmp_path: Path) -> Proyecto:
    return crear_proyecto(tmp_path)


def contexto(p: Proyecto, etapa: str, unidad: str = "US1") -> ContextoTrabajo:
    """Contexto de `etapa` sobre un worktree nuevo del bloque 1, como lo deja `run`."""
    config = cargar(p.raiz, etapas=NOMBRES, entorno={})
    almacen = AlmacenJson(p.raiz / ".fabrica" / "estado")
    u = tasks_md.unidad(p.raiz / "specs" / "001-demo" / "tasks.md", unidad)
    bloque = Bloque.nuevo("001", u.id, 1, tuple(t.id for t in u.pendientes))
    t = Trabajo.nuevo("001", u.id, bloque, config.pipeline)
    wt = almacen.carpeta(t.id) / "worktree"
    sha = g.crear_worktree(p.raiz, wt, bloque.rama, config.rama_base)
    t = t.reemplazar(
        worktree=str(wt),
        sha_partida=sha,
        etapa_actual=etapa,
        etapas={etapa: EstadoEtapa("en_curso", 1, ahora(), None)},
    )
    return ContextoTrabajo(
        trabajo=t,
        config=config,
        unidad=u,
        agente=ClaudeCode(),
        remoto=GithubGh(p.raiz),
        gate=GateShell(),
        almacen=almacen,
        bus=BusMemoria(almacen),
    )


def wt(ctx: ContextoTrabajo) -> Path:
    assert ctx.trabajo.worktree is not None
    return Path(ctx.trabajo.worktree)
