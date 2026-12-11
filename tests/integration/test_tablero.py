import http.client
import json
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica.aplicacion import casos_uso
from fabrica.dominio.eventos import Evento
from fabrica.tablero import servidor
from fabrica.tablero.servidor import crear_servidor

from .conftest import Proyecto

pytestmark = pytest.mark.integration

ID = "001-US1-b1"
SECRETO = "valor-secreto-de-prueba-123"


def _evento(tipo: str, **datos: Any) -> str:
    return Evento.nuevo(tipo, ID, **datos).a_linea() + "\n"


class Estado:
    """`.fabrica/estado/` de un proyecto con un trabajo que ya escribió eventos y log."""

    def __init__(self, raiz: Path) -> None:
        self.carpeta = raiz / ".fabrica" / "estado"
        self.eventos = self.carpeta / ID / "eventos.jsonl"
        self.log = self.carpeta / ID / "logs" / "construir-1.log"
        self.log.parent.mkdir(parents=True)
        self.eventos.write_text(
            _evento("trabajo_creado", unidad="US1", bloque=1, tareas=[], rama="r", pipeline=[])
            + _evento("etapa_iniciada", etapa="construir", intento=1, ronda=0, log="logs/x.log"),
            encoding="utf-8",
        )
        self.log.write_text(
            json.dumps(
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "hola"}]}}
            )
            + "\n",
            encoding="utf-8",
        )

    def agregar(self, archivo: Path, texto: str) -> None:
        with archivo.open("a", encoding="utf-8") as f:
            f.write(texto)


@pytest.fixture
def estado(tmp_path: Path) -> Estado:
    return Estado(tmp_path)


