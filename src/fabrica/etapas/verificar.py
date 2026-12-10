"""Verificación con evidencia del repositorio tras cada intento del builder (FR-013).

No confía en el informe del builder: mira git y las casillas de `tasks.md`.
"""

from __future__ import annotations

import re

from fabrica.dominio import tasks_md
from fabrica.dominio.modelos import Ok, Reintentar, ResultadoEtapa
from fabrica.etapas._comun import worktree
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

        if problemas:
            return Reintentar("construir", "la verificación falló:\n- " + "\n- ".join(problemas))
        return Ok()
