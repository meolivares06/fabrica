"""Un solo proceso por trabajo (FR-033): `<carpeta>/lock` con el PID, creado con O_EXCL (R-8)."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class TrabajoOcupado(Exception):
    def __init__(self, pid: int) -> None:
        super().__init__(f"otro proceso (PID {pid}) tiene el trabajo en ejecución")
        self.pid = pid


def _vivo(pid: int) -> bool:
    if sys.platform == "win32":
        # En Windows os.kill(pid, 0) termina el proceso: se consulta su código de salida.
        import ctypes

        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        codigo = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(codigo))
        k.CloseHandle(h)
        return bool(ok) and codigo.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _crear(ruta: Path) -> int:
    return os.open(ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)


@contextmanager
def adquirir(carpeta: Path) -> Iterator[None]:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "lock"
    try:
        fd = _crear(ruta)
    except FileExistsError:
        texto = ruta.read_text(encoding="utf-8").strip()
        # shortcut: un lock recién creado y aún sin PID se toma por huérfano; si dos procesos
        # arrancan a la vez sobre el mismo trabajo, escribir el PID antes de crear (rename).
        if texto.isdigit() and _vivo(int(texto)):
            raise TrabajoOcupado(int(texto)) from None
        ruta.unlink(missing_ok=True)
        try:
            fd = _crear(ruta)
        except FileExistsError:
            raise TrabajoOcupado(-1) from None
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))
    try:
        yield
    finally:
        ruta.unlink(missing_ok=True)
