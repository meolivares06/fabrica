"""Tablero local de solo lectura: lista de trabajos y SSE de eventos y de log (R-10, FR-040).

Solo escucha en 127.0.0.1 y solo atiende GET (FR-041). Lee los archivos de estado siguiéndolos
cada 0,5 s; nunca escribe.
"""

from __future__ import annotations

import json
import os
import re
import threading
from collections.abc import Callable
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.claude_code import SENSIBLES
from fabrica.aplicacion.proyecciones import proyectar

PAGINA = Path(__file__).with_name("index.html")
INTERVALO_S = 0.5
LATIDO = 10  # un comentario SSE cada 10 intervalos sin datos: así se nota un cliente que se fue
ID = re.compile(r"\w[\w.-]*")


def _ocultar(texto: str) -> str:
    """Tapa los valores de variables de entorno sensibles que hayan llegado a un log."""
    for k, v in os.environ.items():
        if len(v) >= 8 and any(s in k.upper() for s in SENSIBLES):
            texto = texto.replace(v, "***")
    return texto


def _visible(linea: str) -> str | None:
    """Qué se muestra de una línea del log; None si no se muestra nada.

    El log del agente es `stream-json`: de ahí solo sale el texto del asistente y el nombre de las
    herramientas que usa, porque los eventos de sistema y de usuario pueden traer el prompt o el
    entorno (FR-041). Lo que no es JSON (salida del gate) se muestra tal cual.
    """
    try:
        ev = json.loads(linea)
    except ValueError:
        return linea
    if not isinstance(ev, dict):
        return linea
    if ev.get("type") == "assistant":
        bloques = (ev.get("message") or {}).get("content")
        partes = (
            [
                b["text"] if b.get("type") == "text" else f"→ {b.get('name')}"
                for b in bloques
                if isinstance(b, dict) and b.get("type") in ("text", "tool_use")
            ]
            if isinstance(bloques, list)
            else []
        )
        return "\n".join(partes) or None
    if ev.get("type") == "result":
        return f"[resultado] {ev.get('result') or ''}".rstrip()
    return None


class _Seguidor:
    """Lee las líneas completas que se agregan a cada archivo desde la última vez."""

    def __init__(self) -> None:
        self.posiciones: dict[Path, int] = {}

    def nuevas(self, archivo: Path) -> list[str]:
        try:
            tam = archivo.stat().st_size
        except OSError:
            return []
        pos = self.posiciones.get(archivo, 0)
        if tam < pos:  # archivo truncado
            pos = 0
        if tam == pos:
            return []
        with archivo.open("rb") as f:
            f.seek(pos)
            datos = f.read()
        fin = datos.rfind(b"\n")
        if fin < 0:  # línea todavía incompleta
            return []
        self.posiciones[archivo] = pos + fin + 1
        return datos[:fin].decode("utf-8", errors="replace").splitlines()


class _Handler(BaseHTTPRequestHandler):
    server: Servidor

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _responder(self, codigo: int, tipo: str, cuerpo: bytes) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _no_permitido(self) -> None:
        self.send_response(405)
        self.send_header("Allow", "GET")
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_PUT = do_DELETE = do_PATCH = _no_permitido

    def _sse(self, tick: Callable[[], list[str]]) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        vacios = 0
        try:
            while not self.server.detenido.is_set():
                lineas = tick()
                vacios = 0 if lineas else vacios + 1
                for linea in lineas:
                    self.wfile.write(f"data: {linea}\n\n".encode())
                if vacios % LATIDO == LATIDO - 1:
                    self.wfile.write(b": latido\n\n")
                self.wfile.flush()
                self.server.detenido.wait(INTERVALO_S)
        except OSError:  # el navegador cerró la conexión
            pass

    def _eventos(self) -> Callable[[], list[str]]:
        seguidor = _Seguidor()

        def tick() -> list[str]:
            archivos = sorted(self.server.estado.glob("*/eventos.jsonl"))
            return [_ocultar(x) for a in archivos for x in seguidor.nuevas(a)]

        return tick

    def _log(self, id: str) -> Callable[[], list[str]]:
        seguidor = _Seguidor()

        def tick() -> list[str]:
            logs = sorted(
                (self.server.estado / id / "logs").glob("*.log"), key=lambda p: p.stat().st_mtime
            )
            if not logs:
                return []
            visibles = (_visible(x) for x in seguidor.nuevas(logs[-1]))
            return [json.dumps(_ocultar(v), ensure_ascii=False) for v in visibles if v]

        return tick

    def do_GET(self) -> None:
        ruta = unquote(urlsplit(self.path).path)
        if ruta == "/":
            self._responder(200, "text/html; charset=utf-8", PAGINA.read_bytes())
        elif ruta == "/api/trabajos":
            vistas = proyectar(AlmacenJson(self.server.estado).eventos())
            cuerpo = _ocultar(json.dumps([asdict(v) for v in vistas], ensure_ascii=False))
            self._responder(200, "application/json; charset=utf-8", cuerpo.encode())
        elif ruta == "/api/eventos":
            self._sse(self._eventos())
        elif (m := re.fullmatch(r"/api/log/([^/]+)", ruta)) and ID.fullmatch(m[1]):
            if (self.server.estado / m[1]).is_dir():
                self._sse(self._log(m[1]))
            else:
                self._responder(404, "text/plain; charset=utf-8", b"no existe el trabajo")
        else:
            self._responder(404, "text/plain; charset=utf-8", b"no encontrado")


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, estado: Path, puerto: int) -> None:
        super().__init__(("127.0.0.1", puerto), _Handler)
        self.estado = estado
        self.detenido = threading.Event()
        self._sirviendo = False

    def serve_forever(self, poll_interval: float = 0.5) -> None:
        self._sirviendo = True
        try:
            super().serve_forever(poll_interval)
        finally:
            self._sirviendo = False

    def cerrar(self) -> None:
        self.detenido.set()  # termina los SSE abiertos
        if self._sirviendo:
            self.shutdown()
        self.server_close()


def crear_servidor(estado: Path, puerto: int) -> Servidor:
    return Servidor(estado, puerto)
