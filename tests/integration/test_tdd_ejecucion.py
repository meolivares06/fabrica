from dataclasses import replace
from pathlib import Path

import pytest

from fabrica.etapas._comun import huella_preparacion
from fabrica.etapas.verificar import verificar_tdd
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..fakes.repos import commit, git
from .conftest import Proyecto, contexto, crear_proyecto, wt

pytestmark = pytest.mark.integration

ROJO = {
    "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n"
}
VERDE = {"app/saludo.py": "HOLA = 'hola'\n"}
T = "\n\nTDD: "


def _rama(ctx: ContextoTrabajo) -> str:
    return git(wt(ctx), "rev-parse", "--abbrev-ref", "HEAD")


def test_acepta_un_rojo_que_falla_y_un_verde_que_pasa(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    commit(wt(ctx), ROJO, "test: saludo" + T + "rojo")
    commit(wt(ctx), VERDE, "feat: saludo" + T + "verde")
    cabeza = g.sha(wt(ctx))
    assert verificar_tdd(ctx) == []
    assert _rama(ctx) == ctx.trabajo.bloque.rama and g.sha(wt(ctx)) == cabeza


def test_rechaza_un_rojo_cuya_prueba_ya_pasa_citando_el_commit(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    sha = commit(
        wt(ctx), {"tests/test_ok.py": "def test_ok():\n    assert True\n"}, "test" + T + "rojo"
    )
    (motivo,) = verificar_tdd(ctx)
    assert sha[:12] in motivo and "rojo" in motivo
    assert _rama(ctx) == ctx.trabajo.bloque.rama


def test_rechaza_un_refactor_que_rompe_la_prueba(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    commit(wt(ctx), ROJO, "test" + T + "rojo")
    commit(wt(ctx), VERDE, "feat" + T + "verde")
    sha = commit(wt(ctx), {"app/saludo.py": "HOLA = ''\n"}, "refactor" + T + "refactor")
    (motivo,) = verificar_tdd(ctx)
    assert sha[:12] in motivo and "refactor" in motivo


def test_rechaza_las_reglas_del_ciclo_sin_ejecutar_nada(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    sha = commit(wt(ctx), VERDE, "feat" + T + "verde")
    (motivo,) = verificar_tdd(ctx)
    assert sha[:12] in motivo and "rojo" in motivo


def test_repite_la_preparacion_si_cambian_los_archivos_de_depende_de(tmp_path: Path) -> None:
    marca = tmp_path / "preparaciones.txt"
    (tmp_path / "p").mkdir()
    p = crear_proyecto(
        tmp_path / "p", preparacion=[("prep", f"open('{marca.as_posix()}','a').write('x')")]
    )
    ctx = contexto(p, "verificar")
    huella = huella_preparacion(wt(ctx), ctx.config.preparacion.depende_de)
    ctx = replace(ctx, trabajo=ctx.trabajo.reemplazar(hash_preparacion=huella))
    commit(wt(ctx), ROJO, "test" + T + "rojo")
    commit(wt(ctx), {**VERDE, "deps.txt": "requests==2\n"}, "feat" + T + "verde")
    assert verificar_tdd(ctx) == []
    assert marca.read_text(encoding="utf-8") == "x"
