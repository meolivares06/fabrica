import json
from dataclasses import replace
from typing import Any

import pytest

from fabrica.dominio.modelos import Bloquear, Ok
from fabrica.etapas.listo import Listo
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from .conftest import Proyecto, contexto, wt
from .revision import carpeta, con_cambios, con_pr, con_trabajo, hallazgo

pytestmark = pytest.mark.integration


class RemotoEspia:
    """Registra qué pide la etapa al host; delega en el real."""

    def __init__(self, real: Any) -> None:
        self.real, self.llamadas = real, []

    def __getattr__(self, nombre: str) -> Any:
        self.llamadas.append(nombre)
        return getattr(self.real, nombre)


def _ctx(
    proyecto: Proyecto,
    dobles: Dobles,
    hallazgos: list[dict[str, Any]],
    gate_verde: bool = True,
) -> ContextoTrabajo:
    ctx = con_pr(contexto(proyecto, "listo"), dobles)
    sha = con_cambios(ctx, {"app/saludo.py": "HOLA = 'hola'\n"})
    if gate_verde:
        guardado = carpeta(ctx) / "gate" / f"{sha}.json"
        guardado.parent.mkdir(parents=True)
        guardado.write_text(json.dumps({"ok": True, "comandos": []}), encoding="utf-8")
    (carpeta(ctx) / "ronda-0").mkdir(parents=True)
    (carpeta(ctx) / "ronda-0" / "hallazgos.json").write_text(
        json.dumps(hallazgos), encoding="utf-8"
    )
    return con_trabajo(ctx, sha_revisado=sha)


def _es_borrador(dobles: Dobles) -> bool:
    return bool(json.loads(dobles.estado_gh.read_text("utf-8"))["prs"][0]["isDraft"])


def test_con_gate_verde_y_sin_bloqueantes_marca_listo_y_emite_pr_listo(
    proyecto: Proyecto, dobles: Dobles
) -> None:
    ctx = _ctx(proyecto, dobles, [hallazgo("G-1", "P3"), hallazgo("G-2", estado="resuelto")])
    sha = g.sha(wt(ctx))
    r = Listo().ejecutar(ctx)
    assert r == Ok(cambios={"publicaciones": {"ready": sha}})
    assert not _es_borrador(dobles)
    (e,) = [e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo == "pr_listo"]
    assert (e.datos["numero"], e.datos["sha"]) == (1, sha)


def test_marca_listo_una_sola_vez(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx = _ctx(proyecto, dobles, [])
    r = Listo().ejecutar(ctx)
    assert isinstance(r, Ok)
    ctx = con_trabajo(ctx, publicaciones=r.cambios["publicaciones"])
    espia = RemotoEspia(ctx.remoto)
    assert Listo().ejecutar(replace(ctx, remoto=espia)) == Ok()
    assert "marcar_listo" not in espia.llamadas
    eventos = [e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo == "pr_listo"]
    assert len(eventos) == 1


@pytest.mark.parametrize("severidad", ["P1", "P2"])
def test_con_un_bloqueante_abierto_no_marca_listo(
    proyecto: Proyecto, dobles: Dobles, severidad: str
) -> None:
    ctx = _ctx(proyecto, dobles, [hallazgo("G-1", severidad)])
    r = Listo().ejecutar(ctx)
    assert isinstance(r, Bloquear) and "G-1" in r.motivo
    assert _es_borrador(dobles)


def test_sin_gate_verde_en_el_sha_actual_no_marca_listo(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx = _ctx(proyecto, dobles, [], gate_verde=False)
    r = Listo().ejecutar(ctx)
    assert isinstance(r, Bloquear) and "gate" in r.motivo
    assert _es_borrador(dobles)


def test_un_commit_sin_revisar_no_marca_listo(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx = _ctx(proyecto, dobles, [])
    con_cambios(ctx, {"app/otro.py": "x = 1\n"})
    assert isinstance(Listo().ejecutar(ctx), Bloquear)
    assert _es_borrador(dobles)


def test_nunca_aprueba_ni_hace_merge(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx = _ctx(proyecto, dobles, [])
    espia = RemotoEspia(ctx.remoto)
    Listo().ejecutar(replace(ctx, remoto=espia))
    assert set(espia.llamadas) <= {"marcar_listo"}
    assert not hasattr(ctx.remoto, "aprobar") and not hasattr(ctx.remoto, "merge")
