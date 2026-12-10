from pathlib import Path

from fabrica.dominio.tasks_md import requisitos, unidad

EJEMPLO = Path(__file__).parent.parent / "fakes" / "tasks_ejemplo.md"

SPEC = """# Feature Specification: Pedidos

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Listar pedidos (Priority: P1)

Lista los pedidos (FR-002) ordenados por fecha; ver FR-006a y SC-001. Repite FR-002.

**Acceptance Scenarios**:

1. **Given** pedidos, **When** abre la lista, **Then** ve el orden de FR-002.

---

### User Story 2 - Filtrar pedidos (Priority: P2)

Filtra por estado (FR-009).

### Edge Cases

- Lista vacía (FR-010).

## Requirements *(mandatory)*

- **FR-001**: ...
"""


def _armar(tmp_path: Path) -> tuple[Path, Path]:
    carpeta = tmp_path / "specs" / "001-pedidos"
    carpeta.mkdir(parents=True)
    (carpeta / "tasks.md").write_text(EJEMPLO.read_text(encoding="utf-8"), encoding="utf-8")
    (carpeta / "spec.md").write_text(SPEC, encoding="utf-8")
    return carpeta / "spec.md", carpeta / "tasks.md"


def test_requisitos_de_la_historia_y_sus_tareas_sin_duplicados_y_en_orden(tmp_path: Path) -> None:
    spec, tasks = _armar(tmp_path)
    # Sección de la historia primero (FR-002, FR-006a, SC-001), después las tareas (FR-001, SC-002).
    assert requisitos(spec, unidad(tasks, "US1")) == (
        "FR-002",
        "FR-006a",
        "SC-001",
        "FR-001",
        "SC-002",
    )


def test_no_toma_requisitos_de_otras_historias(tmp_path: Path) -> None:
    spec, tasks = _armar(tmp_path)
    assert "FR-009" not in requisitos(spec, unidad(tasks, "US1"))
    assert requisitos(spec, unidad(tasks, "US2")) == ("FR-009",)


def test_fase_sin_historia_solo_usa_sus_tareas(tmp_path: Path) -> None:
    spec, tasks = _armar(tmp_path)
    assert requisitos(spec, unidad(tasks, "setup")) == ()
