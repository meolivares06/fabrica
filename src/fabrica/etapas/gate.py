"""Gate del proyecto sobre el trabajo del builder; el resultado verde se guarda por SHA (FR-016)."""

from __future__ import annotations

import json
from dataclasses import asdict

from fabrica.dominio.modelos import Ok, Reintentar, ResultadoEtapa
from fabrica.etapas._comun import diagnostico, log, worktree
from fabrica.infra import git
from fabrica.puertos import ContextoTrabajo


class Gate:
    nombre = "gate"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        wt = worktree(ctx)
        guardado = ctx.almacen.carpeta(ctx.trabajo.id) / "gate" / f"{git.sha(wt)}.json"
        if guardado.is_file():
            return Ok()
        ruta = log(ctx, self.nombre)
        r = ctx.gate.correr(ctx.config.gate_comandos, wt, ruta)
        if not r.ok:
            return Reintentar("construir", f"el gate falló: {diagnostico(r, ruta)}")
        guardado.parent.mkdir(parents=True, exist_ok=True)
        guardado.write_text(json.dumps(asdict(r)), encoding="utf-8")
        return Ok()
