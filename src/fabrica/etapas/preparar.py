"""Prepara el worktree (dependencias, navegador e2e) antes del builder (FR-009)."""

from __future__ import annotations

import hashlib

from fabrica.dominio.modelos import Bloquear, Ok, ResultadoEtapa
from fabrica.etapas._comun import diagnostico, log, worktree
from fabrica.puertos import ContextoTrabajo


class Preparar:
    nombre = "preparar"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        wt = worktree(ctx)
        h = hashlib.sha256()
        archivos = {p for patron in ctx.config.preparacion.depende_de for p in wt.glob(patron)}
        for p in sorted(archivos):
            if p.is_file():
                h.update(p.relative_to(wt).as_posix().encode() + b"\0" + p.read_bytes())
        huella = h.hexdigest()
        if huella == ctx.trabajo.hash_preparacion:
            return Ok(cambios={"hash_preparacion": huella})
        ruta = log(ctx, self.nombre)
        r = ctx.gate.correr(ctx.config.preparacion.comandos, wt, ruta)
        if not r.ok:
            return Bloquear(f"falló la preparación: {diagnostico(r, ruta)}")
        return Ok(cambios={"hash_preparacion": huella})
