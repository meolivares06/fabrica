"""Marca el PR listo para revisión humana; nunca aprueba ni hace merge (FR-019, FR-028)."""

from __future__ import annotations

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Bloquear, Ok, ResultadoEtapa
from fabrica.etapas._comun import bloqueantes, hallazgos_vigentes, worktree
from fabrica.infra import git
from fabrica.puertos import ContextoTrabajo, ErrorRemoto


class Listo:
    nombre = "listo"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t = ctx.trabajo
        sha = git.sha(worktree(ctx))
        if t.publicaciones.get("ready") == sha:
            return Ok()
        hallazgos = hallazgos_vigentes(ctx)
        if hallazgos is None or t.pr is None:
            return Bloquear("falta la revisión o el PR: no se puede marcar listo")
        if abiertos := bloqueantes(hallazgos):
            return Bloquear("quedan hallazgos abiertos: " + ", ".join(h["id"] for h in abiertos))
        if t.sha_revisado != sha:
            return Bloquear(f"el commit {sha[:12]} no fue revisado")
        if not (ctx.almacen.carpeta(t.id) / "gate" / f"{sha}.json").is_file():
            return Bloquear(f"el gate no está verde en el commit {sha[:12]}")
        try:
            ctx.remoto.marcar_listo(t.pr)
        except ErrorRemoto as e:
            return Bloquear(f"no se pudo marcar el PR como listo: {e}")
        ctx.bus.publicar(Evento.nuevo("pr_listo", t.id, numero=t.pr.numero, sha=sha))
        return Ok(cambios={"publicaciones": {**t.publicaciones, "ready": sha}})
