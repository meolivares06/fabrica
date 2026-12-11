"""Verificación con evidencia del repositorio tras cada intento del builder (FR-013).

No confía en el informe del builder: mira git y las casillas de `tasks.md`.
"""

from __future__ import annotations

import re
from pathlib import Path

from fabrica.dominio import debilitamiento, tasks_md, tdd
from fabrica.dominio.globs import coincide
from fabrica.dominio.modelos import Comando, Ok, Reintentar, ResultadoEtapa
from fabrica.etapas._comun import diagnostico, huella_preparacion, log, worktree
from fabrica.infra import git
from fabrica.puertos import ContextoTrabajo


class Verificar:
    nombre = "verificar"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t = ctx.trabajo
        wt = worktree(ctx)
        partida = t.sha_partida or ""
        problemas: list[str] = []

        if sucios := git.pendientes(wt):
            problemas.append("hay cambios sin commit:\n" + "\n".join(f"  {s}" for s in sucios))
        commits = git.commits_desde(wt, partida)
        if not commits:
            problemas.append(f"no hay commits nuevos desde {partida[:12]}")

        archivo = tasks_md.resolver_spec(wt, t.spec) / "tasks.md"
        rel = archivo.relative_to(wt).as_posix()
        try:
            antes, despues = (
                {
                    x.id
                    for u in tasks_md.leer(archivo, git.show(wt, sha, rel) or "")
                    for x in u.tareas
                    if x.hecha
                }
                for sha in (partida, "HEAD")
            )
        except tasks_md.TasksMdInvalido as e:
            problemas.append(f"tasks.md quedó inválido: {e}")
        else:
            bloque = set(t.bloque.tareas)
            nuevas = despues - antes
            if fuera := sorted(nuevas - bloque):
                problemas.append("casillas marcadas fuera del bloque: " + ", ".join(fuera))
            if sin_marcar := [x for x in t.bloque.tareas if x not in despues]:
                problemas.append("tareas del bloque sin marcar: " + ", ".join(sin_marcar))

            def respaldada(id: str) -> bool:
                return any(
                    re.search(rf"\b{id}\b", c.mensaje) and any(a != rel for a in c.archivos)
                    for c in commits
                )

            if sin_respaldo := sorted(x for x in nuevas & bloque if not respaldada(x)):
                problemas.append(
                    "tareas marcadas sin cambios que las respalden (ningún commit que las cite "
                    "cambia algo más que tasks.md): " + ", ".join(sin_respaldo)
                )

        # FR-015: estos controles no se desactivan; el TDD necesita el worktree limpio
        if commits:
            cfg = ctx.config.pruebas
            cambios = git.diff(wt, partida, contexto=0)
            problemas += [
                f"prueba debilitada, {h}"
                for h in debilitamiento.detectar(cambios, cfg.globs, cfg.marcadores_debilitamiento)
            ]
            if not sucios:
                problemas += verificar_tdd(ctx)

        if problemas:
            return Reintentar("construir", "la verificación falló:\n- " + "\n- ".join(problemas))
        huella = huella_preparacion(wt, ctx.config.preparacion.depende_de)
        return Ok(cambios={"hash_preparacion": huella})


def _preparar(ctx: ContextoTrabajo, wt: Path, huella: str | None) -> tuple[str, str | None]:
    """Repite la preparación si cambiaron sus archivos; devuelve la huella y el error, si hay."""
    actual = huella_preparacion(wt, ctx.config.preparacion.depende_de)
    if actual == huella:
        return actual, None
    ruta = log(ctx, "verificar")
    r = ctx.gate.correr(ctx.config.preparacion.comandos, wt, ruta)
    return actual, None if r.ok else "falló la preparación: " + diagnostico(r, ruta)


def _pruebas_pasan(ctx: ContextoTrabajo, wt: Path, archivos: list[str]) -> bool | str:
    """True si pasan todas, False si alguna falla, o el motivo si no se pudo correr."""
    ruta = log(ctx, "verificar")
    for p in ctx.config.pruebas.puntuales:
        sel = [a for a in archivos if coincide(a, [p.glob])]
        if not sel:
            continue
        lista = " ".join(f'"{a}"' if " " in a else a for a in sel)
        r = ctx.gate.correr(
            (Comando("pruebas", p.cmd.replace("{archivos}", lista), p.timeout_s),), wt, ruta
        )
        if r.comandos[-1].expiro:
            return f"se agotó el tiempo corriendo las pruebas. Log: {ruta}"
        if not r.ok:
            return False
        archivos = [a for a in archivos if a not in sel]
    return f"ninguna prueba puntual cubre: {', '.join(archivos)}" if archivos else True


def verificar_tdd(ctx: ContextoTrabajo) -> list[str]:
    """Reglas del ciclo y ejecución real: el rojo falla; el verde y el refactor pasan (FR-014a)."""
    wt, cfg = worktree(ctx), ctx.config
    commits = git.commits_desde(wt, ctx.trabajo.sha_partida or "")
    clasificados = [
        tdd.clasificar(c.sha, c.archivos, c.trailers.get("TDD"), cfg.pruebas.globs, cfg.tdd_exentas)
        for c in commits
    ]
    if reglas := tdd.validar(clasificados):
        return reglas

    motivos: list[str] = []
    huella = ctx.trabajo.hash_preparacion
    rojas: list[str] = []
    try:
        for c in clasificados:
            if c.tipo not in ("rojo", "verde", "refactor"):
                continue
            cita = f"{c.sha[:12]} ({c.tipo})"
            git.checkout_detach(wt, c.sha)
            huella, error = _preparar(ctx, wt, huella)
            if error:
                return [f"{cita}: {error}"]
            rojas += c.pruebas if c.tipo == "rojo" else ()
            propias = [a for a in (c.pruebas if c.tipo == "rojo" else rojas) if (wt / a).is_file()]
            if not propias:
                continue
            paso = _pruebas_pasan(ctx, wt, propias)
            if isinstance(paso, str):
                return [f"{cita}: {paso}"]
            if c.tipo == "rojo" and paso:
                motivos.append(
                    f"{cita}: el rojo no falla: sus pruebas ya pasan ({', '.join(propias)})"
                )
            elif c.tipo != "rojo" and not paso:
                motivos.append(
                    f"{cita}: las pruebas del rojo no pasan. Log: {log(ctx, 'verificar')}"
                )
    except git.ErrorGit as e:
        return [f"no se pudo recorrer los commits: {e}"]
    finally:
        git.checkout(wt, ctx.trabajo.bloque.rama)
    _, error = _preparar(ctx, wt, huella)
    return motivos + ([error] if error else [])
