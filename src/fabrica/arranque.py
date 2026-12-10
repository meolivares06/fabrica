"""Composition root: el único módulo que conoce las implementaciones concretas (FR-036)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.config import Configuracion, ConfiguracionInvalida, cargar
from fabrica.puertos import AlmacenEstado, BusEventos, Etapa

# Nombre de etapa → fábrica. Una etapa nueva entra agregando una línea aquí (constitución IX).
ETAPAS: dict[str, Callable[[], Etapa]] = {}


def configuracion(
    raiz: Path,
    registro: Mapping[str, Callable[[], Etapa]] = ETAPAS,
    entorno: Mapping[str, str] | None = None,
) -> Configuracion:
    return cargar(raiz, etapas=registro.keys(), entorno=entorno)


def etapas(
    pipeline: tuple[str, ...], registro: Mapping[str, Callable[[], Etapa]] = ETAPAS
) -> dict[str, Etapa]:
    for nombre in pipeline:
        if nombre not in registro:
            raise ConfiguracionInvalida("pipeline", f"etapa no registrada: {nombre!r}")
    return {nombre: registro[nombre]() for nombre in pipeline}


def almacen(raiz: Path) -> AlmacenEstado:
    return AlmacenJson(raiz / ".fabrica" / "estado")


def bus(almacen: AlmacenEstado) -> BusEventos:
    return BusMemoria(almacen)
