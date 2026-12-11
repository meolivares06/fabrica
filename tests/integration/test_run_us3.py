import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.aplicacion import casos_uso

from ..conftest import Dobles
from .conftest import PIPELINE, TASKS, crear_proyecto
from .revision import comentarios, hallazgo, revision
from .test_run_us1 import ID, TASKS_MD

pytestmark = pytest.mark.integration

HECHAS = TASKS.replace("- [ ] T002 ", "- [X] T002 ").replace("- [ ] T003 ", "- [X] T003 ")
ROJO = "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n"


def _commit(mensaje: str, archivos: dict[str, str]) -> dict[str, Any]:
    return {"mensaje": mensaje, "archivos": archivos}


def test_un_p1_se_corrige_en_una_ronda_incremental_y_el_pr_queda_listo(
    tmp_path: Path, dobles: Dobles
) -> None:
    p = crear_proyecto(tmp_path, pipeline=[*PIPELINE, "corregir", "listo"])
    estado = p.raiz / ".fabrica" / "estado" / ID

    def informe(ronda: int, contenido: dict[str, Any]) -> dict[str, Any]:
        return {"ruta": str(estado / f"ronda-{ronda}" / "informe.json"), "contenido": contenido}

    def revisor(ronda: int, contenido: dict[str, Any]) -> dict[str, Any]:
        return {
            "informe": {
                "ruta": str(estado / f"ronda-{ronda}" / "revision.json"),
                "contenido": contenido,
            }
        }

    p1 = hallazgo("G-1", "P1", archivo="app/saludo.py", cita="HOLA = 'hola'", requiere_tdd=True)
    hecho = {"estado": "hecho", "tareas": ["T002", "T003"]}
    guiones = [
        {  # 1. builder
            "commits": [
                _commit(
                    "test: saludo (T002)\n\nTDD: rojo",
                    {
                        "tests/test_saludo.py": ROJO,
                        TASKS_MD: HECHAS.replace("- [X] T003 ", "- [ ] T003 "),
                    },
                ),
                _commit(
                    "feat: saludo (T003)\n\nTDD: verde",
                    {"app/saludo.py": "HOLA = 'hola'\n", TASKS_MD: HECHAS},
                ),
            ],
            "informe": informe(0, hecho),
        },
        revisor(0, revision([p1], "no_cumple")),  # 2. revisor, ronda 0
        {  # 3. corrección del builder, con ciclo rojo → verde
            "commits": [
                _commit(
                    "test: despedida\n\nTDD: rojo",
                    {
                        "tests/test_despedida.py": "def test_adios():\n    from app.saludo import ADIOS\n    assert ADIOS\n"
                    },
                ),
                _commit(
                    "fix: despedida\n\nTDD: verde",
                    {"app/saludo.py": "HOLA = 'hola'\nADIOS = 'chao'\n"},
                ),
            ],
            "informe": informe(0, {"estado": "hecho"}),
        },
        revisor(1, revision([{**p1, "estado": "resuelto"}])),  # 4. revisor, ronda incremental
    ]
    dobles.guion_claude.write_text(json.dumps(guiones), encoding="utf-8")

    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0

    almacen = AlmacenJson(p.raiz / ".fabrica" / "estado")
    eventos = list(almacen.eventos(ID))
    terminadas = [e.datos["etapa"] for e in eventos if e.tipo == "etapa_terminada"]
    assert terminadas[-8:] == [
        "revisar",
        "corregir",
        "verificar",
        "gate",
        "publicar",
        "revisar",
        "corregir",
        "listo",
    ]
    assert [(e.tipo, e.datos["id"]) for e in eventos if e.tipo.startswith("hallazgo_")] == [
        ("hallazgo_registrado", "G-1"),
        ("hallazgo_resuelto", "G-1"),
    ]
    assert [e.tipo for e in eventos].count("pr_listo") == 1

    cuerpos = comentarios(dobles)
    assert [f"ronda={r} -->" in c for r, c in enumerate(cuerpos)] == [True, True]  # uno por ronda
    pr = json.loads(dobles.estado_gh.read_text("utf-8"))["prs"][0]
    assert pr["isDraft"] is False
