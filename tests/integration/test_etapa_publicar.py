import json
from dataclasses import replace
from pathlib import Path

import pytest

from fabrica.dominio.modelos import PR, Bloquear, Ok
from fabrica.etapas.publicar import Publicar
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from ..fakes.repos import commit, git
from .conftest import Proyecto, contexto, wt

pytestmark = pytest.mark.integration


def _otro_clon(p: Proyecto, tmp_path: Path) -> Path:
    otro = tmp_path / "otro"
    git(tmp_path, "clone", "-q", str(p.repos.remoto), str(otro))
    git(otro, "config", "user.email", "o@fabrica.invalid")
    git(otro, "config", "user.name", "Otro")
    return otro


def _rama_remota(p: Proyecto, rama: str) -> str | None:
    r = g._correr(p.repos.remoto, "rev-parse", "--verify", "-q", rama)
    return r.stdout.strip() or None


def _prs(dobles: Dobles) -> list[dict[str, object]]:
    if not dobles.estado_gh.exists():
        return []
    prs: list[dict[str, object]] = json.loads(dobles.estado_gh.read_text("utf-8"))["prs"]
    return prs


def _trabajo_hecho(proyecto: Proyecto) -> tuple[ContextoTrabajo, str]:
    ctx = contexto(proyecto, "publicar")
    sha = commit(wt(ctx), {"app/saludo.py": "HOLA = 'hola'\n"}, "feat: saludo (T003)")
    return ctx, sha


def test_hace_push_y_abre_un_pr_en_borrador(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx, sha = _trabajo_hecho(proyecto)
    r = Publicar().ejecutar(ctx)
    assert isinstance(r, Ok)
    rama = ctx.trabajo.bloque.rama
    assert _rama_remota(proyecto, rama) == sha
    (pr,) = _prs(dobles)
    assert (pr["headRefName"], pr["baseRefName"], pr["isDraft"]) == (rama, "main", True)
    assert "US1" in str(pr["title"])
    for tarea in ("T002 [US1] Prueba del saludo", "T003 [US1] Implementar el saludo"):
        assert tarea in str(pr["body"])
    assert r.cambios["pr"] == PR(1, str(pr["url"]))
    assert r.cambios["publicaciones"] == {"push": sha, "pr": sha}
    (evento,) = [e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo == "pr_abierto"]
    assert evento.datos == {"numero": 1, "url": pr["url"], "rama": rama, "base": "main"}


def test_no_repite_push_ni_pr_ya_publicados(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx, sha = _trabajo_hecho(proyecto)
    primera = Publicar().ejecutar(ctx)
    assert isinstance(primera, Ok)
    ctx = replace(ctx, trabajo=ctx.trabajo.reemplazar(**primera.cambios))
    rama = ctx.trabajo.bloque.rama
    git(proyecto.repos.remoto, "branch", "-D", rama)  # si volviera a hacer push, reaparecería

    assert isinstance(Publicar().ejecutar(ctx), Ok)
    assert _rama_remota(proyecto, rama) is None
    assert len(_prs(dobles)) == 1
    assert len([e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo == "pr_abierto"]) == 1


def test_un_commit_nuevo_se_publica_sobre_el_mismo_pr(proyecto: Proyecto, dobles: Dobles) -> None:
    ctx, _ = _trabajo_hecho(proyecto)
    primera = Publicar().ejecutar(ctx)
    assert isinstance(primera, Ok)
    ctx = replace(ctx, trabajo=ctx.trabajo.reemplazar(**primera.cambios))
    nuevo = commit(wt(ctx), {"app/saludo.py": "HOLA = 'hola!'\n"}, "fix: saludo (T003)")
    r = Publicar().ejecutar(ctx)
    assert isinstance(r, Ok)
    assert _rama_remota(proyecto, ctx.trabajo.bloque.rama) == nuevo
    assert r.cambios["publicaciones"]["push"] == nuevo
    assert len(_prs(dobles)) == 1


def test_push_rechazado_bloquea_sin_reescribir_historia(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx, sha = _trabajo_hecho(proyecto)
    rama = ctx.trabajo.bloque.rama
    otro = _otro_clon(proyecto, tmp_path)
    git(otro, "checkout", "-q", "-b", rama)
    ajeno = commit(otro, {"otro.txt": "x\n"}, "feat: cambio ajeno")
    git(otro, "push", "-q", "origin", rama)

    r = Publicar().ejecutar(ctx)
    assert isinstance(r, Bloquear)
    assert "push" in r.motivo
    assert _rama_remota(proyecto, rama) == ajeno
    assert g.sha(wt(ctx)) == sha
    assert _prs(dobles) == []


def test_conflicto_con_la_base_bloquea_sin_publicar(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx, _ = _trabajo_hecho(proyecto)
    otro = _otro_clon(proyecto, tmp_path)
    commit(otro, {"app/saludo.py": "HOLA = 'hello'\n"}, "feat: saludo en inglés")
    git(otro, "push", "-q", "origin", "main")

    r = Publicar().ejecutar(ctx)
    assert isinstance(r, Bloquear)
    assert "conflicto" in r.motivo and "app/saludo.py" in r.motivo
    assert _rama_remota(proyecto, ctx.trabajo.bloque.rama) is None


def test_host_no_disponible_bloquea(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _ = _trabajo_hecho(proyecto)
    monkeypatch.setenv("FABRICA_ESTADO_GH", str(tmp_path))  # una carpeta: el doble falla
    r = Publicar().ejecutar(ctx)
    assert isinstance(r, Bloquear)
    assert "PR" in r.motivo
