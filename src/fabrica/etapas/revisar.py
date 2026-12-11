"""Revisión independiente: un revisor sin contexto del builder; el orquestador valida y decide.

Decide solo con `revision.json` validado y con el estado de git, nunca con el texto del agente
(FR-020 a FR-025).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import fabrica
from fabrica.dominio import citas, tasks_md, veredicto
from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Bloquear, Ok, ResultadoEtapa
from fabrica.etapas._comun import documentos, llamar_agente, requisito, worktree
from fabrica.infra import git
from fabrica.puertos import (
    ContextoRevision,
    ContextoTrabajo,
    ErrorRemoto,
    InformeRevision,
    PedidoAgente,
)

PROMPT_SISTEMA = Path(fabrica.__file__).parent / "prompts" / "revisor.md"
PERMITIDAS = (
    "Read",
    "Glob",
    "Grep",
    "Write",  # para `revision.json`; un cambio en el worktree bloquea (FR-024)
    "Bash(git diff:*)",
    "Bash(git log:*)",
    "Bash(git show:*)",
    "Bash(git status:*)",
)
DENEGADAS = (
    "Edit",
    "NotebookEdit",
    "Bash(git push:*)",
    "Bash(git add:*)",
    "Bash(git commit:*)",
    "Bash(git checkout:*)",
    "Bash(gh:*)",
    "WebFetch",
    "WebSearch",
)
CLAVES_CONTRASTE = ("requisito", "resultado", "evidencia")


class RevisorGeneral:
    """`Revisor` que usa el puerto `Agente` con el rol `revisor` (contracts/puertos.md)."""

    nombre = "general"

    def __init__(self, ctx: ContextoTrabajo) -> None:
        self.ctx = ctx

    def _prompt(self, r: ContextoRevision, wt: Path, informe: Path) -> str:
        ctx = self.ctx
        spec_md = tasks_md.resolver_spec(wt, r.trabajo.spec) / "spec.md"
        lineas = spec_md.read_text(encoding="utf-8").splitlines()
        partes = [f"# Revisión del bloque {r.trabajo.id}: {r.unidad.titulo} (ronda {r.ronda})"]
        textos = [requisito(lineas, q) or f"- **{q}**" for q in r.requisitos]
        partes.append(
            "## Requisitos de la unidad (una fila de contraste por cada uno)\n\n"
            + "\n".join(textos)
        )
        docs = "\n".join(f"- {d}" for d in documentos(ctx, wt))
        partes.append("## Documentos de la spec (léelos en el worktree)\n\n" + docs)
        agente = ctx.config.agentes.get("revisor")
        if agente and agente.prompt:
            partes.append("## Instrucciones del proyecto\n\n" + agente.prompt.read_text("utf-8"))
        for estandar in agente.estandares if agente else ():
            partes.append(f"## Estándar: {estandar.name}\n\n" + estandar.read_text("utf-8"))
        if r.abiertos:
            partes.append(
                "## Hallazgos abiertos de la ronda anterior\n\n```json\n"
                + json.dumps(r.abiertos, ensure_ascii=False, indent=2)
                + "\n```"
            )
        # shortcut: el diff entero va en el prompt; con diffs enormes, pasar solo la ruta
        partes.append("## Diff a revisar\n\n```diff\n" + r.diff + "\n```")
        if r.problemas:
            partes.append(
                "## Problemas de tu informe anterior (corrígelos)\n\n"
                + "\n".join(f"- {p}" for p in r.problemas)
            )
        partes.append(f"## Informe\n\nEscribe `revision.json` en: {informe}")
        return "\n\n".join(partes) + "\n"

    def revisar(self, ctx: ContextoRevision) -> InformeRevision:
        tc, wt = self.ctx, worktree(self.ctx)
        ronda = tc.almacen.carpeta(ctx.trabajo.id) / f"ronda-{ctx.ronda}"
        ronda.mkdir(parents=True, exist_ok=True)
        informe = ronda / "revision.json"
        informe.unlink(missing_ok=True)
        r = llamar_agente(
            tc,
            "revisar",
            PedidoAgente(
                rol="revisor",
                modelo=tc.config.modelos.revisor,
                prompt=self._prompt(ctx, wt, informe),
                cwd=wt,
                dirs_extra=(ronda,),
                herramientas_permitidas=PERMITIDAS,
                herramientas_denegadas=DENEGADAS,
                sesion_a_retomar=ctx.sesion,  # None en la primera vuelta: sesión nueva
                prompt_sistema=PROMPT_SISTEMA,
            ),
        )
        if not r.ok:
            return InformeRevision((), (), "", r.sesion, f"el revisor terminó con error: {r.error}")
        try:
            datos = json.loads(informe.read_text(encoding="utf-8"))
            hallazgos, contraste = list(datos["hallazgos"]), list(datos["contraste"])
            if not all(isinstance(h, dict) for h in hallazgos) or not all(
                isinstance(f, dict) and all(k in f for k in CLAVES_CONTRASTE) for f in contraste
            ):
                raise ValueError("hallazgos y filas de contraste deben ser objetos con sus claves")
        except (OSError, ValueError, KeyError, TypeError) as e:
            return InformeRevision((), (), "", r.sesion, f"revision.json ilegible: {e!r}")
        return InformeRevision(
            tuple(hallazgos), tuple(contraste), str(datos.get("resumen", "")), r.sesion
        )


def _problemas(
    informe: InformeRevision,
    previos: list[dict[str, Any]],
    requisitos: tuple[str, ...],
    wt: Path,
    sha: str,
) -> list[str]:
    if informe.error:
        return [informe.error]
    if res := veredicto.validar_informe(informe.hallazgos, previos):
        return res
    abiertos = [h for h in informe.hallazgos if h["estado"] == "abierto"]
    ids = {h["id"] for h in abiertos}
    return citas.validar_citas(abiertos, lambda archivo: git.show(wt, sha, archivo)) + (
        citas.validar_contraste(informe.contraste, requisitos, ids)
    )


def _cuerpo(marcador: str, ronda: int, sha: str, informe: InformeRevision) -> str:
    abiertos = [h for h in informe.hallazgos if h["estado"] == "abierto"]
    filas = [
        f"- **{h['id']}** ({h['severidad']}) `{h['archivo']}:{h['linea_inicio']}`: "
        f"{h['descripcion']}"
        for h in abiertos
    ]
    return (
        f"{marcador}\n\n## Revisión de la ronda {ronda} (`{sha[:12]}`)\n\n{informe.resumen}\n\n"
        + ("\n".join(filas) if filas else "Sin hallazgos abiertos.")
        + "\n"
    )


class Revisar:
    nombre = "revisar"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t, wt = ctx.trabajo, worktree(ctx)
        if t.pr is None:
            return Bloquear("no hay PR para publicar la revisión")
        carpeta = ctx.almacen.carpeta(t.id)
        archivo = carpeta / f"ronda-{t.ronda}" / "hallazgos.json"
        previos: list[dict[str, Any]] = []
        if t.ronda > 0:
            anterior = carpeta / f"ronda-{t.ronda - 1}" / "hallazgos.json"
            previos = json.loads(anterior.read_text(encoding="utf-8"))
        # ronda 0: diff completo contra la base; después, solo lo nuevo desde el último revisado
        desde = t.sha_partida if t.ronda == 0 else t.sha_revisado
        spec_md = tasks_md.resolver_spec(wt, t.spec) / "spec.md"
        requisitos = tasks_md.requisitos(spec_md, ctx.unidad)
        sha = git.sha(wt)
        revisor = RevisorGeneral(ctx)
        pedido = ContextoRevision(
            trabajo=t,
            unidad=ctx.unidad,
            diff=git.diff(wt, desde or "", sha),
            ronda=t.ronda,
            requisitos=requisitos,
            abiertos=tuple(h for h in previos if h["estado"] == "abierto"),
        )

        informe = revisor.revisar(pedido)
        for vuelta in range(2):  # el informe, y una sola vuelta más para corregirlo (FR-022)
            if git.sha(wt) != sha or git.pendientes(wt):
                return Bloquear(
                    "el revisor modificó el worktree; se conservan los cambios para que una "
                    "persona decida (FR-024)"
                )
            problemas = _problemas(informe, previos, requisitos, wt, sha)
            if not problemas:
                break
            if vuelta == 1:
                return Bloquear(
                    "el informe del revisor sigue inválido tras pedirle que lo corrija:\n- "
                    + "\n- ".join(problemas)
                )
            informe = revisor.revisar(
                ContextoRevision(
                    **{**pedido.__dict__, "problemas": tuple(problemas), "sesion": informe.sesion}
                )
            )

        ya = (
            {h["id"] for h in json.loads(archivo.read_text("utf-8"))}
            if archivo.is_file()
            else set()
        )
        anteriores = {h["id"]: h for h in previos}
        definitivos: list[dict[str, Any]] = []
        for h in informe.hallazgos:
            antes = anteriores.get(h["id"])
            if antes is None:
                nuevo = {**h, "ronda": t.ronda, "sha": sha, "fecha": ahora(), "resuelto_en": None}
            else:
                nuevo = {**h, **{k: antes[k] for k in ("ronda", "sha", "fecha")}}
                nuevo["resuelto_en"] = antes.get("resuelto_en")
                if h["estado"] == "resuelto" and antes["estado"] != "resuelto":
                    nuevo["resuelto_en"] = {"ronda": t.ronda, "sha": sha}
            definitivos.append(nuevo)
        archivo.write_text(json.dumps(definitivos, ensure_ascii=False, indent=2), encoding="utf-8")

        for h in definitivos:
            if h["id"] in ya:
                continue
            if h["id"] not in anteriores:
                ctx.bus.publicar(
                    Evento.nuevo(
                        "hallazgo_registrado",
                        t.id,
                        id=h["id"],
                        severidad=h["severidad"],
                        categoria=h["categoria"],
                        ronda=t.ronda,
                    )
                )
            elif h["resuelto_en"] and h["resuelto_en"]["ronda"] == t.ronda:
                ctx.bus.publicar(
                    Evento.nuevo("hallazgo_resuelto", t.id, id=h["id"], ronda=t.ronda, sha=sha)
                )

        marcador = f"<!-- fabrica:trabajo={t.id} ronda={t.ronda} -->"
        try:
            ctx.remoto.comentar(t.pr, _cuerpo(marcador, t.ronda, sha, informe), marcador)
        except ErrorRemoto as e:
            return Bloquear(f"no se pudo comentar la revisión en el PR: {e}")
        return Ok(cambios={"sha_revisado": sha, "sesion_revisor": informe.sesion})
