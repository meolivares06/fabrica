from pathlib import Path

import pytest

from fabrica.config import ConfiguracionInvalida, cargar
from fabrica.dominio.modelos import Comando

from .conftest import ETAPAS, TOML_ANGULAR, crear_proyecto


def _cargar(raiz: Path, entorno: dict[str, str] | None = None):  # type: ignore[no-untyped-def]
    return cargar(raiz, etapas=ETAPAS, entorno=entorno or {})


def test_carga_el_ejemplo_de_angular(proyecto: Path) -> None:
    c = _cargar(proyecto)
    assert c.rama_base == "main"
    assert c.pipeline[0] == "preparar" and c.pipeline[-1] == "listo"
    assert c.gate_comandos[0] == Comando("lint", "npm run lint", 300)
    assert c.preparacion.depende_de == ("package.json", "package-lock.json")
    assert len(c.pruebas.marcadores_debilitamiento) == 4
    assert c.pruebas.puntuales[1].cmd == "npx playwright test {archivos}"
    assert c.modelos.builder == "claude-sonnet-5-5"
    assert c.agentes["builder"].prompt == proyecto / ".fabrica" / "prompts/builder.md"
    assert c.topes.intentos_construccion == 3 and c.topes.rondas_correccion == 2
    assert c.puerto_tablero == 8765


def _sin(toml: str, linea: str) -> str:
    assert linea in toml
    return toml.replace(linea, "")


CASOS_INVALIDOS = [
    ("campo desconocido arriba", TOML_ANGULAR + "\ninventado = 1\n", "inventado"),
    (
        "campo desconocido en tabla",
        TOML_ANGULAR.replace("[topes]", "[topes]\notro = 1"),
        "topes.otro",
    ),
    ("sin rama_base", _sin(TOML_ANGULAR, 'rama_base = "main"'), "rama_base"),
    ("rama_base vacia", TOML_ANGULAR.replace('rama_base = "main"', 'rama_base = ""'), "rama_base"),
    (
        "gate vacio",
        TOML_ANGULAR.replace(
            TOML_ANGULAR[TOML_ANGULAR.index("[gate]") : TOML_ANGULAR.index("[pruebas]")],
            "[gate]\ncomandos = []\n\n",
        ),
        "gate.comandos",
    ),
    (
        "sin globs",
        _sin(TOML_ANGULAR, 'globs = ["src/**/*.spec.ts", "e2e/**/*.spec.ts"]'),
        "pruebas.globs",
    ),
    (
        "sin marcadores",
        TOML_ANGULAR.replace("marcadores_debilitamiento = [", "otros = ["),
        "pruebas",
    ),
    (
        "marcador que no compila",
        TOML_ANGULAR.replace(r"'\btest\.fixme\s*\('", "'(sin cerrar'"),
        "pruebas.marcadores_debilitamiento",
    ),
    ("sin puntuales", TOML_ANGULAR.replace("puntuales = [", "otros = ["), "pruebas"),
    (
        "puntual sin {archivos}",
        TOML_ANGULAR.replace("npx playwright test {archivos}", "npx playwright test"),
        "pruebas.puntuales",
    ),
    ("timeout cero", TOML_ANGULAR.replace("timeout_s = 300 }", "timeout_s = 0 }", 1), "timeout_s"),
    (
        "tope menor que uno",
        TOML_ANGULAR.replace("intentos_construccion = 3", "intentos_construccion = 0"),
        "topes.intentos_construccion",
    ),
    (
        "puerto fuera de rango",
        TOML_ANGULAR.replace("puerto = 8765", "puerto = 80"),
        "tablero.puerto",
    ),
    (
        "sin modelo del builder",
        _sin(TOML_ANGULAR, 'builder = "claude-sonnet-5-5"'),
        "modelos.builder",
    ),
    (
        "prompt inexistente",
        TOML_ANGULAR.replace("prompts/revisor.md", "prompts/no-existe.md"),
        "agentes.revisor.prompt",
    ),
    ("toml mal formado", TOML_ANGULAR + "\n[[[\n", "fabrica.toml"),
]


@pytest.mark.parametrize(
    ("caso", "toml", "campo"), CASOS_INVALIDOS, ids=[c[0] for c in CASOS_INVALIDOS]
)
def test_rechaza_configuraciones_invalidas_nombrando_el_campo(
    tmp_path: Path, caso: str, toml: str, campo: str
) -> None:
    raiz = crear_proyecto(tmp_path, toml)
    with pytest.raises(ConfiguracionInvalida) as e:
        _cargar(raiz)
    assert campo in e.value.campo


def test_sin_archivo_de_configuracion(tmp_path: Path) -> None:
    with pytest.raises(ConfiguracionInvalida) as e:
        _cargar(tmp_path)
    assert "fabrica.toml" in e.value.campo


def test_valores_por_defecto(tmp_path: Path) -> None:
    toml = TOML_ANGULAR
    toml = toml.replace(toml[toml.index("[topes]") :], "")
    c = _cargar(crear_proyecto(tmp_path, toml))
    assert (c.topes.intentos_construccion, c.topes.rondas_correccion) == (3, 2)
    assert c.puerto_tablero == 8765


def test_tasks_md_siempre_es_exento(proyecto: Path) -> None:
    assert "**/tasks.md" in _cargar(proyecto).tdd_exentas


def test_las_variables_de_entorno_mandan(proyecto: Path) -> None:
    c = _cargar(
        proyecto,
        {
            "FABRICA_BUILDER_MODEL": "claude-opus-5-5",
            "FABRICA_REVIEWER_MODEL": "claude-sonnet-5-5",
            "FABRICA_PLANNER_MODEL": "claude-sonnet-5-5",
            "FABRICA_BOARD_PORT": "9000",
        },
    )
    assert c.modelos.builder == "claude-opus-5-5"
    assert c.modelos.revisor == "claude-sonnet-5-5"
    assert c.modelos.planificador == "claude-sonnet-5-5"
    assert c.puerto_tablero == 9000


def test_el_entorno_completa_un_modelo_faltante(tmp_path: Path) -> None:
    raiz = crear_proyecto(tmp_path, _sin(TOML_ANGULAR, 'builder = "claude-sonnet-5-5"'))
    assert _cargar(raiz, {"FABRICA_BUILDER_MODEL": "claude-sonnet-5-5"}).modelos.builder


def test_puerto_del_entorno_invalido(proyecto: Path) -> None:
    with pytest.raises(ConfiguracionInvalida) as e:
        _cargar(proyecto, {"FABRICA_BOARD_PORT": "abc"})
    assert "FABRICA_BOARD_PORT" in e.value.campo
