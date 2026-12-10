"""Batería de contrato de `BusEventos` (contracts/puertos.md).

Una implementación nueva hereda `ContratoBus` y define los fixtures `almacen` y `bus`
(el bus construido sobre ese almacén).
"""

from fabrica.dominio.eventos import Evento
from fabrica.puertos import AlmacenEstado, BusEventos

E1 = Evento.nuevo("etapa_iniciada", "001-US1-b1", etapa="construir")
E2 = Evento.nuevo("etapa_terminada", "001-US1-b1", etapa="construir", resultado="ok")


class ContratoBus:
    def test_cada_evento_publicado_queda_en_el_almacen(
        self, almacen: AlmacenEstado, bus: BusEventos
    ) -> None:
        bus.publicar(E1)
        bus.publicar(E2)
        assert list(almacen.eventos("001-US1-b1")) == [E1, E2]

    def test_cada_suscriptor_recibe_los_eventos_en_orden(self, bus: BusEventos) -> None:
        a: list[Evento] = []
        b: list[Evento] = []
        bus.suscribir(a.append)
        bus.suscribir(b.append)
        bus.publicar(E1)
        bus.publicar(E2)
        assert a == b == [E1, E2]

    def test_publicar_sin_suscriptores_no_falla(self, bus: BusEventos) -> None:
        bus.publicar(E1)
