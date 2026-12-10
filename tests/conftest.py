import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from .fakes import claude_falso, gh_falso
from .fakes.lanzador import instalar


@dataclass(frozen=True)
class Dobles:
    carpeta: Path
    guion_claude: Path
    estado_gh: Path


@pytest.fixture
def dobles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Dobles:
    """Pone los dobles de `claude` y `gh` primeros en el PATH, con su guion y su estado."""
    carpeta = tmp_path / "bin"
    instalar(carpeta, "claude", claude_falso.__file__)
    instalar(carpeta, "gh", gh_falso.__file__)
    d = Dobles(carpeta, tmp_path / "guion_claude.json", tmp_path / "estado_gh.json")
    monkeypatch.setenv("PATH", f"{carpeta}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FABRICA_GUION_CLAUDE", str(d.guion_claude))
    monkeypatch.setenv("FABRICA_ESTADO_GH", str(d.estado_gh))
    return d
