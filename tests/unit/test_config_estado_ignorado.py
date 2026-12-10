from pathlib import Path

import pytest

from fabrica.config import ConfiguracionInvalida, cargar

from .conftest import ETAPAS, TOML_ANGULAR, crear_proyecto


def test_falla_si_el_estado_no_esta_ignorado(tmp_path: Path) -> None:
    raiz = crear_proyecto(tmp_path, TOML_ANGULAR, ignorar_estado=False)
    with pytest.raises(ConfiguracionInvalida) as e:
        cargar(raiz, etapas=ETAPAS, entorno={})
    assert e.value.campo == ".gitignore"
    assert ".fabrica/estado/" in e.value.motivo


def test_acepta_el_estado_ignorado(proyecto: Path) -> None:
    cargar(proyecto, etapas=ETAPAS, entorno={})
