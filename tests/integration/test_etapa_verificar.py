import pytest

from fabrica.dominio.modelos import Ok, Reintentar
from fabrica.etapas.verificar import Verificar
from fabrica.puertos import ContextoTrabajo

from ..fakes.repos import commit
from .conftest import TASKS, Proyecto, contexto, wt

pytestmark = pytest.mark.integration

TASKS_MD = "specs/001-demo/tasks.md"


def marcadas(*ids: str) -> str:
    texto = TASKS
    for id in ids:
        texto = texto.replace(f"- [ ] {id} ", f"- [X] {id} ")
    return texto


def _bloque_completo(ctx: ContextoTrabajo) -> None:
    commit(
        wt(ctx),
        {
            "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n",
            TASKS_MD: marcadas("T002"),
        },
        "test: saludo (T002)\n\nTDD: rojo",
    )
    commit(
        wt(ctx),
        {"app/saludo.py": "HOLA = 'hola'\n", TASKS_MD: marcadas("T002", "T003")},
        "feat: saludo (T003)\n\nTDD: verde",
    )


def _rechazo(ctx: ContextoTrabajo) -> str:
    r = Verificar().ejecutar(ctx)
    assert isinstance(r, Reintentar), r
    assert r.volver_a == "construir"
    return r.motivo


def test_acepta_un_bloque_con_evidencia(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    _bloque_completo(ctx)
    assert isinstance(Verificar().ejecutar(ctx), Ok)


def test_rechaza_un_worktree_sucio(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    _bloque_completo(ctx)
    (wt(ctx) / "olvidado.py").write_text("x = 1\n", encoding="utf-8")
    assert "olvidado.py" in _rechazo(ctx)


def test_rechaza_si_no_hay_commits_nuevos(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    assert "commits nuevos" in _rechazo(ctx)


def test_rechaza_una_tarea_marcada_sin_cambios_que_la_respalden(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    commit(
        wt(ctx),
        {
            "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n",
            TASKS_MD: marcadas("T002"),
        },
        "test: saludo (T002)\n\nTDD: rojo",
    )
    commit(wt(ctx), {TASKS_MD: marcadas("T002", "T003")}, "docs: marcar T003")
    motivo = _rechazo(ctx)
    assert "T003" in motivo and "T002" not in motivo


def test_rechaza_una_casilla_marcada_fuera_del_bloque(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    _bloque_completo(ctx)
    commit(
        wt(ctx),
        {"app/despedida.py": "CHAU = 1\n", TASKS_MD: marcadas("T002", "T003", "T004")},
        "feat: despedida (T004)",
    )
    assert "T004" in _rechazo(ctx)


def test_rechaza_una_tarea_del_bloque_sin_marcar(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    commit(
        wt(ctx),
        {
            "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA\n",
            TASKS_MD: marcadas("T002"),
        },
        "test: saludo (T002)\n\nTDD: rojo",
    )
    motivo = _rechazo(ctx)
    assert "T003" in motivo and "sin marcar" in motivo


def test_junta_todos_los_problemas_en_un_diagnostico(proyecto: Proyecto) -> None:
    ctx = contexto(proyecto, "verificar")
    commit(wt(ctx), {TASKS_MD: marcadas("T002", "T004")}, "docs: marcar")
    (wt(ctx) / "suelto.txt").write_text("x", encoding="utf-8")
    motivo = _rechazo(ctx)
    for esperado in ("suelto.txt", "T002", "T003", "T004"):
        assert esperado in motivo
