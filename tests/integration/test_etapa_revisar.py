import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.dominio.modelos import Bloquear, Ok
from fabrica.etapas.revisar import Revisar
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from .conftest import Proyecto, contexto, wt
from .revision import (
    carpeta,
    comentarios,
    con_cambios,
    con_pr,
    con_trabajo,
    guion_revisor,
    hallazgo,
    revision,
)

pytestmark = pytest.mark.integration

PRIMER_CAMBIO = "HOLA = 'hello'  # PRIMER_CAMBIO\n"
SEGUNDO_CAMBIO = "ADIOS = 'chao'  # SEGUNDO_CAMBIO\n"


def _ctx(proyecto: Proyecto, dobles: Dobles) -> ContextoTrabajo:
    ctx = con_pr(contexto(proyecto, "revisar"), dobles)
    con_cambios(ctx, {"app/saludo.py": "HOLA = 'hello'\n  # PRIMER_CAMBIO\n"})
    return ctx


def _correr(ctx: ContextoTrabajo, dobles: Dobles, tmp_path: Path, *guiones: dict[str, Any]) -> Any:
    registros = [tmp_path / f"registro{i}.json" for i in range(len(guiones))]
    lista = [{"registro": str(r), **g} for r, g in zip(registros, guiones, strict=True)]
    dobles.guion_claude.write_text(json.dumps(lista), encoding="utf-8")
    resultado = Revisar().ejecutar(ctx)
    vistos = [json.loads(r.read_text(encoding="utf-8")) for r in registros if r.exists()]
    return resultado, vistos


