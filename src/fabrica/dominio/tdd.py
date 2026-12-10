"""Clasificación de commits y reglas del ciclo rojo → verde → refactor (FR-010a, research R-6)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from fabrica.dominio.globs import coincide

Tipo = Literal["rojo", "verde", "refactor", "exento"]
_TIPOS = ("rojo", "verde", "refactor")


@dataclass(frozen=True)
class CommitClasificado:
    sha: str
    tipo: Tipo | None  # None: sin trailer `TDD:` válido
    pruebas: tuple[str, ...]
    produccion: tuple[str, ...]
    exentos: tuple[str, ...]


def clasificar(
    sha: str,
    archivos: Sequence[str],
    trailer: str | None,
    pruebas: Sequence[str],
    exentas: Sequence[str],
) -> CommitClasificado:
    exentos = tuple(a for a in archivos if coincide(a, exentas))
    resto = [a for a in archivos if a not in exentos]
    de_prueba = tuple(a for a in resto if coincide(a, pruebas))
    produccion = tuple(a for a in resto if a not in de_prueba)
    valor = (trailer or "").strip().lower()
    tipo: Tipo | None = "exento" if not resto else valor if valor in _TIPOS else None  # type: ignore[assignment]
    return CommitClasificado(sha, tipo, de_prueba, produccion, exentos)


def validar(commits: Sequence[CommitClasificado]) -> list[str]:
    """Un motivo por commit que rompe el ciclo, citando el commit."""
    motivos: list[str] = []
    hubo_rojo = hubo_verde = False
    for c in commits:
        cita = c.sha[:12]
        if c.tipo == "exento":
            continue
        if c.tipo is None:
            motivos.append(f"{cita}: toca archivos sin un trailer `TDD: rojo|verde|refactor`")
        elif c.tipo == "rojo":
            if c.produccion:
                motivos.append(f"{cita}: un commit rojo no puede tocar producción: {c.produccion}")
            hubo_rojo = True
        else:
            if c.pruebas:
                motivos.append(f"{cita}: un commit {c.tipo} no puede tocar pruebas: {c.pruebas}")
            if c.tipo == "refactor" and not hubo_verde:
                motivos.append(f"{cita}: un refactor necesita un verde antes")
            hubo_verde = hubo_verde or c.tipo == "verde"
        if c.produccion and not hubo_rojo:
            motivos.append(f"{cita}: toca producción sin un rojo antes")
    return motivos
