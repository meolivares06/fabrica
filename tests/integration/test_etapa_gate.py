import json
from pathlib import Path

import pytest

from fabrica.dominio.modelos import Ok, Reintentar
from fabrica.etapas.gate import Gate
from fabrica.infra import git as g

from .conftest import contexto, crear_proyecto, wt

pytestmark = pytest.mark.integration


def test_un_fallo_vuelve_a_construir_con_la_salida_del_comando(tmp_path: Path) -> None:
    gate = [
        ("lint", "print('ok')"),
        ("unitarias", "import sys; print('test_hola FALLÓ'); sys.exit(1)"),
    ]
    ctx = contexto(crear_proyecto(tmp_path, gate=gate), "gate")
    r = Gate().ejecutar(ctx)
    assert isinstance(r, Reintentar)
    assert r.volver_a == "construir"
    assert "unitarias" in r.motivo and "test_hola FALLÓ" in r.motivo


def test_en_verde_guarda_el_resultado_por_sha_y_no_repite(tmp_path: Path) -> None:
    ctx = contexto(
        crear_proyecto(tmp_path, gate=[("lint", "open('gate-corrio', 'a').write('x')")]), "gate"
    )
    assert Gate().ejecutar(ctx) == Ok()
    sha = g.sha(wt(ctx))
    guardado = json.loads(
        (ctx.almacen.carpeta(ctx.trabajo.id) / "gate" / f"{sha}.json").read_text("utf-8")
    )
    assert guardado["ok"] is True
    assert [c["nombre"] for c in guardado["comandos"]] == ["lint"]

    (wt(ctx) / "gate-corrio").unlink()
    assert Gate().ejecutar(ctx) == Ok()
    assert not (wt(ctx) / "gate-corrio").exists()
