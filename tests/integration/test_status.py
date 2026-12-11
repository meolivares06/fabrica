import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.aplicacion import casos_uso
from fabrica.dominio.eventos import Evento

from .conftest import Proyecto

pytestmark = pytest.mark.integration

URL = "https://github.com/dueno/proyecto/pull/7"


def _trabajos(p: Proyecto) -> None:
    """US1 en revisión con PR y US2 bloqueada con una pregunta."""
    almacen = AlmacenJson(p.raiz / ".fabrica" / "estado")
    bus = BusMemoria(almacen)
    for id, unidad in (("001-US1-b1", "US1"), ("001-US2-b1", "US2")):
        bus.publicar(
            Evento.nuevo(
                "trabajo_creado", id, unidad=unidad, bloque=1, tareas=[], rama="r", pipeline=[]
            )
        )
    bus.publicar(Evento.nuevo("pr_abierto", "001-US1-b1", numero=7, url=URL, rama="r", base="main"))
    bus.publicar(
        Evento.nuevo("etapa_iniciada", "001-US1-b1", etapa="revisar", intento=2, ronda=1, log="l")
    )
    bus.publicar(
        Evento.nuevo(
            "bloqueado",
            "001-US2-b1",
            etapa="construir",
            motivo="el builder necesita una definición",
            pregunta="¿La despedida lleva nombre?",
        )
    )


def test_status_lista_cada_trabajo(proyecto: Proyecto, capsys: pytest.CaptureFixture[str]) -> None:
    _trabajos(proyecto)
    assert casos_uso.status(proyecto.raiz, None) == 0
    salida = capsys.readouterr().out
    linea1, linea2 = (next(x for x in salida.splitlines() if id in x) for id in ("US1", "US2"))
    for esperado in ("001-US1-b1", "revisar", "intento 2", "ronda 1", URL):
        assert esperado in linea1, esperado
    for esperado in ("001-US2-b1", "BLOQUEADO", "el builder necesita una definición"):
        assert esperado in linea2, esperado


def test_status_de_un_trabajo_muestra_el_detalle(
    proyecto: Proyecto, capsys: pytest.CaptureFixture[str]
) -> None:
    _trabajos(proyecto)
    assert casos_uso.status(proyecto.raiz, "001-US2-b1") == 0
    salida = capsys.readouterr().out
    for esperado in (
        "Trabajo: 001-US2-b1",
        "Unidad: US2",
        "Bloque: 1",
        "Bloqueo: el builder necesita una definición (etapa construir)",
        "Pregunta: ¿La despedida lleva nombre?",
    ):
        assert esperado in salida, esperado
    assert "001-US1-b1" not in salida


def test_status_del_detalle_incluye_etapa_intento_ronda_y_pr(
    proyecto: Proyecto, capsys: pytest.CaptureFixture[str]
) -> None:
    _trabajos(proyecto)
    assert casos_uso.status(proyecto.raiz, "001-US1-b1") == 0
    salida = capsys.readouterr().out
    for esperado in ("Etapa: revisar", "Intento: 2", "Ronda: 1", f"PR: {URL}"):
        assert esperado in salida, esperado
    assert "Bloqueo" not in salida


def test_status_sin_trabajos_lo_dice(
    proyecto: Proyecto, capsys: pytest.CaptureFixture[str]
) -> None:
    assert casos_uso.status(proyecto.raiz, None) == 0
    assert "no hay trabajos" in capsys.readouterr().out.lower()


def test_status_de_un_trabajo_inexistente_sale_con_1(
    proyecto: Proyecto, capsys: pytest.CaptureFixture[str]
) -> None:
    assert casos_uso.status(proyecto.raiz, "001-US9-b1") == 1
    assert "001-US9-b1" in capsys.readouterr().err