def test_arma_el_pedido_de_una_sesion_nueva_sin_nada_del_builder(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    (carpeta(ctx) / "ronda-0").mkdir(parents=True)
    (carpeta(ctx) / "ronda-0" / "informe.json").write_text(
        json.dumps({"estado": "hecho", "notas": "NOTAS-DEL-BUILDER"}), encoding="utf-8"
    )
    r, (visto,) = _correr(ctx, dobles, tmp_path, guion_revisor(ctx, revision([])))
    assert isinstance(r, Ok)
    argv, prompt = visto["argv"], visto["stdin"]
    assert argv[argv.index("--model") + 1] == "modelo-revisor"
    assert "--resume" not in argv  # sesión nueva: no hereda la del builder (FR-020)
    assert argv[argv.index("--add-dir") + 1] == str(carpeta(ctx) / "ronda-0")
    denegadas = argv[argv.index("--disallowedTools") + 1]
    assert "Edit" in denegadas and "Bash" in denegadas  # solo lee el worktree
    for esperado in ("FR-001", "PRIMER_CAMBIO", "specs/001-demo/spec.md", "revision.json"):
        assert esperado in prompt, esperado
    for ajeno in ("NOTAS-DEL-BUILDER", "Instrucciones del proyecto: usa snake_case."):
        assert ajeno not in prompt, ajeno  # nada del builder (FR-020)


def test_ronda_incremental_revisa_solo_lo_nuevo_y_lleva_los_hallazgos_abiertos(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    revisado = g.sha(wt(ctx))
    con_cambios(ctx, {"app/despedida.py": SEGUNDO_CAMBIO})
    (carpeta(ctx) / "ronda-0").mkdir(parents=True)
    previo = hallazgo(estado="abierto")
    (carpeta(ctx) / "ronda-0" / "hallazgos.json").write_text(json.dumps([previo]), encoding="utf-8")
    ctx = con_trabajo(ctx, ronda=1, sha_revisado=revisado)
    cerrado = {**previo, "estado": "resuelto"}
    r, (visto,) = _correr(ctx, dobles, tmp_path, guion_revisor(ctx, revision([cerrado])))
    assert isinstance(r, Ok)
    assert "SEGUNDO_CAMBIO" in visto["stdin"]
    assert "PRIMER_CAMBIO" not in visto["stdin"]
    assert "G-1" in visto["stdin"]  # los abiertos de la ronda anterior


def test_un_informe_valido_deja_hallazgos_comentario_y_eventos(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    sha = g.sha(wt(ctx))
    contenido = revision([hallazgo()], "no_cumple")
    r, _ = _correr(ctx, dobles, tmp_path, guion_revisor(ctx, contenido, sesion="s-revisor"))
    assert r == Ok(cambios={"sha_revisado": sha, "sesion_revisor": "s-revisor"})
    definitivo = json.loads((carpeta(ctx) / "ronda-0" / "hallazgos.json").read_text("utf-8"))
    (h,) = definitivo
    assert (h["id"], h["ronda"], h["sha"]) == ("G-1", 0, sha)
    assert "fecha" in h
    tipos = [e.tipo for e in ctx.almacen.eventos(ctx.trabajo.id)]
    assert tipos == ["agente_iniciado", "agente_terminado", "hallazgo_registrado"]
    (cuerpo,) = comentarios(dobles)
    assert f"<!-- fabrica:trabajo={ctx.trabajo.id} ronda=0 -->" in cuerpo
    assert "G-1" in cuerpo and "P1" in cuerpo


def test_no_duplica_el_comentario_de_la_ronda(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    guion = guion_revisor(ctx, revision([]))
    _correr(ctx, dobles, tmp_path, guion)
    _correr(ctx, dobles, tmp_path, guion)
    assert len(comentarios(dobles)) == 1


def test_un_hallazgo_marcado_resuelto_emite_el_evento(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    revisado = g.sha(wt(ctx))
    (carpeta(ctx) / "ronda-0").mkdir(parents=True)
    previo = hallazgo()
    (carpeta(ctx) / "ronda-0" / "hallazgos.json").write_text(json.dumps([previo]), encoding="utf-8")
    ctx = con_trabajo(ctx, ronda=1, sha_revisado=revisado)
    con_cambios(ctx, {"app/saludo.py": "HOLA = 'hola'\n"})
    r, _ = _correr(
        ctx, dobles, tmp_path, guion_revisor(ctx, revision([{**previo, "estado": "resuelto"}]))
    )
    assert isinstance(r, Ok)
    (e,) = [e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo == "hallazgo_resuelto"]
    assert (e.datos["id"], e.datos["ronda"]) == ("G-1", 1)


def test_un_informe_invalido_retoma_la_misma_sesion_una_vez(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    parafrasis = revision([hallazgo(cita="la constante vale hello")], "no_cumple")
    r, (primero, segundo) = _correr(
        ctx,
        dobles,
        tmp_path,
        guion_revisor(ctx, parafrasis, sesion="s-revisor"),
        guion_revisor(ctx, revision([hallazgo()], "no_cumple"), sesion="s-revisor"),
    )
    assert isinstance(r, Ok)
    assert "--resume" not in primero["argv"]
    assert segundo["argv"][segundo["argv"].index("--resume") + 1] == "s-revisor"
    assert "G-1" in segundo["stdin"] and "cita" in segundo["stdin"]  # los problemas
    assert len(comentarios(dobles)) == 1  # solo el informe válido se publica


def test_si_el_informe_sigue_invalido_bloquea_sin_publicar(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    invalido = guion_revisor(ctx, revision([hallazgo(cita="paráfrasis")], "no_cumple"))
    r, vistos = _correr(ctx, dobles, tmp_path, invalido, invalido)
    assert isinstance(r, Bloquear)
    assert len(vistos) == 2
    assert comentarios(dobles) == []


def test_si_el_revisor_cambia_el_worktree_bloquea_y_conserva_los_cambios(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    r, _ = _correr(
        ctx,
        dobles,
        tmp_path,
        guion_revisor(ctx, revision([]), archivos={"app/nuevo.py": "x = 1\n"}),
    )
    assert isinstance(r, Bloquear)
    assert (wt(ctx) / "app" / "nuevo.py").exists()  # no se descarta nada (FR-024)
    assert comentarios(dobles) == []


def test_registra_consumo_y_eventos_del_revisor(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(proyecto, dobles)
    consumo = {"tokens_entrada": 70, "tokens_salida": 9, "tokens_cache": 2, "costo_usd": 0.2}
    _correr(ctx, dobles, tmp_path, guion_revisor(ctx, revision([]), consumo=consumo))
    (linea,) = (carpeta(ctx) / "consumo.jsonl").read_text(encoding="utf-8").splitlines()
    registro = json.loads(linea)
    assert (registro["rol"], registro["modelo"], registro["etapa"]) == (
        "revisor",
        "modelo-revisor",
        "revisar",
    )
    assert (registro["tokens_entrada"], registro["costo_usd"]) == (70, 0.2)
    eventos = [e for e in ctx.almacen.eventos(ctx.trabajo.id) if e.tipo.startswith("agente_")]
    assert [e.tipo for e in eventos] == ["agente_iniciado", "agente_terminado"]
    assert eventos[0].datos["rol"] == "revisor"
