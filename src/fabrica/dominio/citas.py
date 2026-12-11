"""Validación de las citas y del contraste de un informe de revisión (FR-021, FR-022)."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any

RESULTADOS = ("cumple", "no_cumple", "no_aplica")


def _normalizar(texto: str) -> str:
    return " ".join(texto.split())


def _problema_de_cita(h: Mapping[str, Any], leer: Callable[[str], str | None]) -> str | None:
    archivo, inicio, fin = h["archivo"], h["linea_inicio"], h["linea_fin"]
    contenido = leer(archivo)
    if contenido is None:
        return f"el archivo {archivo} no existe en el commit revisado"
    lineas = contenido.splitlines()
    if not 1 <= inicio <= fin <= len(lineas):
        return f"el rango {inicio}-{fin} no es válido en {archivo} ({len(lineas)} líneas)"
    cita = _normalizar(h["cita"])
    if not cita or cita not in _normalizar("\n".join(lineas[inicio - 1 : fin])):
        return f"la cita no aparece literal en {archivo}:{inicio}-{fin}"
    return None


def validar_citas(
    hallazgos: Sequence[Mapping[str, Any]], leer: Callable[[str], str | None]
) -> list[str]:
    """Un problema por cita no literal; `leer(archivo)` da el contenido en el SHA revisado."""
    res: list[str] = []
    for h in hallazgos:
        if problema := _problema_de_cita(h, leer):
            res.append(f"{h['id']}: {problema}")
    return res


def validar_contraste(
    contraste: Sequence[Mapping[str, Any]],
    requisitos: Sequence[str],
    abiertos: Collection[str],
) -> list[str]:
    """Una fila por requisito de la unidad; `no_cumple` cita un hallazgo abierto (IDs)."""
    res: list[str] = []
    vistos: set[str] = set()
    for fila in contraste:
        req, resultado = fila["requisito"], fila["resultado"]
        if req not in requisitos:
            res.append(f"{req}: no es un requisito de la unidad")
        elif req in vistos:
            res.append(f"{req}: tiene más de una fila en el contraste")
        vistos.add(req)
        if resultado not in RESULTADOS:
            res.append(f"{req}: resultado {resultado!r} no es cumple, no_cumple ni no_aplica")
        elif resultado == "no_cumple" and fila["evidencia"] not in abiertos:
            res.append(
                f"{req}: no_cumple debe referenciar un hallazgo abierto, no {fila['evidencia']!r}"
            )
    res.extend(f"{req}: falta su fila en el contraste" for req in requisitos if req not in vistos)
    return res
