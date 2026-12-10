"""`Gate` con comandos de shell: en orden, con tiempo máximo y salida al log (R-5)."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from fabrica.dominio.modelos import Comando
from fabrica.puertos import ResultadoComando, ResultadoGate


def _cortar_arbol(p: subprocess.Popen[bytes]) -> None:
    """Un e2e colgado deja hijos (navegador, servidor): se corta todo el árbol."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        os.killpg(p.pid, signal.SIGKILL)
    p.wait()


class GateShell:
    def correr(self, comandos: tuple[Comando, ...], cwd: Path, log: Path) -> ResultadoGate:
        log.parent.mkdir(parents=True, exist_ok=True)
        resultados: list[ResultadoComando] = []
        with log.open("ab") as f:
            for c in comandos:
                f.write(f"$ {c.nombre}: {c.cmd}\n".encode())
                f.flush()
                inicio = time.monotonic()
                # Los comandos los escribe la persona dueña del proyecto en .fabrica/ (R-5).
                p = subprocess.Popen(
                    c.cmd,
                    shell=True,
                    cwd=cwd,
                    stdout=f,
                    stderr=subprocess.STDOUT,
                    start_new_session=sys.platform != "win32",
                )
                try:
                    codigo: int | None = p.wait(timeout=c.timeout_s)
                    expiro = False
                except subprocess.TimeoutExpired:
                    _cortar_arbol(p)
                    codigo, expiro = None, True
                duracion = round(time.monotonic() - inicio, 3)
                fin = f"tiempo agotado ({c.timeout_s} s)" if expiro else f"código {codigo}"
                f.write(f"[{c.nombre}: {fin}, {duracion} s]\n".encode())
                f.flush()
                resultados.append(ResultadoComando(c.nombre, codigo, duracion, expiro))
                if codigo != 0:
                    break
        return ResultadoGate(ok=all(r.codigo == 0 for r in resultados), comandos=tuple(resultados))
