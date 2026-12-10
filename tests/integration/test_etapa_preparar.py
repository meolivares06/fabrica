from dataclasses import replace
from pathlib import Path

import pytest

from fabrica.dominio.modelos import Bloquear, Ok
from fabrica.etapas.preparar import Preparar

from .conftest import Proyecto, contexto, crear_proyecto, wt

pytestmark = pytest.mark.integration

PREPARAR = [("dependencias", "open('preparado.txt', 'a').write('x')")]


def test_corre_los_comandos_de_preparacion_en_el_worktree(tmp_path: Path) -> None:
    ctx = contexto(crear_proyecto(tmp_path, preparacion=PREPARAR), "preparar")
    r = Preparar().ejecutar(ctx)
    assert isinstance(r, Ok)
    assert (wt(ctx) / "preparado.txt").read_text() == "x"
    assert r.cambios["hash_preparacion"]
    log = ctx.almacen.carpeta(ctx.trabajo.id) / "logs" / "preparar-1.log"
    assert "dependencias" in log.read_text(encoding="utf-8")


def test_un_fallo_bloquea_con_el_diagnostico(tmp_path: Path) -> None:
    falla = [("navegador", "import sys; print('chromium no arranca'); sys.exit(2)")]
    ctx = contexto(crear_proyecto(tmp_path, preparacion=falla), "preparar")
    r = Preparar().ejecutar(ctx)
    assert isinstance(r, Bloquear)
    assert "navegador" in r.motivo
    assert "chromium no arranca" in r.motivo


def test_no_repite_si_no_cambiaron_los_archivos_que_la_condicionan(tmp_path: Path) -> None:
    ctx = contexto(crear_proyecto(tmp_path, preparacion=PREPARAR), "preparar")
    primera = Preparar().ejecutar(ctx)
    assert isinstance(primera, Ok)
    ctx = replace(ctx, trabajo=ctx.trabajo.reemplazar(**primera.cambios))

    (wt(ctx) / "preparado.txt").unlink()
    assert Preparar().ejecutar(ctx) == Ok(cambios=primera.cambios)
    assert not (wt(ctx) / "preparado.txt").exists()

    (wt(ctx) / "deps.txt").write_text("requests==2\n", encoding="utf-8")
    tercera = Preparar().ejecutar(ctx)
    assert isinstance(tercera, Ok)
    assert (wt(ctx) / "preparado.txt").exists()
    assert tercera.cambios["hash_preparacion"] != primera.cambios["hash_preparacion"]


def test_sin_comandos_es_ok(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "preparar")
    assert isinstance(Preparar().ejecutar(ctx), Ok)
