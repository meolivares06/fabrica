"""Estado de los trabajos a partir de sus eventos: lo que leen `status` y el tablero (FR-039)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Bloqueo


@dataclass(frozen=True)
class VistaTrabajo:
    id: str
    unidad: str | None = None
    bloque: int | None = None
    etapa: str | None = None
    intento: int | None = None
    ronda: int | None = None
    pr_numero: int | None = None
    pr_url: str | None = None
    bloqueo: Bloqueo | None = None
    listo: bool = False
    mergeado: bool = False


def _aplicar(v: VistaTrabajo, e: Evento) -> VistaTrabajo:
    d = e.datos
    match e.tipo:
        case "trabajo_creado":
            return replace(v, unidad=d.get("unidad"), bloque=d.get("bloque"))
        case "etapa_iniciada":
            return replace(v, etapa=d.get("etapa"), intento=d.get("intento"), ronda=d.get("ronda"))
        case "pr_abierto":
            return replace(v, pr_numero=d.get("numero"), pr_url=d.get("url"))
        case "bloqueado":
            return replace(v, bloqueo=Bloqueo(d["motivo"], d.get("pregunta"), d["etapa"]))
        case "desbloqueado":
            return replace(v, bloqueo=None)
        case "pr_listo":
            return replace(v, listo=True)
        case "mergeado":
            return replace(v, mergeado=True)
    return v  # tipo desconocido (de una versión futura): se ignora


def proyectar(eventos: Iterable[Evento]) -> list[VistaTrabajo]:
    """Un `VistaTrabajo` por trabajo, en el orden en que aparece por primera vez."""
    vistas: dict[str, VistaTrabajo] = {}
    for e in eventos:
        vistas[e.trabajo] = _aplicar(vistas.get(e.trabajo) or VistaTrabajo(e.trabajo), e)
    return list(vistas.values())
