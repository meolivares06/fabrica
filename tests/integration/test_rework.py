import json
import os
from pathlib import Path
from typing import Any

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso

from ..conftest import Dobles
from .conftest import Proyecto, crear_proyecto
from .test_run_us1 import ID, RevisarNula, _builder

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def revisar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(arranque.ETAPAS, "revisar", RevisarNula)


def _job(p: Proyecto) -> Any:
    return AlmacenJson(p.raiz / ".fabrica" / "estado").cargar(ID)


def _eventos(p: Proyecto) -> list[Any]:
    return list(AlmacenJson(p.raiz / ".fabrica" / "estado").eventos(ID))


def _prs(dobles: Dobles) -> list[dict[str, Any]]:
    prs: list[dict[str, Any]] = json.loads(dobles.estado_gh.read_text("utf-8"))["prs"]
    return prs


def test_rework_guarda_la_respuesta_la_entrega_al_agente_y_sigue_desde_la_etapa_bloqueada(
    tmp_path: Path, dobles: Dobles
) -> None:
    p = crear_proyecto(tmp_path)
    pregunta = "¿El saludo lleva el nombre?"
    _builder(dobles, p, {"estado": "bloqueado", "pregunta": pregunta})
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 2
    assert _job(p).bloqueo.etapa == "construir"

    _builder(dobles, p)
    registro = tmp_path / "registro.json"
    guion = json.loads(dobles.guion_claude.read_text("utf-8"))
    dobles.guion_claude.write_text(json.dumps({**guion, "registro": str(registro)}), "utf-8")
    assert casos_uso.rework(p.raiz, ID, "sí, con el nombre") == 0

    t = _job(p)
    assert [r.texto for r in t.respuestas] == ["sí, con el nombre"]
    assert t.bloqueo is None and t.bloque.estado == "en_curso"
    assert "sí, con el nombre" in json.loads(registro.read_text("utf-8"))["stdin"]
    (desbloqueado,) = [e for e in _eventos(p) if e.tipo == "desbloqueado"]
    assert desbloqueado.datos["etapa"] == "construir"
    assert desbloqueado.datos["respuesta"] == "sí, con el nombre"
    assert len(_prs(dobles)) == 1


def test_rework_tras_agotar_los_intentos_de_construccion_da_otros_intentos(
    tmp_path: Path, dobles: Dobles
) -> None:
    p = crear_proyecto(tmp_path)
    _builder(dobles, p, {"estado": "terminado"})  # informe inválido: reintenta hasta el tope
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 2
    assert _job(p).intentos_construccion == 3

    _builder(dobles, p)
    assert casos_uso.rework(p.raiz, ID, None) == 0
    assert len(_prs(dobles)) == 1


def test_rework_sin_respuesta_reintenta_solo_la_publicacion_pendiente(
    tmp_path: Path, dobles: Dobles
) -> None:
    p = crear_proyecto(tmp_path)
    _builder(dobles, p)
    hook = p.repos.remoto / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho rechazado >&2\nexit 1\n", encoding="utf-8")
    os.chmod(hook, 0o755)
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 2
    assert _job(p).bloqueo.etapa == "publicar"
    consumo = p.raiz / ".fabrica" / "estado" / ID / "consumo.jsonl"
    llamadas = len(consumo.read_text("utf-8").splitlines())

    hook.unlink()
    assert casos_uso.rework(p.raiz, ID, None) == 0

    assert len(consumo.read_text("utf-8").splitlines()) == llamadas  # el builder no corrió otra vez
    assert len(_prs(dobles)) == 1
    desbloqueado = next(e for e in _eventos(p) if e.tipo == "desbloqueado")
    assert "respuesta" not in desbloqueado.datos


def test_rework_de_un_trabajo_que_no_esta_bloqueado_o_no_existe_sale_con_1(
    tmp_path: Path, dobles: Dobles, capsys: pytest.CaptureFixture[str]
) -> None:
    p = crear_proyecto(tmp_path)
    assert casos_uso.rework(p.raiz, ID, None) == 1
    assert ID in capsys.readouterr().err
    _builder(dobles, p)
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    assert casos_uso.rework(p.raiz, ID, "algo") == 1
    assert "no está bloqueado" in capsys.readouterr().err
