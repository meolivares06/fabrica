"""Batería de contrato de `RepositorioRemoto` (contracts/puertos.md, research.md R-9).

Una implementación nueva hereda `ContratoRemoto` y define los fixtures `remoto` y `host`
(un objeto `Host` que mira y cambia el estado del host simulado).
"""

from typing import Protocol

from fabrica.dominio.modelos import PR
from fabrica.puertos import RepositorioRemoto

MARCADOR = "<!-- fabrica:trabajo=001-US1-b1 ronda=0 -->"


class Host(Protocol):
    def comentarios(self, pr: PR) -> list[str]: ...
    def es_borrador(self, pr: PR) -> bool: ...
    def fijar_estado(self, pr: PR, estado: str) -> None: ...  # "mergeado" | "cerrado"


def _abrir(remoto: RepositorioRemoto) -> PR:
    return remoto.abrir_pr_borrador("fabrica/001-US1-b1", "main", "001 US1", "- T001 algo")


class ContratoRemoto:
    def test_abrir_dos_veces_sobre_la_misma_rama_devuelve_el_mismo_pr(
        self, remoto: RepositorioRemoto, host: Host
    ) -> None:
        assert remoto.buscar_pr("fabrica/001-US1-b1") is None
        pr = _abrir(remoto)
        assert _abrir(remoto) == pr
        assert remoto.buscar_pr("fabrica/001-US1-b1") == pr
        assert remoto.buscar_pr("fabrica/001-US2-b1") is None
        assert host.es_borrador(pr)

    def test_comentar_dos_veces_con_el_mismo_marcador_deja_un_comentario(
        self, remoto: RepositorioRemoto, host: Host
    ) -> None:
        pr = _abrir(remoto)
        remoto.comentar(pr, "hallazgos de la ronda 0", MARCADOR)
        remoto.comentar(pr, "hallazgos de la ronda 0", MARCADOR)
        remoto.comentar(pr, "ronda 1", MARCADOR.replace("ronda=0", "ronda=1"))
        comentarios = host.comentarios(pr)
        assert len(comentarios) == 2
        assert MARCADOR in comentarios[0] and "hallazgos de la ronda 0" in comentarios[0]

    def test_marcar_listo_es_idempotente(self, remoto: RepositorioRemoto, host: Host) -> None:
        pr = _abrir(remoto)
        remoto.marcar_listo(pr)
        remoto.marcar_listo(pr)
        assert not host.es_borrador(pr)

    def test_estado_pr(self, remoto: RepositorioRemoto, host: Host) -> None:
        pr = _abrir(remoto)
        assert remoto.estado_pr(pr) == "abierto"
        host.fijar_estado(pr, "mergeado")
        assert remoto.estado_pr(pr) == "mergeado"
        host.fijar_estado(pr, "cerrado")
        assert remoto.estado_pr(pr) == "cerrado"
