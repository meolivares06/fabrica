"""Contratos del núcleo (contracts/puertos.md).

El núcleo depende solo de estos Protocols; las implementaciones se registran en `arranque.py`.
Solo tipos: sin comportamiento. Los cubren las baterías de `tests/contract/`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from fabrica.config import Configuracion
from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import PR, Comando, Consumo, ResultadoEtapa, Trabajo, Unidad

EstadoPR = Literal["abierto", "mergeado", "cerrado"]


class ErrorRemoto(Exception):
    """El host de código no respondió o rechazó la operación."""


@dataclass(frozen=True)
class PedidoAgente:
    rol: str
    modelo: str
    prompt: str
    cwd: Path
    dirs_extra: tuple[Path, ...] = ()
    herramientas_permitidas: tuple[str, ...] = ()
    herramientas_denegadas: tuple[str, ...] = ()
    sesion_a_retomar: str | None = None
    prompt_sistema: Path | None = None  # reglas del rol (--append-system-prompt-file)


@dataclass(frozen=True)
class RespuestaAgente:
    ok: bool
    sesion: str | None
    texto_final: str
    tokens_entrada: int
    tokens_salida: int
    tokens_cache: int
    costo_usd: float
    duracion_s: float
    error: str | None = None


@dataclass(frozen=True)
class ResultadoComando:
    nombre: str
    codigo: int | None
    duracion_s: float
    expiro: bool


@dataclass(frozen=True)
class ResultadoGate:
    ok: bool
    comandos: tuple[ResultadoComando, ...]


@dataclass(frozen=True)
class ContextoRevision:
    trabajo: Trabajo
    unidad: Unidad
    diff: str
    ronda: int
    requisitos: tuple[str, ...] = ()
    abiertos: tuple[dict[str, Any], ...] = ()  # hallazgos abiertos de la ronda anterior
    problemas: tuple[str, ...] = ()  # del informe anterior, al pedir su corrección
    sesion: str | None = None  # sesión del revisor a retomar con esos problemas


@dataclass(frozen=True)
class InformeRevision:
    hallazgos: tuple[dict[str, Any], ...]
    contraste: tuple[dict[str, Any], ...]
    resumen: str
    sesion: str | None
    error: str | None = None  # el revisor no dejó un informe legible


class Agente(Protocol):
    def ejecutar(self, pedido: PedidoAgente, log: Path) -> RespuestaAgente: ...


class RepositorioRemoto(Protocol):
    def buscar_pr(self, rama: str) -> PR | None: ...
    def abrir_pr_borrador(self, rama: str, base: str, titulo: str, cuerpo: str) -> PR: ...
    def comentar(self, pr: PR, cuerpo: str, marcador: str) -> None: ...
    def marcar_listo(self, pr: PR) -> None: ...
    def estado_pr(self, pr: PR) -> EstadoPR: ...


class Gate(Protocol):
    def correr(self, comandos: tuple[Comando, ...], cwd: Path, log: Path) -> ResultadoGate: ...


class Revisor(Protocol):
    nombre: str

    def revisar(self, ctx: ContextoRevision) -> InformeRevision: ...


class Checklist(Protocol):
    nombre: str

    def aplica(self, diff: str) -> bool: ...
    def preguntas(self) -> list[str]: ...


class AlmacenEstado(Protocol):
    def cargar(self, id: str) -> Trabajo | None: ...
    def guardar(self, trabajo: Trabajo) -> None: ...
    def listar(self) -> list[str]: ...
    def agregar_evento(self, evento: Evento) -> None: ...
    def eventos(self, id: str | None = None) -> Iterator[Evento]: ...
    def agregar_consumo(self, registro: Consumo) -> None: ...
    def carpeta(self, id: str) -> Path: ...


class BusEventos(Protocol):
    def publicar(self, evento: Evento) -> None: ...
    def suscribir(self, fn: Callable[[Evento], None]) -> None: ...


@dataclass(frozen=True)
class ContextoTrabajo:
    """Lo que recibe una etapa. La etapa no escribe `job.json`: devuelve su resultado."""

    trabajo: Trabajo
    config: Configuracion
    unidad: Unidad
    agente: Agente
    remoto: RepositorioRemoto
    gate: Gate
    almacen: AlmacenEstado
    bus: BusEventos


class Etapa(Protocol):
    nombre: str

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa: ...
