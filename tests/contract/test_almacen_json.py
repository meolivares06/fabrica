import json
from pathlib import Path

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.dominio.modelos import Consumo

from .contrato_almacen import ContratoAlmacen, trabajo


@pytest.fixture
def almacen(tmp_path: Path) -> AlmacenJson:
    return AlmacenJson(tmp_path / "estado")


class TestAlmacenJson(ContratoAlmacen):
    pass


def _consumo(rol: str) -> Consumo:
    return Consumo(
        trabajo="001-US1-b1",
        bloque=1,
        rol=rol,
        modelo="m",
        etapa="construir",
        sesion="s1",
        tokens_entrada=10,
        tokens_salida=5,
        tokens_cache=0,
        costo_usd=0.01,
        duracion_s=1.5,
        fecha="2026-12-10T10:00:00Z",
    )


def test_consumo_se_agrega_en_consumo_jsonl(almacen: AlmacenJson) -> None:
    almacen.agregar_consumo(_consumo("builder"))
    almacen.agregar_consumo(_consumo("revisor"))
    lineas = (almacen.carpeta("001-US1-b1") / "consumo.jsonl").read_text("utf-8").splitlines()
    assert [json.loads(linea)["rol"] for linea in lineas] == ["builder", "revisor"]


def test_estructura_en_disco(almacen: AlmacenJson, tmp_path: Path) -> None:
    t = trabajo()
    almacen.guardar(t)
    carpeta = tmp_path / "estado" / t.id
    assert almacen.carpeta(t.id) == carpeta
    assert json.loads((carpeta / "job.json").read_text("utf-8"))["id"] == t.id
    assert (carpeta / "logs").is_dir()
    assert [p.name for p in carpeta.iterdir() if p.suffix == ".tmp"] == []
