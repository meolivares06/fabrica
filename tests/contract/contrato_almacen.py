"""Batería de contrato de `AlmacenEstado` (contracts/puertos.md).

Una implementación nueva la usa heredando `ContratoAlmacen` y definiendo el fixture `almacen`.
"""

from dataclasses import replace

import pytest

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import (
    PR,
    Bloque,
    Bloqueo,
    EstadoEtapa,
    Respuesta,
    Trabajo,
)
from fabrica.puertos import AlmacenEstado


def trabajo(unidad: str = "US1") -> Trabajo:
    t = Trabajo.nuevo("001", unidad, Bloque.nuevo("001", unidad, 1, ("T001",)), ("a", "b"))
    return t.reemplazar(
        etapas={"a": EstadoEtapa("ok", 1, "2026-12-10T10:00:00Z", "2026-12-10T10:01:00Z")},
        pr=PR(7, "https://x/pr/7"),
        publicaciones={"push": "abc123"},
        bloqueo=Bloqueo("falta definición", "¿fecha o nombre?", "b"),
        respuestas=(Respuesta("la fecha", "2026-12-10T11:00:00Z"),),
    )


class ContratoAlmacen:
    def test_guardar_y_cargar_devuelve_lo_mismo(self, almacen: AlmacenEstado) -> None:
        t = trabajo()
        almacen.guardar(t)
        assert almacen.cargar(t.id) == t

    def test_cargar_un_trabajo_inexistente_devuelve_none(self, almacen: AlmacenEstado) -> None:
        assert almacen.cargar("001-US9-b1") is None

    def test_guardar_de_nuevo_reemplaza(self, almacen: AlmacenEstado) -> None:
        t = trabajo()
        almacen.guardar(t)
        almacen.guardar(t.reemplazar(ronda=2))
        cargado = almacen.cargar(t.id)
        assert cargado is not None and cargado.ronda == 2

    def test_listar_devuelve_los_ids_guardados(self, almacen: AlmacenEstado) -> None:
        assert almacen.listar() == []
        almacen.guardar(trabajo("US2"))
        almacen.guardar(trabajo("US1"))
        assert sorted(almacen.listar()) == ["001-US1-b1", "001-US2-b1"]

    def test_los_eventos_se_leen_en_orden(self, almacen: AlmacenEstado) -> None:
        e1 = Evento.nuevo("trabajo_creado", "001-US1-b1", unidad="US1")
        e2 = Evento.nuevo("trabajo_creado", "001-US2-b1", unidad="US2")
        e3 = Evento.nuevo("plan_aprobado", "001-US1-b1", por="terminal")
        for e in (e1, e2, e3):
            almacen.agregar_evento(e)
        assert list(almacen.eventos("001-US1-b1")) == [e1, e3]
        assert list(almacen.eventos("001-US2-b1")) == [e2]
        todos = list(almacen.eventos())
        assert sorted(todos, key=repr) == sorted([e1, e2, e3], key=repr)
        assert [e for e in todos if e.trabajo == "001-US1-b1"] == [e1, e3]

    def test_sin_eventos_no_falla(self, almacen: AlmacenEstado) -> None:
        assert list(almacen.eventos("001-US1-b1")) == []
        assert list(almacen.eventos()) == []

    def test_carpeta_del_trabajo_existe(self, almacen: AlmacenEstado) -> None:
        assert almacen.carpeta("001-US1-b1").is_dir()

    def test_un_fallo_durante_guardar_deja_la_version_anterior(
        self, almacen: AlmacenEstado
    ) -> None:
        t = trabajo()
        almacen.guardar(t)
        roto = replace(t, publicaciones={"push": object()}, ronda=1)  # no serializable
        with pytest.raises(Exception):  # noqa: B017 - cualquier error sirve: importa lo guardado
            almacen.guardar(roto)
        assert almacen.cargar(t.id) == t
