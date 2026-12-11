"""Rutas y diagnósticos que comparten las etapas."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from fabrica.dominio import tasks_md
from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Consumo, Tarea
from fabrica.puertos import ContextoTrabajo, PedidoAgente, RespuestaAgente, ResultadoGate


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


def llamar_agente(ctx: ContextoTrabajo, etapa: str, pedido: PedidoAgente) -> RespuestaAgente:
    """Corre el agente de `etapa`: eventos de inicio y fin y registro de consumo (SC-007)."""
    t = ctx.trabajo
    ruta = log(ctx, etapa)
    rel = ruta.relative_to(ctx.almacen.carpeta(t.id)).as_posix()
    comunes = {"etapa": etapa, "rol": pedido.rol, "modelo": pedido.modelo}
    ctx.bus.publicar(Evento.nuevo("agente_iniciado", t.id, **comunes, log=rel))
    r = ctx.agente.ejecutar(pedido, ruta)
    ctx.almacen.agregar_consumo(
        Consumo(
            trabajo=t.id,
            bloque=t.bloque.numero,
            rol=pedido.rol,
            modelo=pedido.modelo,
            etapa=etapa,
            sesion=r.sesion,
            tokens_entrada=r.tokens_entrada,
            tokens_salida=r.tokens_salida,
            tokens_cache=r.tokens_cache,
            costo_usd=r.costo_usd,
            duracion_s=r.duracion_s,
            fecha=ahora(),
        )
    )
    ctx.bus.publicar(
        Evento.nuevo(
            "agente_terminado",
            t.id,
            **comunes,
            tokens_entrada=r.tokens_entrada,
            tokens_salida=r.tokens_salida,
            costo_usd=r.costo_usd,
            duracion_s=r.duracion_s,
            ok=r.ok,
        )
    )
    return r


def requisito(lineas: list[str], req: str) -> str:
    """El ítem `- **FR-001**: …` de spec.md con sus líneas de continuación."""
    res: list[str] = []
    for linea in lineas:
        if linea.startswith(f"- **{req}**"):
            res.append(linea)
        elif res and linea.startswith((" ", "\t")):
            res.append(linea)
        elif res:
            break
    return "\n".join(res)


def documentos(ctx: ContextoTrabajo, wt: Path) -> list[str]:
    """Documentos de la spec que existen, como rutas relativas al worktree."""
    carpeta = tasks_md.resolver_spec(wt, ctx.trabajo.spec)
    return [
        (carpeta / n).relative_to(wt).as_posix()
        for n in ("spec.md", "plan.md", "data-model.md", "research.md", "contracts")
        if (carpeta / n).exists()
    ]


def hallazgos_vigentes(ctx: ContextoTrabajo) -> list[dict[str, Any]] | None:
    """Hallazgos del último `ronda-<n>/hallazgos.json` hasta la ronda actual; None si no hay."""
    carpeta = ctx.almacen.carpeta(ctx.trabajo.id)
    for ronda in range(ctx.trabajo.ronda, -1, -1):
        archivo = carpeta / f"ronda-{ronda}" / "hallazgos.json"
        if archivo.is_file():
            datos: list[dict[str, Any]] = json.loads(archivo.read_text(encoding="utf-8"))
            return datos
    return None


def bloqueantes(hallazgos: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [h for h in hallazgos if h["estado"] == "abierto" and h["severidad"] in ("P1", "P2")]
