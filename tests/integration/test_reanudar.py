import json
from pathlib import Path
from typing import Any

import pytest

from fabrica import arranque
from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.github_gh import GithubGh
from fabrica.aplicacion import casos_uso
from fabrica.dominio.modelos import PR, ResultadoEtapa
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from ..fakes.repos import git
from .conftest import Proyecto, crear_proyecto
from .test_run_us1 import ID, RAMA, RevisarNula, _builder

pytestmark = pytest.mark.integration

ETAPAS_CON_EFECTOS = ["preparar", "gate_base", "construir", "verificar", "gate", "publicar"]


class Corte(Exception):
    """Simula que el proceso murió: el trabajo queda como estaba al último guardado."""


class CortaDespues:
    """Corre la etapa real y corta antes de que el orquestador guarde su resultado."""

    def __init__(self, real: Any) -> None:
        self.real, self.nombre, self.cortada = real, real.nombre, False

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        r = self.real.ejecutar(ctx)
        if not self.cortada:
            self.cortada = True
            raise Corte(self.nombre)
        return r


class RemotoQueCorta(GithubGh):
    """Se corta entre el push y la apertura del PR (el efecto remoto sin guardar)."""

    cortado = False  # de clase: `run` crea un remoto nuevo en cada llamada

    def abrir_pr_borrador(self, rama: str, base: str, titulo: str, cuerpo: str) -> PR:
        if not RemotoQueCorta.cortado:
            RemotoQueCorta.cortado = True
            raise Corte("abrir_pr_borrador")
        return super().abrir_pr_borrador(rama, base, titulo, cuerpo)


@pytest.fixture(autouse=True)
def revisar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(arranque.ETAPAS, "revisar", RevisarNula)


def _prs(dobles: Dobles) -> list[dict[str, Any]]:
    prs: list[dict[str, Any]] = json.loads(dobles.estado_gh.read_text("utf-8"))["prs"]
    return prs


def _termina_igual(p: Proyecto, dobles: Dobles) -> None:
    assert casos_uso.run(p.raiz, "001", "US1", aprobar=True) == 0
    (pr,) = _prs(dobles)  # un solo PR, sin duplicados (FR-030)
    assert pr["headRefName"] == RAMA
    assert RAMA in git(p.repos.remoto, "branch")
    almacen = AlmacenJson(p.raiz / ".fabrica" / "estado")
    assert almacen.cargar(ID).etapa_actual == "revisar"  # type: ignore[union-attr]


@pytest.mark.parametrize("etapa", ETAPAS_CON_EFECTOS)
def test_un_corte_tras_cualquier_etapa_se_retoma_sin_duplicar_el_pr(
    etapa: str, tmp_path: Path, dobles: Dobles, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = crear_proyecto(tmp_path)
    _builder(dobles, p)
    monkeypatch.setitem(arranque.ETAPAS, etapa, lambda: CortaDespues(_real(etapa)))
    with pytest.raises(Corte):
        casos_uso.run(p.raiz, "001", "US1", aprobar=True)

    monkeypatch.setitem(arranque.ETAPAS, etapa, _real(etapa).__class__)
    _termina_igual(p, dobles)


def test_un_corte_entre_el_push_y_el_pr_se_retoma_sin_duplicar(
    tmp_path: Path, dobles: Dobles, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = crear_proyecto(tmp_path)
    _builder(dobles, p)
    monkeypatch.setattr(arranque, "remoto", lambda raiz: RemotoQueCorta(raiz))
    with pytest.raises(Corte):
        casos_uso.run(p.raiz, "001", "US1", aprobar=True)
    assert not dobles.estado_gh.exists() or _prs(dobles) == []
    assert RAMA in git(p.repos.remoto, "branch")  # el push sí llegó

    _termina_igual(p, dobles)


def _real(etapa: str) -> Any:
    from fabrica.etapas.construir import Construir
    from fabrica.etapas.gate import Gate
    from fabrica.etapas.gate_base import GateBase
    from fabrica.etapas.preparar import Preparar
    from fabrica.etapas.publicar import Publicar
    from fabrica.etapas.verificar import Verificar

    clases = {
        "preparar": Preparar,
        "gate_base": GateBase,
        "construir": Construir,
        "verificar": Verificar,
        "gate": Gate,
        "publicar": Publicar,
    }
    return clases[etapa]()
