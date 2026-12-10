"""Push de la rama y PR en borrador contra la base, sin repetir lo ya publicado (FR-018, FR-030)."""

from __future__ import annotations

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Bloquear, Ok, ResultadoEtapa
from fabrica.etapas._comun import linea_tarea, worktree
from fabrica.infra import git
from fabrica.puertos import ContextoTrabajo, ErrorRemoto


class Publicar:
    nombre = "publicar"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t = ctx.trabajo
        wt = worktree(ctx)
        base, rama = ctx.config.rama_base, t.bloque.rama
        sha = git.sha(wt)
        publicaciones = dict(t.publicaciones)

        if publicaciones.get("push") != sha:
            try:
                en_conflicto = git.conflictos(wt, base)
            except git.ErrorGit as e:
                return Bloquear(f"no se pudo comparar con origin/{base}: {e}")
            if en_conflicto:
                return Bloquear(
                    f"la rama base avanzó y hay conflicto con origin/{base} en: "
                    + ", ".join(en_conflicto)
                    + ". La fábrica no reescribe historia: hace falta decidir cómo integrarlo."
                )
            try:
                git.push(wt, rama)  # sin --force
            except git.ErrorGit as e:
                return Bloquear(f"el host rechazó el push de {rama}; no se reescribe historia: {e}")
            publicaciones["push"] = sha

        pr = t.pr
        if pr is None or "pr" not in publicaciones:
            tareas = [x for x in ctx.unidad.tareas if x.id in t.bloque.tareas]
            cuerpo = (
                f"Bloque `{t.id}` de la spec {t.spec}, unidad {t.unidad}.\n\n## Tareas\n\n"
                + "\n".join(f"- {linea_tarea(x)}" for x in tareas)
                + "\n\nAbierto por la Fábrica de PRs: borrador hasta pasar la revisión.\n"
            )
            try:
                pr = ctx.remoto.abrir_pr_borrador(
                    rama, base, f"{t.spec} {t.unidad}: {ctx.unidad.titulo}", cuerpo
                )
            except ErrorRemoto as e:
                return Bloquear(f"no se pudo abrir el PR en el host: {e}")
            if t.pr is None:
                ctx.bus.publicar(
                    Evento.nuevo(
                        "pr_abierto", t.id, numero=pr.numero, url=pr.url, rama=rama, base=base
                    )
                )
            publicaciones["pr"] = sha
        return Ok(cambios={"pr": pr, "publicaciones": publicaciones})
