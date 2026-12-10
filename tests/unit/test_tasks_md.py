from pathlib import Path

import pytest

from fabrica.dominio.tasks_md import SpecInvalida, TasksMdInvalido, leer, resolver_spec, unidad

EJEMPLO = Path(__file__).parent.parent / "fakes" / "tasks_ejemplo.md"


def _copiar_a_spec(tmp_path: Path, texto: str, carpeta: str = "001-pedidos") -> Path:
    destino = tmp_path / "specs" / carpeta / "tasks.md"
    destino.parent.mkdir(parents=True)
    destino.write_text(texto, encoding="utf-8")
    return destino


@pytest.fixture
def tasks(tmp_path: Path) -> Path:
    return _copiar_a_spec(tmp_path, EJEMPLO.read_text(encoding="utf-8"))


def test_unidades_por_fase(tasks: Path) -> None:
    us = leer(tasks)
    assert [(u.id, u.fase) for u in us] == [
        ("setup", 1),
        ("foundational", 2),
        ("US1", 3),
        ("US2", 4),
        ("polish", 5),
    ]
    assert all(u.spec == "001" for u in us)
    assert us[2].titulo == "User Story 1 - Listar pedidos (Priority: P1) 🎯 MVP"


def test_tareas_con_su_estado_y_marcas(tasks: Path) -> None:
    setup, foundational, us1, us2, _ = leer(tasks)
    assert [(t.id, t.hecha, t.paralela) for t in setup.tareas] == [
        ("T001", True, False),
        ("T002", False, True),
    ]
    assert foundational.tareas[0].hecha  # [x] minúscula
    t4, t5 = us1.tareas
    assert (t4.id, t4.paralela, t4.historia) == ("T004", True, "US1")
    assert (t5.id, t5.paralela, t5.historia) == ("T005", False, "US1")
    assert t5.descripcion.startswith("Implementar el listado")
    assert (
        t5.linea
        == EJEMPLO.read_text(encoding="utf-8")
        .splitlines()
        .index(
            "- [ ] T005 [US1] Implementar el listado en src/app/pedidos/lista.component.ts (FR-001, SC-002)"
        )
        + 1
    )
    assert us2.tareas[0].hecha and not us2.pendientes


def test_unidad_sin_distinguir_mayusculas(tasks: Path) -> None:
    assert unidad(tasks, "us1").id == "US1"
    assert unidad(tasks, "SETUP").id == "setup"


def test_unidad_inexistente(tasks: Path) -> None:
    with pytest.raises(LookupError):
        unidad(tasks, "US9")


@pytest.mark.parametrize(
    ("linea_mala", "motivo"),
    [
        ("- [ ] Crear algo sin ID", "mal formada"),
        ("- [?] T008 Marca desconocida", "mal formada"),
        ("- [ ] T001 ID repetido", "repetido"),
    ],
)
def test_error_con_numero_de_linea(tmp_path: Path, linea_mala: str, motivo: str) -> None:
    texto = EJEMPLO.read_text(encoding="utf-8").replace(
        "- [ ] T007 [P] Actualizar README.md", linea_mala
    )
    destino = _copiar_a_spec(tmp_path, texto)
    numero = texto.splitlines().index(linea_mala) + 1
    with pytest.raises(TasksMdInvalido) as e:
        leer(destino)
    assert e.value.linea == numero
    assert motivo in str(e.value)


def test_tarea_fuera_de_una_fase(tmp_path: Path) -> None:
    destino = _copiar_a_spec(tmp_path, "# Tasks\n\n- [ ] T001 Suelta\n")
    with pytest.raises(TasksMdInvalido) as e:
        leer(destino)
    assert e.value.linea == 3


def test_resolver_spec_por_numero_o_nombre(tmp_path: Path) -> None:
    (tmp_path / "specs" / "001-pedidos").mkdir(parents=True)
    (tmp_path / "specs" / "002-otra").mkdir()
    assert resolver_spec(tmp_path, "001") == tmp_path / "specs" / "001-pedidos"
    assert resolver_spec(tmp_path, "001-pedidos") == tmp_path / "specs" / "001-pedidos"


def test_resolver_spec_sin_coincidencias(tmp_path: Path) -> None:
    (tmp_path / "specs" / "001-pedidos").mkdir(parents=True)
    with pytest.raises(SpecInvalida, match="003"):
        resolver_spec(tmp_path, "003")


def test_resolver_spec_ambigua(tmp_path: Path) -> None:
    (tmp_path / "specs" / "001-pedidos").mkdir(parents=True)
    (tmp_path / "specs" / "001-otra").mkdir()
    with pytest.raises(SpecInvalida, match="varias"):
        resolver_spec(tmp_path, "001")


def test_ignora_las_notas_con_marca_entre_corchetes(tmp_path: Path) -> None:
    # La plantilla de Spec Kit trae «- [P] tasks = different files» en sus notas.
    texto = EJEMPLO.read_text(encoding="utf-8") + "\n## Notes\n\n- [P] tasks = different files\n"
    assert [u.id for u in leer(_copiar_a_spec(tmp_path, texto))][-1] == "polish"


def test_lee_el_tasks_md_real_de_001_nucleo() -> None:
    real = Path(__file__).parents[2] / "specs" / "001-nucleo" / "tasks.md"
    ids = [u.id for u in leer(real)]
    assert ids[:3] == ["setup", "foundational", "US1"] and ids[-1] == "polish"
