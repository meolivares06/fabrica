"""Pide al builder corregir los hallazgos P1/P2 abiertos y comprueba la evidencia en git (FR-026).

Si quedó hecho vuelve a `verificar`: la verificación y el gate corren sobre la corrección y una
ronda incremental de `revisar` decide si los hallazgos quedaron resueltos.
"""

from __future__ import annotations

import json
from typing import Any

from fabrica.dominio import tdd
from fabrica.dominio.modelos import Bloquear, Ok, Reintentar, ResultadoEtapa
from fabrica.etapas._comun import bloqueantes, hallazgos_vigentes, llamar_agente, worktree
from fabrica.etapas.construir import DENEGADAS, PERMITIDAS, PROMPT_SISTEMA
from fabrica.infra import git
from fabrica.puertos import ContextoTrabajo, PedidoAgente


def _diagnostico_previo(ctx: ContextoTrabajo) -> str | None:
    """El motivo del último reintento de corregir, mientras no haya una revisión nueva."""
    motivo = None
    for e in ctx.almacen.eventos(ctx.trabajo.id):
        if e.tipo != "etapa_terminada":
            continue
        if e.datos.get("etapa") == "corregir" and e.datos.get("volver_a") == "corregir":
            motivo = e.datos.get("motivo")
        elif e.datos.get("etapa") == "revisar":
            motivo = None
    return motivo


def _prompt(ctx: ContextoTrabajo, pendientes: list[dict[str, Any]], informe: str) -> str:
    t = ctx.trabajo
    partes = [f"# Corrección del bloque {t.id}: {ctx.unidad.titulo}"]
    for h in pendientes:
        tdd_h = "exige TDD (rojo → verde)" if h["requiere_tdd"] else "no exige un ciclo TDD"
        partes.append(
            f"## {h['id']} ({h['severidad']}, {h['categoria']}): {h['descripcion']}\n\n"
            f"- Archivo: `{h['archivo']}`, líneas {h['linea_inicio']}-{h['linea_fin']}\n"
            f"- Cita: `{h['cita']}`\n- Esperado: {h['esperado']}\n- {tdd_h}"
        )
    partes.append(
        "## Reglas de la corrección\n\nCorrige solo estos hallazgos, con commits nuevos. Un "
        "hallazgo que exige TDD lleva un commit `TDD: rojo` con la prueba que falla y después un "
        "`TDD: verde`; uno que no lo exige acepta un commit `TDD: verde` o uno que solo toca "
        "rutas exentas."
    )
    agente = ctx.config.agentes.get("builder")
    if agente and agente.prompt:
        partes.append("## Instrucciones del proyecto\n\n" + agente.prompt.read_text("utf-8"))
    for estandar in agente.estandares if agente else ():
        partes.append(f"## Estándar: {estandar.name}\n\n" + estandar.read_text("utf-8"))
    partes.append(
        "## Pruebas puntuales\n\n"
        + "\n".join(f"- `{p.glob}`: `{p.cmd}`" for p in ctx.config.pruebas.puntuales)
    )
    if diagnostico := _diagnostico_previo(ctx):
        partes.append("## Diagnóstico del intento anterior\n\n" + diagnostico)
    if t.respuestas:
        partes.append(
            "## Respuestas de la persona\n\n" + "\n".join(f"- {r.texto}" for r in t.respuestas)
        )
    partes.append(f"## Informe\n\nAl terminar, escribe el informe JSON en: {informe}")
    return "\n\n".join(partes) + "\n"


def _evidencia(ctx: ContextoTrabajo, pendientes: list[dict[str, Any]]) -> list[str]:
    """Qué le falta a la corrección según los commits desde el último SHA revisado."""
    wt, cfg = worktree(ctx), ctx.config
    problemas: list[str] = []
    if sucios := git.pendientes(wt):
        problemas.append("hay cambios sin commit: " + ", ".join(sucios))
    base = ctx.trabajo.sha_revisado or ""
    commits = [
        tdd.clasificar(c.sha, c.archivos, c.trailers.get("TDD"), cfg.pruebas.globs, cfg.tdd_exentas)
        for c in git.commits_desde(wt, base)
    ]
    if not commits:
        return problemas + [f"no hay commits nuevos desde {base[:12]}"]
    if any(h["requiere_tdd"] for h in pendientes):
        problemas += tdd.validar(commits)
        tipos = [c.tipo for c in commits if c.tipo != "exento"]
        if "rojo" not in tipos or "verde" not in tipos[tipos.index("rojo") :]:
            problemas.append("falta un commit rojo con la prueba y, después, un verde")
    else:
        problemas += [
            f"{c.sha[:12]}: un hallazgo sin TDD acepta solo un commit verde o exento"
            for c in commits
            if c.tipo not in ("verde", "exento")
        ]
    return problemas


class Corregir:
    nombre = "corregir"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t = ctx.trabajo
        hallazgos = hallazgos_vigentes(ctx)
        if hallazgos is None:
            return Bloquear("no hay hallazgos.json: la etapa revisar no corrió")
        pendientes = bloqueantes(hallazgos)
        if not pendientes:
            return Ok()
        ids = ", ".join(h["id"] for h in pendientes)
        topes = ctx.config.topes
        if t.ronda >= topes.rondas_correccion:
            return Bloquear(
                f"se agotaron las {topes.rondas_correccion} rondas de corrección; "
                f"siguen abiertos: {ids}"
            )

        wt = worktree(ctx)
        ronda = ctx.almacen.carpeta(t.id) / f"ronda-{t.ronda}"
        ronda.mkdir(parents=True, exist_ok=True)
        informe = ronda / "informe.json"
        informe.unlink(missing_ok=True)
        puntuales = tuple(
            f"Bash({p.cmd.split('{archivos}')[0].strip()}:*)" for p in ctx.config.pruebas.puntuales
        )
        r = llamar_agente(
            ctx,
            self.nombre,
            PedidoAgente(
                rol="builder",
                modelo=ctx.config.modelos.builder,
                prompt=_prompt(ctx, pendientes, str(informe)),
                cwd=wt,
                dirs_extra=(ronda,),
                herramientas_permitidas=PERMITIDAS + puntuales,
                herramientas_denegadas=DENEGADAS,
                prompt_sistema=PROMPT_SISTEMA,
            ),
        )
        if not r.ok:
            return Reintentar(self.nombre, f"el builder terminó con error: {r.error}")
        try:
            datos = json.loads(informe.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return Reintentar(self.nombre, f"el builder no dejó un informe.json válido: {e}")
        match datos:
            case {"estado": "bloqueado", "pregunta": str(pregunta)} if pregunta.strip():
                return Bloquear("el builder necesita una definición", pregunta)
            case {"estado": "hecho"}:
                pass
            case _:
                return Reintentar(
                    self.nombre, f"informe.json con un estado inválido: {datos!r}"[:500]
                )
        if problemas := _evidencia(ctx, pendientes):
            motivo = f"la corrección de {ids} no tiene la evidencia necesaria:\n- "
            return Reintentar(self.nombre, motivo + "\n- ".join(problemas))
        return Reintentar("verificar", f"corrección de {ids} lista para verificar")
