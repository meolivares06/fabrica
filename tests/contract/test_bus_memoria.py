from pathlib import Path

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria

from .contrato_bus import ContratoBus


@pytest.fixture
def almacen(tmp_path: Path) -> AlmacenJson:
    return AlmacenJson(tmp_path / "estado")


@pytest.fixture
def bus(almacen: AlmacenJson) -> BusMemoria:
    return BusMemoria(almacen)


class TestBusMemoria(ContratoBus):
    pass
