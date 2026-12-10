from dataclasses import dataclass
from pathlib import Path

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.config import ConfiguracionInvalida
from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Ok, ResultadoEtapa
from fabrica.puertos import ContextoTrabajo

from .conftest import ETAPAS


@dataclass
class Nula:
    nombre: str

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        return Ok()


REGISTRO = {n: (lambda n=n: Nula(n)) for n in ETAPAS}


def test_cada_nombre_del_pipeline_de_la_config_se_resuelve_a_su_etapa(proyecto: Path) -> None:
    config = arranque.configuracion(proyecto, registro=REGISTRO, entorno={})
    etapas = arranque.etapas(config.pipeline, registro=REGISTRO)
    assert list(etapas) == list(config.pipeline)
    assert all(e.nombre == n for n, e in etapas.items())


def test_un_nombre_no_registrado_falla_con_mensaje_claro() -> None:
    with pytest.raises(ConfiguracionInvalida) as e:
        arranque.etapas(("construir", "capturas"), registro=REGISTRO)
    assert e.value.campo == "pipeline"
    assert "'capturas'" in e.value.motivo


def test_la_config_se_valida_contra_el_registro(proyecto: Path) -> None:
    with pytest.raises(ConfiguracionInvalida, match="etapa no registrada"):
        arranque.configuracion(proyecto, registro={}, entorno={})


def test_registra_almacen_json_y_bus_en_memoria(proyecto: Path) -> None:
    almacen = arranque.almacen(proyecto)
    assert isinstance(almacen, AlmacenJson)
    assert almacen.carpeta("001-US1-b1") == proyecto / ".fabrica" / "estado" / "001-US1-b1"
    bus = arranque.bus(almacen)
    assert isinstance(bus, BusMemoria)
    e = Evento.nuevo("plan_aprobado", "001-US1-b1", por="terminal")
    bus.publicar(e)
    assert list(almacen.eventos("001-US1-b1")) == [e]
