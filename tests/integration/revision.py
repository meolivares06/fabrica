"""Ayudas de las pruebas de la Fase 5: hallazgos, informes del revisor y estado del PR falso."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from fabrica.dominio.modelos import PR
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from ..fakes.repos import commit
from .conftest import wt

PR_FALSO = PR(1, "https://github.com/dueno/proyecto/pull/1")


def hallazgo(id: str = "G-1", severidad: str = "P1", **campos: Any) -> dict[str, Any]:
    base = {
        "id": id,
        "severidad": severidad,
        "estado": "abierto",
        "categoria": "regla-de-spec",
        "archivo": "app/saludo.py",
        "linea_inicio": 1,
        "linea_fin": 1,
        "cita": "HOLA = 'hello'",
        "descripcion": "FR-001 pide «hola» en minúsculas.",
        "esperado": "HOLA = 'hola'",
        "requiere_tdd": True,
        # lo que el orquestador agrega al guardarlo en hallazgos.json
        "ronda": 0,
        "sha": "0" * 40,
        "fecha": "2026-12-11T00:00:00Z",
        "resuelto_en": None,
    }
    return {**base, **campos}


def revision(hallazgos: list[dict[str, Any]], resultado: str = "cumple") -> dict[str, Any]:
    evidencia = next((h["id"] for h in hallazgos if h["estado"] == "abierto"), "pruebas")
    return {
        "hallazgos": hallazgos,
        "contraste": [{"requisito": "FR-001", "resultado": resultado, "evidencia": evidencia}],
        "resumen": "ok",
    }


def carpeta(ctx: ContextoTrabajo) -> Path:
    return ctx.almacen.carpeta(ctx.trabajo.id)


def con_cambios(
    ctx: ContextoTrabajo, archivos: dict[str, str], mensaje: str = "feat: saludo"
) -> str:
    """Un commit del builder en el worktree; el trabajo queda con el PR ya abierto."""
    sha = commit(wt(ctx), archivos, f"{mensaje}\n\nTDD: verde")
    return sha


def con_pr(ctx: ContextoTrabajo, dobles: Dobles) -> ContextoTrabajo:
    """El host ya tiene el PR 1 en borrador y el trabajo lo conoce."""
    rama = ctx.trabajo.bloque.rama
    dobles.estado_gh.write_text(
        json.dumps(
            {
                "prs": [
                    {
                        "number": 1,
                        "url": PR_FALSO.url,
                        "headRefName": rama,
                        "baseRefName": "main",
                        "title": "t",
                        "body": "",
                        "isDraft": True,
                        "state": "OPEN",
                    }
                ],
                "comentarios": {},
            }
        ),
        encoding="utf-8",
    )
    return con_trabajo(ctx, pr=PR_FALSO)


def guion_revisor(ctx: ContextoTrabajo, contenido: dict[str, Any], **extra: Any) -> dict[str, Any]:
    ruta = carpeta(ctx) / f"ronda-{ctx.trabajo.ronda}" / "revision.json"
    return {"informe": {"ruta": str(ruta), "contenido": contenido}, **extra}


def comentarios(dobles: Dobles) -> list[str]:
    estado = json.loads(dobles.estado_gh.read_text(encoding="utf-8"))
    return [c["body"] for lista in estado["comentarios"].values() for c in lista]


def con_trabajo(ctx: ContextoTrabajo, **cambios: Any) -> ContextoTrabajo:
    return replace(ctx, trabajo=ctx.trabajo.reemplazar(**cambios))
