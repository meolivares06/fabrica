import json

import pytest

from fabrica.dominio.modelos import (
    PR,
    Bloque,
    Bloquear,
    Bloqueo,
    EstadoEtapa,
    Ok,
    Reintentar,
    Respuesta,
    Trabajo,
)


def test_resultados_de_etapa() -> None:
    assert Ok() == Ok()
    r = Reintentar(volver_a="construir", motivo="gate rojo")
    assert (r.volver_a, r.motivo) == ("construir", "gate rojo")
    assert Bloquear(motivo="sin definicion").pregunta is None
    assert Bloquear(motivo="m", pregunta="¿fecha o nombre?").pregunta == "¿fecha o nombre?"


def test_bloque_nuevo_arma_la_rama() -> None:
    b = Bloque.nuevo(spec="001", unidad="US1", numero=1, tareas=("T010", "T011"))
    assert b.rama == "fabrica/001-US1-b1"
    assert b.estado == "pendiente"


@pytest.mark.parametrize("estado", ["pendiente", "en_curso", "listo", "mergeado", "bloqueado"])
def test_bloque_acepta_sus_cinco_estados(estado: str) -> None:
    Bloque(numero=1, tareas=(), rama="fabrica/001-US1-b1", estado=estado)  # type: ignore[arg-type]


def test_bloque_rechaza_otro_estado() -> None:
    with pytest.raises(ValueError):
        Bloque(numero=1, tareas=(), rama="fabrica/001-US1-b1", estado="hecho")  # type: ignore[arg-type]


def _trabajo_completo() -> Trabajo:
    return Trabajo.nuevo(
        spec="001",
        unidad="US1",
        bloque=Bloque.nuevo(spec="001", unidad="US1", numero=1, tareas=("T010",)),
        pipeline=("preparar", "construir", "verificar", "revisar"),
    ).reemplazar(
        plan_aprobado_en="2026-12-10T10:00:00Z",
        etapa_actual="construir",
        etapas={"preparar": EstadoEtapa("ok", 1, "2026-12-10T10:00:01Z", "2026-12-10T10:01:00Z")},
        intentos_construccion=2,
        ronda=1,
        worktree="/tmp/wt",
        sha_partida="a" * 40,
        sha_base_verde="a" * 40,
        hash_preparacion="h",
        sha_revisado="b" * 40,
        pr=PR(numero=7, url="https://github.com/o/r/pull/7"),
        publicaciones={"push": "b" * 40},
        bloqueo=Bloqueo(motivo="falta definicion", pregunta="¿orden?", etapa="construir"),
        respuestas=(Respuesta(texto="por fecha", fecha="2026-12-10T11:00:00Z"),),
        sesion_revisor="s-1",
    )


def test_trabajo_id_sigue_el_formato() -> None:
    assert _trabajo_completo().id == "001-US1-b1"


def test_trabajo_ida_y_vuelta_por_json_sin_perdida() -> None:
    t = _trabajo_completo()
    assert Trabajo.desde_dict(json.loads(json.dumps(t.a_dict()))) == t


def test_trabajo_nuevo_arranca_vacio() -> None:
    t = Trabajo.nuevo(
        spec="001",
        unidad="setup",
        bloque=Bloque.nuevo(spec="001", unidad="setup", numero=1, tareas=("T001",)),
        pipeline=("verificar", "revisar"),
    )
    assert t.plan_aprobado_en is None
    assert t.etapa_actual == "verificar"
    assert (t.intentos_construccion, t.ronda) == (0, 0)
    assert t.pr is None and t.bloqueo is None
    assert Trabajo.desde_dict(json.loads(json.dumps(t.a_dict()))) == t
