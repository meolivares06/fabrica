"""Validación de los hallazgos de `revision.json` y decisión del veredicto (FR-023)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

SEVERIDADES = ("P1", "P2", "P3")
ESTADOS = ("abierto", "resuelto")
CLAVES = (
    "id",
    "severidad",
    "estado",
    "categoria",
    "archivo",
    "linea_inicio",
    "linea_fin",
    "cita",
    "descripcion",
    "esperado",
    "requiere_tdd",
)


def validar_informe(
    hallazgos: Sequence[Mapping[str, Any]], previos: Sequence[Mapping[str, Any]]
) -> list[str]:
    """Problemas del informe; `previos` son los hallazgos de rondas anteriores (no deben faltar)."""
    res: list[str] = []
    ids: set[str] = set()
    for h in hallazgos:
        id = h.get("id", "?")
        if faltan := [c for c in CLAVES if c not in h]:
            res.append(f"{id}: le faltan las claves {', '.join(faltan)}")
            continue
        if id in ids:
            res.append(f"{id}: el ID está repetido")
        ids.add(id)
        if h["severidad"] not in SEVERIDADES:
            res.append(f"{id}: severidad {h['severidad']!r} no es P1, P2 ni P3")
        if h["estado"] not in ESTADOS:
            res.append(f"{id}: estado {h['estado']!r} no es abierto ni resuelto")
    res.extend(
        f"{p['id']}: el hallazgo previo desapareció del informe"
        for p in previos
        if p["id"] not in ids
    )
    return res


def cambios_pendientes(hallazgos: Sequence[Mapping[str, Any]]) -> bool:
    """Hay cambios pendientes si queda algún P1 o P2 abierto; un P3 no bloquea."""
    return any(h["estado"] == "abierto" and h["severidad"] in ("P1", "P2") for h in hallazgos)
