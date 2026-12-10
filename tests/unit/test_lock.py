import os
import subprocess
import sys
from pathlib import Path

import pytest

from fabrica.infra.lock import TrabajoOcupado, adquirir


def _pid_muerto() -> int:
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def test_un_segundo_adquirir_sobre_el_mismo_trabajo_falla(tmp_path: Path) -> None:
    with adquirir(tmp_path):
        assert (tmp_path / "lock").read_text() == str(os.getpid())
        with pytest.raises(TrabajoOcupado) as e, adquirir(tmp_path):
            pass
        assert e.value.pid == os.getpid()
    assert not (tmp_path / "lock").exists()


def test_se_libera_aunque_falle_lo_de_adentro(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError), adquirir(tmp_path):
        raise RuntimeError("corte")
    with adquirir(tmp_path):
        pass


def test_un_lock_con_pid_inexistente_es_huerfano_y_se_reemplaza(tmp_path: Path) -> None:
    (tmp_path / "lock").write_text(str(_pid_muerto()))
    with adquirir(tmp_path):
        assert (tmp_path / "lock").read_text() == str(os.getpid())


def test_un_lock_ilegible_es_huerfano(tmp_path: Path) -> None:
    (tmp_path / "lock").write_text("")
    with adquirir(tmp_path):
        pass
