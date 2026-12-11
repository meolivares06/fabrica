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

# Nombre de etapa → fábrica. Las etapas propias entran con `registrar_etapa` (constitución IX).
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


def registrar_etapa(nombre: str, fabrica: Callable[[], Etapa]) -> None:
    """Agrega una etapa al registro sin tocar el núcleo (FR-036, SC-008).

    Para agregar una etapa:

    1. Escribe una clase con `nombre: str` y `ejecutar(ctx: ContextoTrabajo) -> ResultadoEtapa`
       (contracts/puertos.md). Devuelve `Ok(cambios={...})`, `Reintentar(volver_a, motivo)` o
       `Bloquear(motivo, pregunta)`; no escribe `job.json`: el orquestador guarda lo que devuelve.
    2. Regístrala antes de correr `run`: `registrar_etapa("capturas", Capturas)`.
    3. Declárala en el pipeline de `.fabrica/fabrica.toml`, en el orden que quieras. La
       configuración exige los controles obligatorios: `verificar` antes de `gate` y `publicar`,
       y `revisar` antes de `listo`.

    Para usar otra implementación de un puerto (agente, host de código, gate, almacén o bus),
    escribe una clase que cumpla el Protocol de `puertos.py`, comprueba que pase la batería de
    `tests/contract/contrato_<puerto>.py` (ver `test_baterias_reutilizables.py`) y devuélvela
    desde la función de este módulo que corresponda (`agente`, `remoto`, `gate`, `almacen`, `bus`).

    No se puede reemplazar una etapa ya registrada: el nombre repetido es un error.
    """
    if nombre in ETAPAS:
        raise ValueError(f"la etapa {nombre!r} ya está registrada")
    ETAPAS[nombre] = fabrica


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
