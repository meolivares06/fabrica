import shutil
import subprocess
from pathlib import Path

from fabrica.config import cargar

from .conftest import ETAPAS

RAIZ = Path(__file__).resolve().parents[2]


def test_el_ejemplo_de_angular_carga_con_el_mismo_validador(tmp_path: Path) -> None:
    shutil.copytree(RAIZ / "examples" / "angular" / ".fabrica", tmp_path / ".fabrica")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(".fabrica/estado/\n", encoding="utf-8")
    c = cargar(tmp_path, etapas=ETAPAS, entorno={})
    assert c.gate_comandos[0].nombre == "lint"
    assert "estandares/angular.md" in str(c.agentes["builder"].estandares[0]).replace("\\", "/")


def test_el_fabrica_propio_de_python_carga_con_el_mismo_validador() -> None:
    c = cargar(RAIZ, etapas=ETAPAS, entorno={})
    assert [g.nombre for g in c.gate_comandos] == ["ruff", "mypy", "pytest"]
    assert c.pruebas.globs == ("tests/**/test_*.py",)
