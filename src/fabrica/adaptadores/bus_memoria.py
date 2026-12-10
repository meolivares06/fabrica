"""`BusEventos` en el mismo proceso: guarda cada evento y avisa a los suscriptores."""

from __future__ import annotations

from collections.abc import Callable

from fabrica.dominio.eventos import Evento
from fabrica.puertos import AlmacenEstado


class BusMemoria:
    def __init__(self, almacen: AlmacenEstado) -> None:
        self._almacen = almacen
        self._suscriptores: list[Callable[[Evento], None]] = []

    def publicar(self, evento: Evento) -> None:
        self._almacen.agregar_evento(evento)
        for fn in self._suscriptores:
            fn(evento)

    def suscribir(self, fn: Callable[[Evento], None]) -> None:
        self._suscriptores.append(fn)
