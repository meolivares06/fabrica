"""Composition root: el único módulo que conoce las implementaciones concretas (FR-036)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.adaptadores.claude_code import ClaudeCode
from fabrica.adaptadores.gate_shell import GateShell
from fabrica.adaptadores.github_gh import GithubGh
from fabrica.config import Configuracion, ConfiguracionInvalida, cargar
from fabrica.etapas.construir import Construir
from fabrica.etapas.corregir import Corregir
from fabrica.etapas.gate import Gate as EtapaGate
from fabrica.etapas.gate_base import GateBase
from fabrica.etapas.listo import Listo
from fabrica.etapas.preparar import Preparar
from fabrica.etapas.publicar import Publicar
from fabrica.etapas.revisar import Revisar
from fabrica.etapas.verificar import Verificar
from fabrica.puertos import Agente, AlmacenEstado, BusEventos, Etapa, Gate, RepositorioRemoto

# Nombre de etapa → fábrica. Una etapa nueva entra agregando una línea aquí (constitución IX).
ETAPAS: dict[str, Callable[[], Etapa]] = {
    "preparar": Preparar,
    "gate_base": GateBase,
    "construir": Construir,
    "verificar": Verificar,
    "gate": EtapaGate,
    "publicar": Publicar,
    "revisar": Revisar,
    "corregir": Corregir,
    "listo": Listo,
}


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


def agente() -> Agente:
    return ClaudeCode()


def remoto(raiz: Path) -> RepositorioRemoto:
    return GithubGh(raiz)


def gate() -> Gate:
    return GateShell()
