import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.adaptadores.github_gh import GithubGh
from fabrica.dominio.modelos import PR
from fabrica.puertos import ErrorRemoto

from ..conftest import Dobles
from .contrato_remoto import ContratoRemoto

pytestmark = pytest.mark.integration


class HostGhFalso:
    def __init__(self, estado: Path) -> None:
        self.estado = estado

    def _leer(self) -> dict[str, Any]:
        datos: dict[str, Any] = json.loads(self.estado.read_text(encoding="utf-8"))
        return datos

    def comentarios(self, pr: PR) -> list[str]:
        return [c["body"] for c in self._leer()["comentarios"].get(str(pr.numero), [])]

    def es_borrador(self, pr: PR) -> bool:
        return bool(next(p for p in self._leer()["prs"] if p["number"] == pr.numero)["isDraft"])

    def fijar_estado(self, pr: PR, estado: str) -> None:
        datos = self._leer()
        for p in datos["prs"]:
            if p["number"] == pr.numero:
                p["state"] = {"mergeado": "MERGED", "cerrado": "CLOSED"}[estado]
        self.estado.write_text(json.dumps(datos), encoding="utf-8")


@pytest.fixture
def remoto(dobles: Dobles, tmp_path: Path) -> GithubGh:
    return GithubGh(tmp_path)


@pytest.fixture
def host(dobles: Dobles) -> HostGhFalso:
    return HostGhFalso(dobles.estado_gh)


class TestGithubGh(ContratoRemoto):
    pass


def test_un_fallo_de_gh_se_informa_como_error_remoto(remoto: GithubGh) -> None:
    with pytest.raises(ErrorRemoto, match="gh pr view"):
        remoto.estado_pr(PR(99, "https://x/pull/99"))


def test_sin_gh_instalado_es_error_remoto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ErrorRemoto):
        GithubGh(tmp_path).buscar_pr("fabrica/001-US1-b1")
