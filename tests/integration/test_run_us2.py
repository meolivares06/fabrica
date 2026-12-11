import json
from pathlib import Path

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso

from ..conftest import Dobles
from ..fakes.repos import commit, git
from .conftest import TASKS, Proyecto, crear_proyecto
from .test_run_us1 import ID, TASKS_MD, RevisarNula

pytestmark = pytest.mark.integration

HECHAS = TASKS.replace("- [ ] T002 ", "- [X] T002 ").replace("- [ ] T003 ", "- [X] T003 ")
ROJO = "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n"
VERDE = {"app/saludo.py": "HOLA = 'hola'\n", TASKS_MD: HECHAS}
PREVIA = "tests/test_previa.py"


def _commit(mensaje: str, archivos: dict[str, str]) -> dict[str, object]:
    return {"mensaje": mensaje, "archivos": archivos}


# cada guion inválido y lo que el motivo tiene que citar
GUIONES = {
    "marcador": (
        [
            _commit(
                "test: saludo (T002 T003)\n\nTDD: rojo",
                {"tests/test_s.py": "@pytest.mark.skip\n" + ROJO, TASKS_MD: HECHAS},
            )
        ],
        ["tests/test_s.py:1", "pytest.mark.skip"],
    ),
    "vaciado": (
        [
            _commit("test: saludo (T002)\n\nTDD: rojo", {"tests/test_s.py": ROJO}),
            _commit("feat: saludo (T003)\n\nTDD: verde", {**VERDE, PREVIA: ""}),
        ],
        [PREVIA, "vaciado"],
    ),
    "verde sin rojo": (
        [_commit("feat: saludo (T002 T003)\n\nTDD: verde", VERDE)],
        ["rojo antes"],
    ),
    "rojo que ya pasa": (
        [
            _commit(
                "test: saludo (T002)\n\nTDD: rojo",
                {"tests/test_s.py": "def test_ok():\n    assert True\n"},
            ),
            _commit("feat: saludo (T003)\n\nTDD: verde", VERDE),
        ],
        ["el rojo no falla", "tests/test_s.py"],
    ),
}


@pytest.fixture(autouse=True)
def revisar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(arranque.ETAPAS, "revisar", RevisarNula)
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")


def _proyecto(tmp: Path) -> Proyecto:
    p = crear_proyecto(tmp)
    commit(p.raiz, {PREVIA: "def test_previa():\n    assert True\n"}, "test: una prueba previa")
    git(p.raiz, "push", "-q", "origin", p.repos.base)
    return p


@pytest.mark.parametrize("nombre", GUIONES)
def test_cada_guion_invalido_reintenta_con_el_motivo_y_al_tercero_bloquea(
    nombre: str, tmp_path: Path, dobles: Dobles
) -> None:
    commits, citas = GUIONES[nombre]
    p = _proyecto(tmp_path)
    informe = {
        "ruta": str(p.raiz / ".fabrica" / "estado" / ID / "ronda-0" / "informe.json"),
        "contenido": {"estado": "hecho", "tareas": ["T002", "T003"]},
    }
    guion = {"commits": commits, "informe": informe}
    dobles.guion_claude.write_text(json.dumps(guion), encoding="utf-8")

    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 2

    eventos = AlmacenJson(p.raiz / ".fabrica" / "estado").eventos(ID)
    verificaciones = [
        e.datos for e in eventos if e.tipo == "etapa_terminada" and e.datos["etapa"] == "verificar"
    ]
    assert [v["resultado"] for v in verificaciones] == ["reintentar"] * 3
    for v in verificaciones:
        assert v["volver_a"] == "construir"
        for cita in citas:
            assert cita in v["motivo"], (cita, v["motivo"])
    assert git(p.repos.remoto, "branch").count("fabrica/") == 0
