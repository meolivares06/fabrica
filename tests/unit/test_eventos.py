import json

import pytest

from fabrica.dominio.eventos import TIPOS, Evento

TIPOS_DEL_CONTRATO = {
    "trabajo_creado",
    "plan_aprobado",
    "etapa_iniciada",
    "agente_iniciado",
    "agente_terminado",
    "etapa_terminada",
    "pr_abierto",
    "hallazgo_registrado",
    "hallazgo_resuelto",
    "pr_listo",
    "bloqueado",
    "desbloqueado",
    "mergeado",
}


def test_estan_todos_los_tipos_del_contrato() -> None:
    assert set(TIPOS) == TIPOS_DEL_CONTRATO


@pytest.mark.parametrize("tipo", sorted(TIPOS_DEL_CONTRATO))
def test_cada_tipo_es_una_linea_json(tipo: str) -> None:
    e = Evento.nuevo(tipo, "001-US1-b1", etapa="gate", intento=2)
    linea = e.a_linea()
    assert "\n" not in linea
    d = json.loads(linea)
    assert set(d) == {"tipo", "trabajo", "fecha", "datos"}
    assert d["tipo"] == tipo and d["trabajo"] == "001-US1-b1"
    assert d["fecha"].endswith("Z")
    assert d["datos"] == {"etapa": "gate", "intento": 2}
    assert Evento.desde_linea(linea) == e


def test_nuevo_rechaza_un_tipo_desconocido() -> None:
    with pytest.raises(ValueError):
        Evento.nuevo("inventado", "001-US1-b1")


def test_un_tipo_desconocido_se_lee_sin_error() -> None:
    linea = '{"tipo": "del_futuro", "trabajo": "t", "fecha": "2026-12-10T00:00:00Z", "datos": {}}'
    assert Evento.desde_linea(linea).tipo == "del_futuro"
