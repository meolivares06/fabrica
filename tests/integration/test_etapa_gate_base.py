from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fabrica.dominio.modelos import Bloquear, Ok
from fabrica.etapas.gate_base import GateBase

from .conftest import contexto, crear_proyecto, wt

pytestmark = pytest.mark.integration

MARCA = [("lint", "open('gate-corrio', 'a').write('x')")]


class AgenteProhibido:
    def ejecutar(self, *args: Any) -> Any:
        raise AssertionError("gate_base no debe llamar al agente")


def test_base_en_verde_guarda_su_sha(tmp_path: Path) -> None:
    ctx = contexto(crear_proyecto(tmp_path, gate=MARCA), "gate_base")
    ctx = replace(ctx, agente=AgenteProhibido())
    r = GateBase().ejecutar(ctx)
    assert r == Ok(cambios={"sha_base_verde": ctx.trabajo.sha_partida})
    assert (wt(ctx) / "gate-corrio").exists()


def test_base_en_rojo_bloquea_sin_llamar_al_agente(tmp_path: Path) -> None:
    rojo = [("unitarias", "import sys; print('3 fallidas en main'); sys.exit(1)")]
    ctx = replace(
        contexto(crear_proyecto(tmp_path, gate=rojo), "gate_base"), agente=AgenteProhibido()
    )
    r = GateBase().ejecutar(ctx)
    assert isinstance(r, Bloquear)
    assert "base" in r.motivo
    assert "3 fallidas en main" in r.motivo


def test_reutiliza_el_resultado_si_la_base_no_cambio(tmp_path: Path) -> None:
    ctx = contexto(crear_proyecto(tmp_path, gate=MARCA), "gate_base")
    ctx = replace(ctx, trabajo=ctx.trabajo.reemplazar(sha_base_verde=ctx.trabajo.sha_partida))
    assert isinstance(GateBase().ejecutar(ctx), Ok)
    assert not (wt(ctx) / "gate-corrio").exists()