@pytest.fixture
def tablero(estado: Estado) -> Iterator[servidor.Servidor]:
    srv = crear_servidor(estado.carpeta, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.cerrar()


def _get(srv: servidor.Servidor, ruta: str, metodo: str = "GET") -> http.client.HTTPResponse:
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
    c.request(metodo, ruta)
    return c.getresponse()


def _siguiente(r: http.client.HTTPResponse, contiene: str, limite_s: float = 3.0) -> str:
    """Lee líneas `data:` del SSE hasta una que contenga `contiene`, en menos de `limite_s`."""
    fin = time.monotonic() + limite_s
    while time.monotonic() < fin:
        linea = r.fp.readline().decode("utf-8")  # type: ignore[union-attr]
        if linea.startswith("data:") and contiene in linea:
            return linea
    raise AssertionError(f"no llegó {contiene!r} en {limite_s} s")


def test_escucha_solo_en_127_0_0_1(tablero: servidor.Servidor) -> None:
    assert tablero.server_address[0] == "127.0.0.1"
    assert _get(tablero, "/api/trabajos").status == 200


def test_la_pagina_es_solo_lectura(tablero: servidor.Servidor) -> None:
    r = _get(tablero, "/")
    html = r.read().decode("utf-8")
    assert r.status == 200 and "text/html" in r.getheader("Content-Type", "")
    assert "<form" not in html and "POST" not in html  # sin acciones (FR-041)


def test_api_trabajos_devuelve_la_proyeccion(tablero: servidor.Servidor) -> None:
    r = _get(tablero, "/api/trabajos")
    (trabajo,) = json.loads(r.read())
    assert (trabajo["id"], trabajo["unidad"], trabajo["etapa"]) == (ID, "US1", "construir")


def test_el_sse_de_eventos_envia_lo_existente_y_lo_nuevo_en_menos_de_3_s(
    tablero: servidor.Servidor, estado: Estado
) -> None:
    r = _get(tablero, "/api/eventos")
    assert r.getheader("Content-Type") == "text/event-stream"
    _siguiente(r, "trabajo_creado")
    estado.agregar(estado.eventos, _evento("bloqueado", etapa="construir", motivo="¿Orden?"))
    assert "¿Orden?" in json.loads(_siguiente(r, "bloqueado")[5:])["datos"]["motivo"]


def test_el_sse_del_log_envia_las_lineas_nuevas_en_menos_de_3_s(
    tablero: servidor.Servidor, estado: Estado
) -> None:
    r = _get(tablero, f"/api/log/{ID}")
    assert r.getheader("Content-Type") == "text/event-stream"
    _siguiente(r, "hola")
    nueva = {"type": "assistant", "message": {"content": [{"type": "text", "text": "línea nueva"}]}}
    estado.agregar(estado.log, json.dumps(nueva) + "\n")
    _siguiente(r, "línea nueva")


def test_el_log_de_un_trabajo_inexistente_o_con_ruta_rara_es_404(
    tablero: servidor.Servidor,
) -> None:
    assert _get(tablero, "/api/log/no-existe").status == 404
    assert _get(tablero, "/api/log/..%2F..%2Fetc").status == 404
    assert _get(tablero, "/otra-cosa").status == 404


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH"])
@pytest.mark.parametrize("ruta", ["/", "/api/trabajos", "/api/eventos", f"/api/log/{ID}"])
def test_los_metodos_que_escriben_responden_405(
    tablero: servidor.Servidor, metodo: str, ruta: str
) -> None:
    assert _get(tablero, ruta, metodo).status == 405


def _hasta(r: http.client.HTTPResponse, contiene: str, limite_s: float = 3.0) -> str:
    """Todo lo recibido por el SSE hasta ver `contiene`."""
    recibido, fin = "", time.monotonic() + limite_s
    while time.monotonic() < fin and contiene not in recibido:
        recibido += r.fp.readline().decode("utf-8")  # type: ignore[union-attr]
    assert contiene in recibido, f"no llegó {contiene!r}"
    return recibido


def test_ninguna_respuesta_muestra_prompts_ni_variables_de_entorno(
    tablero: servidor.Servidor, estado: Estado, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FABRICA_PRUEBA_TOKEN", SECRETO)
    init = {"type": "system", "subtype": "init", "cwd": "C:/x", "env": {"A": "PROMPT-DEL-AGENTE"}}
    prompt = {"type": "user", "message": {"content": "PROMPT-DEL-AGENTE"}}
    asistente = {
        "type": "assistant",
        "message": {"content": [{"type": "text", "text": f"vi {SECRETO}"}]},
    }
    lineas = [json.dumps(x) for x in (init, prompt, asistente)] + [f"salida del gate {SECRETO}"]
    estado.agregar(estado.log, "\n".join(lineas) + "\n")

    texto = _hasta(_get(tablero, f"/api/log/{ID}"), "salida del gate")

    assert "PROMPT-DEL-AGENTE" not in texto and SECRETO not in texto
    assert "hola" in texto and "vi " in texto  # el texto del asistente sí se muestra
    assert SECRETO not in _get(tablero, "/api/trabajos").read().decode("utf-8")


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto: int = s.getsockname()[1]
        return puerto


@pytest.fixture
def sin_servir(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """`board` crea el servidor real pero no se queda sirviendo: simula Ctrl+C."""
    visto: list[tuple[str, int]] = []

    def serve_forever(self: Any, *_: Any) -> None:
        visto.append(self.server_address)
        raise KeyboardInterrupt

    monkeypatch.setattr(servidor.Servidor, "serve_forever", serve_forever)
    return visto


def test_board_usa_el_puerto_de_la_config_el_entorno_o_el_argumento(
    proyecto: Proyecto,
    sin_servir: list[tuple[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    toml = proyecto.raiz / ".fabrica" / "fabrica.toml"
    p_config, p_entorno, p_arg = _puerto_libre(), _puerto_libre(), _puerto_libre()
    toml.write_text(toml.read_text("utf-8") + f"\n[tablero]\npuerto = {p_config}\n", "utf-8")
    monkeypatch.delenv("FABRICA_BOARD_PORT", raising=False)
    assert casos_uso.board(proyecto.raiz, None) == 0
    monkeypatch.setenv("FABRICA_BOARD_PORT", str(p_entorno))
    assert casos_uso.board(proyecto.raiz, None) == 0
    assert casos_uso.board(proyecto.raiz, p_arg) == 0
    assert sin_servir == [("127.0.0.1", p) for p in (p_config, p_entorno, p_arg)]
    assert f"http://127.0.0.1:{p_arg}" in capsys.readouterr().out
