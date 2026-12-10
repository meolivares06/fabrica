from pathlib import Path

import pytest

from fabrica.config import ConfiguracionInvalida, cargar

from .conftest import ETAPAS, TOML_ANGULAR, crear_proyecto

PIPELINE_ORIGINAL = """pipeline = ["preparar", "gate_base", "construir", "verificar", "gate",
            "publicar", "revisar", "corregir", "listo"]"""


def _con_pipeline(tmp_path: Path, etapas: list[str]) -> Path:
    assert PIPELINE_ORIGINAL in TOML_ANGULAR
    lista = ", ".join(f'"{e}"' for e in etapas)
    return crear_proyecto(
        tmp_path, TOML_ANGULAR.replace(PIPELINE_ORIGINAL, f"pipeline = [{lista}]")
    )


def test_acepta_el_pipeline_del_mvp(tmp_path: Path) -> None:
    raiz = _con_pipeline(
        tmp_path, ["construir", "verificar", "gate", "publicar", "revisar", "listo"]
    )
    assert cargar(raiz, etapas=ETAPAS, entorno={}).pipeline[-1] == "listo"


INVALIDOS = [
    ("etapa no registrada", ["construir", "verificar", "capturas", "revisar"]),
    ("etapa repetida", ["construir", "verificar", "construir", "revisar"]),
    ("sin verificar", ["construir", "gate", "publicar", "revisar"]),
    ("verificar despues de gate", ["construir", "gate", "verificar", "publicar", "revisar"]),
    ("verificar despues de publicar", ["construir", "publicar", "verificar", "revisar"]),
    ("sin revisar", ["construir", "verificar", "gate", "publicar", "listo"]),
    ("revisar despues de listo", ["construir", "verificar", "publicar", "listo", "revisar"]),
]


@pytest.mark.parametrize(("caso", "etapas"), INVALIDOS, ids=[c[0] for c in INVALIDOS])
def test_rechaza_pipelines_que_omiten_controles(
    tmp_path: Path, caso: str, etapas: list[str]
) -> None:
    with pytest.raises(ConfiguracionInvalida) as e:
        cargar(_con_pipeline(tmp_path, etapas), etapas=ETAPAS, entorno={})
    assert e.value.campo == "pipeline"


def test_una_etapa_extra_registrada_es_valida(tmp_path: Path) -> None:
    raiz = _con_pipeline(tmp_path, ["construir", "verificar", "capturas", "revisar"])
    assert "capturas" in cargar(raiz, etapas=ETAPAS | {"capturas"}, entorno={}).pipeline
