"""Cada batería de `contrato_*.py` corre contra una implementación nueva, definida aquí.

Es la prueba de que un puerto se puede implementar de otra forma sin tocar el núcleo (FR-036,
SC-008): ninguna de estas clases es la implementación que usa la fábrica.
"""

import json
import os
import shlex
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica.adaptadores.claude_code import entorno_agente
from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import PR, Comando, Consumo, Trabajo
from fabrica.puertos import (
    EstadoPR,
    PedidoAgente,
    RespuestaAgente,
    ResultadoComando,
    ResultadoGate,
)

from .contrato_agente import ContratoAgente, Guion
from .contrato_almacen import ContratoAlmacen
from .contrato_bus import ContratoBus
from .contrato_gate import ContratoGate
from .contrato_remoto import ContratoRemoto

pytestmark = pytest.mark.integration


class AlmacenEnMemoria:
    """Estado de los trabajos en diccionarios; solo las carpetas viven en disco."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        self.trabajos: dict[str, str] = {}
        self.todos: list[Evento] = []
        self.consumos: list[Consumo] = []

    def cargar(self, id: str) -> Trabajo | None:
        texto = self.trabajos.get(id)
        return Trabajo.desde_dict(json.loads(texto)) if texto else None

    def guardar(self, trabajo: Trabajo) -> None:
        self.trabajos[trabajo.id] = json.dumps(trabajo.a_dict())  # falla antes de reemplazar

    def listar(self) -> list[str]:
        return list(self.trabajos)

    def agregar_evento(self, evento: Evento) -> None:
        self.todos.append(evento)

    def eventos(self, id: str | None = None) -> Iterator[Evento]:
        return (e for e in self.todos if id is None or e.trabajo == id)

    def agregar_consumo(self, registro: Consumo) -> None:
        self.consumos.append(registro)

    def carpeta(self, id: str) -> Path:
        c = self.raiz / id
        c.mkdir(parents=True, exist_ok=True)
        return c


class BusDeLista:
    def __init__(self, almacen: AlmacenEnMemoria) -> None:
        self.almacen, self.suscriptores = almacen, []

    suscriptores: list[Callable[[Evento], None]]

    def publicar(self, evento: Evento) -> None:
        self.almacen.agregar_evento(evento)
        for fn in self.suscriptores:
            fn(evento)

    def suscribir(self, fn: Callable[[Evento], None]) -> None:
        self.suscriptores.append(fn)


class RemotoEnMemoria:
    def __init__(self) -> None:
        self.prs: dict[str, PR] = {}
        self.borradores: dict[int, bool] = {}
        self.estados: dict[int, EstadoPR] = {}
        self.textos: dict[int, list[str]] = {}

    def buscar_pr(self, rama: str) -> PR | None:
        return self.prs.get(rama)

    def abrir_pr_borrador(self, rama: str, base: str, titulo: str, cuerpo: str) -> PR:
        if rama not in self.prs:
            n = len(self.prs) + 1
            self.prs[rama] = PR(n, f"https://host.invalido/pull/{n}")
            self.borradores[n] = True
        return self.prs[rama]

    def comentar(self, pr: PR, cuerpo: str, marcador: str) -> None:
        lista = self.textos.setdefault(pr.numero, [])
        if not any(marcador in c for c in lista):
            lista.append(cuerpo if marcador in cuerpo else f"{marcador}\n\n{cuerpo}")

    def marcar_listo(self, pr: PR) -> None:
        self.borradores[pr.numero] = False

    def estado_pr(self, pr: PR) -> EstadoPR:
        return self.estados.get(pr.numero, "abierto")


class HostEnMemoria:
    def __init__(self, remoto: RemotoEnMemoria) -> None:
        self.remoto = remoto

    def comentarios(self, pr: PR) -> list[str]:
        return self.remoto.textos.get(pr.numero, [])

    def es_borrador(self, pr: PR) -> bool:
        return self.remoto.borradores[pr.numero]

    def fijar_estado(self, pr: PR, estado: str) -> None:
        self.remoto.estados[pr.numero] = estado  # type: ignore[assignment]


class GateSinShell:
    """Corre cada comando directamente (sin intérprete de comandos): un timeout mata al proceso."""

    def correr(self, comandos: tuple[Comando, ...], cwd: Path, log: Path) -> ResultadoGate:
        hechos: list[ResultadoComando] = []
        with log.open("ab") as f:
            for c in comandos:
                inicio = time.monotonic()
                try:
                    r = subprocess.run(
                        c.cmd if os.name == "nt" else shlex.split(c.cmd),
                        cwd=cwd,
                        stdout=f,
                        stderr=subprocess.STDOUT,
                        timeout=c.timeout_s,
                    )
                    codigo, expiro = r.returncode, False
                except subprocess.TimeoutExpired:
                    codigo, expiro = None, True
                hechos.append(ResultadoComando(c.nombre, codigo, time.monotonic() - inicio, expiro))
                if codigo != 0:
                    break
        return ResultadoGate(all(h.codigo == 0 for h in hechos), tuple(hechos))


class AgenteEnProceso:
    """Interpreta el guion en este mismo proceso, sin lanzar `claude`; usa el mismo filtro de
    entorno que el adaptador real."""

    def __init__(self, guion: dict[str, Any]) -> None:
        self.guion = guion

    def ejecutar(self, pedido: PedidoAgente, log: Path) -> RespuestaAgente:
        g, inicio = self.guion, time.perf_counter()
        sesion = g.get("sesion", "sesion-falsa")
        with tempfile.TemporaryDirectory() as gh_vacio, log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"type": "system", "subtype": "init"}) + "\n")
            f.flush()
            if "esperar" in g:
                limite = time.monotonic() + 5
                while not Path(g["esperar"]).exists() and time.monotonic() < limite:
                    time.sleep(0.05)
            env = entorno_agente(os.environ, Path(gh_vacio))
            comandos = []
            for c in g.get("comandos", []):
                r = subprocess.run(
                    c, cwd=pedido.cwd, env=env, capture_output=True, text=True, encoding="utf-8"
                )
                comandos.append({"codigo": r.returncode, "salida": r.stdout + r.stderr})
            if "registro" in g:
                visible = {
                    k: v
                    for k, v in env.items()
                    if not any(s in k for s in ("TOKEN", "SECRET", "KEY"))
                }
                registro = {"variables": sorted(env), "entorno": visible, "comandos": comandos}
                Path(g["registro"]).write_text(json.dumps(registro), encoding="utf-8")
            error, consumo = g.get("error"), g.get("consumo", {})
            texto = error or g.get("texto_final", "listo")
            f.write(json.dumps({"type": "result", "result": texto}) + "\n")
        return RespuestaAgente(
            ok=not error,
            sesion=sesion,
            texto_final="" if error else texto,
            tokens_entrada=consumo.get("tokens_entrada", 0),
            tokens_salida=consumo.get("tokens_salida", 0),
            tokens_cache=consumo.get("tokens_cache", 0),
            costo_usd=consumo.get("costo_usd", 0.0),
            duracion_s=max(time.perf_counter() - inicio, 1e-9),
            error=error,
        )


@pytest.fixture
def almacen(tmp_path: Path) -> AlmacenEnMemoria:
    return AlmacenEnMemoria(tmp_path / "estado")


@pytest.fixture
def bus(almacen: AlmacenEnMemoria) -> BusDeLista:
    return BusDeLista(almacen)


@pytest.fixture
def remoto() -> RemotoEnMemoria:
    return RemotoEnMemoria()


@pytest.fixture
def host(remoto: RemotoEnMemoria) -> HostEnMemoria:
    return HostEnMemoria(remoto)


@pytest.fixture
def gate() -> GateSinShell:
    return GateSinShell()


@pytest.fixture
def guiones() -> dict[str, Any]:
    return {}


@pytest.fixture
def guion(guiones: dict[str, Any]) -> Guion:
    def fijar(datos: dict[str, Any]) -> None:
        guiones.clear()
        guiones.update(datos)

    return fijar


@pytest.fixture
def agente(guiones: dict[str, Any]) -> AgenteEnProceso:
    return AgenteEnProceso(guiones)


class TestAlmacenNuevo(ContratoAlmacen):
    pass


class TestBusNuevo(ContratoBus):
    pass


class TestRemotoNuevo(ContratoRemoto):
    pass


class TestGateNuevo(ContratoGate):
    pass


class TestAgenteNuevo(ContratoAgente):
    pass
