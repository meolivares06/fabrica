import subprocess
from pathlib import Path

import pytest

ETAPAS = frozenset(
    {
        "preparar",
        "gate_base",
        "construir",
        "verificar",
        "gate",
        "publicar",
        "revisar",
        "corregir",
        "listo",
    }
)

TOML_ANGULAR = r"""
rama_base = "main"

pipeline = ["preparar", "gate_base", "construir", "verificar", "gate",
            "publicar", "revisar", "corregir", "listo"]

[preparacion]
depende_de = ["package.json", "package-lock.json"]
comandos = [
  { nombre = "dependencias", cmd = "npm ci", timeout_s = 600 },
  { nombre = "navegador", cmd = "npx playwright install chromium", timeout_s = 600 },
]

[gate]
comandos = [
  { nombre = "lint", cmd = "npm run lint", timeout_s = 300 },
  { nombre = "unitarias", cmd = "npm run test:ci", timeout_s = 600 },
  { nombre = "e2e", cmd = "npm run e2e", timeout_s = 900 },
]

[pruebas]
globs = ["src/**/*.spec.ts", "e2e/**/*.spec.ts"]
marcadores_debilitamiento = [
  '\bx(it|describe)\s*\(', '\bf(it|describe)\s*\(',
  '\.(skip|only)\s*\(', '\btest\.fixme\s*\(',
]
puntuales = [
  { glob = "src/**/*.spec.ts", cmd = "npx ng test --watch=false --include {archivos}", timeout_s = 300 },
  { glob = "e2e/**/*.spec.ts", cmd = "npx playwright test {archivos}", timeout_s = 600 },
]

[tdd]
exentas = ["**/*.scss", "**/*.css", "**/*.md", "*.json", "angular.json", "src/assets/**"]

[modelos]
planificador = "claude-opus-5-5"
builder = "claude-sonnet-5-5"
revisor = "claude-opus-5-5"

[agentes.builder]
prompt = "prompts/builder.md"
estandares = ["estandares/angular.md"]

[agentes.revisor]
prompt = "prompts/revisor.md"
estandares = ["estandares/angular.md"]

[topes]
intentos_construccion = 3
rondas_correccion = 2

[tablero]
puerto = 8765
"""


def crear_proyecto(raiz: Path, toml: str, ignorar_estado: bool = True) -> Path:
    """Proyecto git con `.fabrica/fabrica.toml` y los archivos que el toml referencia."""
    subprocess.run(["git", "init", "-q", str(raiz)], check=True)
    if ignorar_estado:
        (raiz / ".gitignore").write_text(".fabrica/estado/\n", encoding="utf-8")
    fabrica = raiz / ".fabrica"
    for rel in ("prompts/builder.md", "prompts/revisor.md", "estandares/angular.md"):
        (fabrica / rel).parent.mkdir(parents=True, exist_ok=True)
        (fabrica / rel).write_text("x\n", encoding="utf-8")
    (fabrica / "fabrica.toml").write_text(toml, encoding="utf-8")
    return raiz


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    return crear_proyecto(tmp_path, TOML_ANGULAR)
