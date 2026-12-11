from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso
from fabrica.dominio.modelos import Bloquear, Ok, Reintentar, ResultadoEtapa
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from .conftest import PIPELINE, crear_proyecto
from .test_run_us1 import ID, RevisarNula, _builder

pytestmark = pytest.mark.integration

CON_CAPTURAS = ["preparar", "gate_base", "construir", "verificar", "gate", "capturas", "publicar"]


@pytest.fixture(autouse=True)
def revisar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(arranque.ETAPAS, "revisar", RevisarNula)


@pytest.fixture
def registrar() -> Iterator[Callable[..., list[int]]]:
    """Registra `capturas` con la API pública; devuelve la lista donde anota cada ejecución."""

    def _registrar(*resultados: ResultadoEtapa) -> list[int]:
        llamadas: list[int] = []

        class Capturas:
            nombre = "capturas"

            def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
                llamadas.append(ctx.trabajo.intentos_construccion)
                return resultados[min(len(llamadas), len(resultados)) - 1]

        arranque.registrar_etapa("capturas", Capturas)
        return llamadas

    yield _registrar
    arranque.ETAPAS.pop("capturas", None)


def _terminadas(p: Any) -> list[str]:
    almacen = AlmacenJson(p.raiz / ".fabrica" / "estado")
    return [e.datos["etapa"] for e in almacen.eventos(ID) if e.tipo == "etapa_terminada"]


def test_una_etapa_nueva_corre_en_la_posicion_declarada(
    tmp_path: Path, dobles: Dobles, registrar: Callable[..., list[int]]
) -> None:
    p = crear_proyecto(tmp_path, pipeline=[*CON_CAPTURAS, "revisar"])
    _builder(dobles, p)
    llamadas = registrar(Ok())
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    assert llamadas == [1]
    assert _terminadas(p) == [*CON_CAPTURAS, "revisar"]


def test_un_bloquear_de_la_etapa_detiene_el_trabajo_y_aparece_en_status(
    tmp_path: Path,
    dobles: Dobles,
    registrar: Callable[..., list[int]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    p = crear_proyecto(tmp_path, pipeline=[*CON_CAPTURAS, "revisar"])
    _builder(dobles, p)
    registrar(Bloquear("faltan las capturas de pantalla", "¿Dónde se guardan?"))
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 2
    assert _terminadas(p)[-1] == "capturas" and "publicar" not in _terminadas(p)
    capsys.readouterr()
    assert casos_uso.status(p.raiz, None) == 0
    assert "BLOQUEADO en capturas: faltan las capturas de pantalla" in capsys.readouterr().out


def test_un_reintentar_de_la_etapa_cambia_el_flujo(
    tmp_path: Path, dobles: Dobles, registrar: Callable[..., list[int]]
) -> None:
    p = crear_proyecto(tmp_path, pipeline=[*CON_CAPTURAS, "revisar"])
    _builder(dobles, p)
    llamadas = registrar(Reintentar("construir", "faltó una captura"), Ok())
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    assert llamadas == [1, 2]  # la segunda vez, tras otro intento de construcción
    assert _terminadas(p).count("construir") == 2


def test_quitarla_del_pipeline_no_exige_cambios_en_el_nucleo(
    tmp_path: Path, dobles: Dobles, registrar: Callable[..., list[int]]
) -> None:
    p = crear_proyecto(tmp_path, pipeline=PIPELINE)
    _builder(dobles, p)
    llamadas = registrar(Ok())  # registrada, pero el pipeline ya no la declara
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    assert llamadas == []
    assert "capturas" not in _terminadas(p)


def test_no_se_puede_registrar_dos_veces_ni_reemplazar_una_etapa_del_nucleo(
    registrar: Callable[..., list[int]],
) -> None:
    registrar(Ok())
    with pytest.raises(ValueError, match="capturas"):
        arranque.registrar_etapa("capturas", lambda: None)  # type: ignore[arg-type, return-value]
    with pytest.raises(ValueError, match="verificar"):
        arranque.registrar_etapa("verificar", lambda: None)  # type: ignore[arg-type, return-value]
