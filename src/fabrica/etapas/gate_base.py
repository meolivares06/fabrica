"""Gate sobre la base limpia antes del builder: un rojo heredado no es del bloque (FR-009a)."""

from __future__ import annotations

from fabrica.dominio.modelos import Bloquear, Ok, ResultadoEtapa
from fabrica.etapas._comun import diagnostico, log, worktree
from fabrica.puertos import ContextoTrabajo


class GateBase:
    nombre = "gate_base"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        base = ctx.trabajo.sha_partida
        if base is not None and base == ctx.trabajo.sha_base_verde:
            return Ok()
        ruta = log(ctx, self.nombre)
        r = ctx.gate.correr(ctx.config.gate_comandos, worktree(ctx), ruta)
        if not r.ok:
            return Bloquear(f"el gate falla en la rama base ({base}): {diagnostico(r, ruta)}")
        return Ok(cambios={"sha_base_verde": base})
