"""Humo de los dobles: que se encuentren en el PATH y cumplan su guion."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ..conftest import Dobles
from ..fakes.repos import crear_repos, git

pytestmark = pytest.mark.integration


def _correr(nombre: str, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    exe = shutil.which(nombre)
    assert exe is not None
    return subprocess.run([exe, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def test_claude_falso_sigue_el_guion(dobles: Dobles, tmp_path: Path) -> None:
    repo = crear_repos(tmp_path).local
    guion = {
        "commits": [{"mensaje": "feat: a\n\nTDD: verde", "archivos": {"a.py": "a = 1\n"}}],
        "informe": {"ruta": "ronda-0/informe.json", "contenido": {"estado": "hecho"}},
        "registro": str(tmp_path / "registro.json"),
        "consumo": {"tokens_entrada": 7, "tokens_salida": 3, "costo_usd": 0.25},
        "sesion": "s-1",
    }
    dobles.guion_claude.write_text(json.dumps(guion), encoding="utf-8")
    r = _correr("claude", "-p", "--model", "m", cwd=repo)
    assert r.returncode == 0, r.stderr
    resultado = json.loads(r.stdout.splitlines()[-1])
    assert (resultado["type"], resultado["session_id"]) == ("result", "s-1")
    assert resultado["usage"]["input_tokens"] == 7
    assert git(repo, "log", "-1", "--format=%s") == "feat: a"
    assert json.loads((repo / "ronda-0/informe.json").read_text("utf-8")) == {"estado": "hecho"}
    assert json.loads((tmp_path / "registro.json").read_text("utf-8"))["argv"] == [
        "-p",
        "--model",
        "m",
    ]


def test_claude_falso_con_error(dobles: Dobles, tmp_path: Path) -> None:
    dobles.guion_claude.write_text(json.dumps({"error": "se cortó"}), encoding="utf-8")
    r = _correr("claude", "-p", cwd=tmp_path)
    assert r.returncode == 1
    assert json.loads(r.stdout.splitlines()[-1])["is_error"] is True
