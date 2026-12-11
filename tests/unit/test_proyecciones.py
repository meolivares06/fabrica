from fabrica.aplicacion.proyecciones import proyectar
from fabrica.dominio.eventos import Evento


def _e(tipo: str, trabajo: str = "001-US1-b1", **datos: object) -> Evento:
    return Evento.nuevo(tipo, trabajo, **datos)


CREADO = _e("trabajo_creado", unidad="US1", bloque=1, tareas=["T002"], rama="r", pipeline=[])


def test_arma_unidad_bloque_etapa_intento_ronda_y_pr() -> None:
    eventos = [
        CREADO,
        _e("etapa_iniciada", etapa="construir", intento=1, ronda=0, log="logs/construir-1.log"),
        _e("etapa_terminada", etapa="construir", resultado="ok", intento=1, ronda=0),
        _e("etapa_iniciada", etapa="revisar", intento=2, ronda=1, log="logs/revisar-2.log"),
        _e("pr_abierto", numero=7, url="https://h/pull/7", rama="r", base="main"),
    ]
    (v,) = proyectar(eventos)
    assert (v.id, v.unidad, v.bloque) == ("001-US1-b1", "US1", 1)
    assert (v.etapa, v.intento, v.ronda) == ("revisar", 2, 1)
    assert (v.pr_numero, v.pr_url) == (7, "https://h/pull/7")
    assert v.bloqueo is None


def test_un_bloqueo_queda_hasta_que_llega_desbloqueado() -> None:
    bloqueado = _e(
        "bloqueado", etapa="construir", motivo="falta una definición", pregunta="¿Orden?"
    )
    (v,) = proyectar([CREADO, bloqueado])
    assert (v.bloqueo.etapa, v.bloqueo.motivo, v.bloqueo.pregunta) == (  # type: ignore[union-attr]
        "construir",
        "falta una definición",
        "¿Orden?",
    )
    (v,) = proyectar([CREADO, bloqueado, _e("desbloqueado", etapa="construir")])
    assert v.bloqueo is None


def test_marca_listo_y_mergeado() -> None:
    (v,) = proyectar([CREADO, _e("pr_listo", numero=7, sha="abc")])
    assert (v.listo, v.mergeado) == (True, False)
    (v,) = proyectar([CREADO, _e("pr_listo", numero=7, sha="abc"), _e("mergeado", numero=7)])
    assert v.mergeado is True


def test_separa_los_trabajos_en_el_orden_en_que_aparecen() -> None:
    otro = _e(
        "trabajo_creado", "001-US2-b1", unidad="US2", bloque=1, tareas=[], rama="r", pipeline=[]
    )
    vistas = proyectar(
        [CREADO, otro, _e("etapa_iniciada", etapa="gate", intento=1, ronda=0, log="l")]
    )
    assert [(v.id, v.etapa) for v in vistas] == [("001-US1-b1", "gate"), ("001-US2-b1", None)]


def test_ignora_los_tipos_desconocidos() -> None:
    raro = Evento(tipo="de_una_version_futura", trabajo="001-US1-b1", fecha="2026-12-11T00:00:00Z")
    (v,) = proyectar([CREADO, raro])
    assert v.unidad == "US1"


def test_sin_eventos_no_hay_trabajos() -> None:
    assert proyectar([]) == []
