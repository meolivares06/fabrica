"""Rutas y diagnósticos que comparten las etapas."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

from fabrica.dominio.modelos import Tarea
from fabrica.puertos import ContextoTrabajo, ResultadoGate


def worktree(ctx: ContextoTrabajo) -> Path:
    if ctx.trabajo.worktree is None:
        raise ValueError(f"el trabajo {ctx.trabajo.id} no tiene worktree")
    return Path(ctx.trabajo.worktree)


def log(ctx: ContextoTrabajo, etapa: str) -> Path:
    """`logs/<etapa>-<intento>.log`, la ruta que anuncia el evento `etapa_iniciada`."""
    estado = ctx.trabajo.etapas.get(etapa)
    intento = estado.intento if estado else 1
    return ctx.almacen.carpeta(ctx.trabajo.id) / "logs" / f"{etapa}-{intento}.log"


def diagnostico(resultado: ResultadoGate, log: Path, lineas: int = 40) -> str:
    """Qué comando falló y el final de su salida, para la persona o para el builder."""
    c = resultado.comandos[-1]
    fin = "se agotó el tiempo" if c.expiro else f"código {c.codigo}"
    cola = log.read_text(encoding="utf-8", errors="replace").splitlines()[-lineas:]
    return f"{c.nombre} falló ({fin}). Log: {log}\n" + "\n".join(cola)


def linea_tarea(t: Tarea) -> str:
    """La tarea como en `tasks.md`, sin la casilla: `T012 [P] [US1] descripción`."""
    marcas = (" [P]" if t.paralela else "") + (f" [{t.historia}]" if t.historia else "")
    return f"{t.id}{marcas} {t.descripcion}"


def huella_preparacion(wt: Path, depende_de: Sequence[str]) -> str:
    """Hash de los archivos que obligan a repetir la preparación si cambian."""
    h = hashlib.sha256()
    for p in sorted({p for patron in depende_de for p in wt.glob(patron)}):
        if p.is_file():
            h.update(p.relative_to(wt).as_posix().encode() + b"\0" + p.read_bytes())
    return h.hexdigest()
