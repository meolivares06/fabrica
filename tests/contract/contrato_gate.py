"""Batería de contrato de `Gate` (contracts/puertos.md).

Una implementación nueva hereda `ContratoGate` y define el fixture `gate`.
"""

import sys
import time
from pathlib import Path

from fabrica.dominio.modelos import Comando
from fabrica.puertos import Gate


def py(codigo: str) -> str:
    """Comando de shell que corre `codigo` con este Python (sin comillas dobles adentro)."""
    return f'"{sys.executable}" -c "{codigo}"'


def cmd(nombre: str, codigo: str, timeout_s: int = 30) -> Comando:
    return Comando(nombre, py(codigo), timeout_s)


class ContratoGate:
    def test_corre_en_orden_en_el_cwd_y_deja_la_salida_en_el_log(
        self, gate: Gate, tmp_path: Path
    ) -> None:
        log = tmp_path / "gate.log"
        r = gate.correr(
            (
                cmd("lint", "import os; print('lint en', os.getcwd())"),
                cmd("pruebas", "import sys; print('pruebas ok'); print('aviso', file=sys.stderr)"),
            ),
            tmp_path,
            log,
        )
        assert r.ok
        assert [(c.nombre, c.codigo, c.expiro) for c in r.comandos] == [
            ("lint", 0, False),
            ("pruebas", 0, False),
        ]
        texto = log.read_text(encoding="utf-8")
        assert texto.index(f"lint en {tmp_path}") < texto.index("pruebas ok")
        assert "aviso" in texto

    def test_se_detiene_en_el_primer_fallo(self, gate: Gate, tmp_path: Path) -> None:
        r = gate.correr(
            (
                cmd("lint", "print('ok')"),
                cmd("unitarias", "import sys; print('2 fallidas'); sys.exit(3)"),
                cmd("e2e", "open('no-debia-correr', 'w')"),
            ),
            tmp_path,
            tmp_path / "gate.log",
        )
        assert not r.ok
        assert [(c.nombre, c.codigo) for c in r.comandos] == [("lint", 0), ("unitarias", 3)]
        assert not (tmp_path / "no-debia-correr").exists()
        assert "2 fallidas" in (tmp_path / "gate.log").read_text(encoding="utf-8")

    def test_un_tiempo_agotado_es_un_fallo_y_corta_los_procesos(
        self, gate: Gate, tmp_path: Path
    ) -> None:
        colgado = cmd("e2e", "import time; time.sleep(2); open('tarde', 'w')", timeout_s=1)
        inicio = time.monotonic()
        r = gate.correr((colgado, cmd("despues", "print(1)")), tmp_path, tmp_path / "gate.log")
        assert time.monotonic() - inicio < 2
        assert not r.ok
        (e2e,) = r.comandos
        assert (e2e.nombre, e2e.codigo, e2e.expiro) == ("e2e", None, True)
        time.sleep(2.5)
        assert not (tmp_path / "tarde").exists()

    def test_sin_comandos_es_ok(self, gate: Gate, tmp_path: Path) -> None:
        assert gate.correr((), tmp_path, tmp_path / "gate.log").ok
