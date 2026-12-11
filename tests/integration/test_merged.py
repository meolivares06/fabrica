import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso

from ..conftest import Dobles
from .conftest import Proyecto, contexto
from .revision import con_pr

pytestmark = pytest.mark.integration

ID = "001-US1-b1"


def _trabajo_listo(p: Proyecto, dobles: Dobles, estado_pr: str) -> AlmacenJson:
    """Un trabajo con el PR 1 ya listo en el host y su worktree en disco."""
    ctx = con_pr(contexto(p, "listo"), dobles)
    t = ctx.trabajo.reemplazar(bloque=replace(ctx.trabajo.bloque, estado="listo"))
    ctx.almacen.guardar(t)
    estado: dict[str, Any] = json.loads(dobles.estado_gh.read_text("utf-8"))
    estado["prs"][0].update(state=estado_pr, isDraft=False)
    dobles.estado_gh.write_text(json.dumps(estado), encoding="utf-8")
    assert isinstance(ctx.almacen, AlmacenJson)
    return ctx.almacen


def test_con_el_pr_mergeado_marca_el_bloque_libera_el_worktree_y_emite_el_evento(
    proyecto: Proyecto, dobles: Dobles
) -> None:
    almacen = _trabajo_listo(proyecto, dobles, "MERGED")
    carpeta = wt_de(almacen)
    assert carpeta.exists()

    assert casos_uso.merged(proyecto.raiz, ID) == 0

    t = almacen.cargar(ID)
    assert t is not None and t.bloque.estado == "mergeado"
    assert not carpeta.exists()
    (e,) = [e for e in almacen.eventos(ID) if e.tipo == "mergeado"]
    assert e.datos["numero"] == 1


@pytest.mark.parametrize(("estado", "dice"), [("OPEN", "abierto"), ("CLOSED", "cerrado")])
def test_con_el_pr_abierto_o_cerrado_sin_merge_lo_informa_y_no_cambia_nada(
    proyecto: Proyecto,
    dobles: Dobles,
    capsys: pytest.CaptureFixture[str],
    estado: str,
    dice: str,
) -> None:
    almacen = _trabajo_listo(proyecto, dobles, estado)
    carpeta = wt_de(almacen)

    assert casos_uso.merged(proyecto.raiz, ID) == 0

    assert dice in capsys.readouterr().out
    t = almacen.cargar(ID)
    assert t is not None and t.bloque.estado == "listo"
    assert carpeta.exists()
    assert [e for e in almacen.eventos(ID) if e.tipo == "mergeado"] == []


def test_merged_dos_veces_no_repite_el_evento(proyecto: Proyecto, dobles: Dobles) -> None:
    almacen = _trabajo_listo(proyecto, dobles, "MERGED")
    assert casos_uso.merged(proyecto.raiz, ID) == 0
    assert casos_uso.merged(proyecto.raiz, ID) == 0
    assert len([e for e in almacen.eventos(ID) if e.tipo == "mergeado"]) == 1


def test_merged_de_un_trabajo_inexistente_o_sin_pr_sale_con_1(
    proyecto: Proyecto, capsys: pytest.CaptureFixture[str]
) -> None:
    assert casos_uso.merged(proyecto.raiz, ID) == 1
    assert ID in capsys.readouterr().err
    ctx = contexto(proyecto, "publicar")  # trabajo guardado, todavía sin PR
    ctx.almacen.guardar(ctx.trabajo)
    assert casos_uso.merged(proyecto.raiz, ID) == 1
    assert "PR" in capsys.readouterr().err


def wt_de(almacen: AlmacenJson) -> Path:
    t = almacen.cargar(ID)
    assert t is not None and t.worktree is not None
    return Path(t.worktree)
