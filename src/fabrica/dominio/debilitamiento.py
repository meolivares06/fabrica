"""Pruebas debilitadas en un diff: marcadores agregados y archivos de prueba borrados o vaciados."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from fabrica.dominio.globs import coincide

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class Hallazgo:
    archivo: str
    linea: int  # 0 si el hallazgo es del archivo entero
    marcador: str

    def __str__(self) -> str:
        return (
            f"{self.archivo}:{self.linea}: {self.marcador}"
            if self.linea
            else (f"{self.archivo}: {self.marcador}")
        )


def detectar(diff: str, globs: Sequence[str], marcadores: Sequence[str]) -> list[Hallazgo]:
    """`diff` de `git diff -U0`: un hallazgo por marcador agregado en un archivo de prueba."""
    patrones = [re.compile(m) for m in marcadores]
    res: list[Hallazgo] = []
    cabecera, viejo, archivo, linea = False, "", None, 0
    for texto in diff.splitlines():
        if texto.startswith("diff --git "):
            cabecera, archivo = True, None
        elif cabecera and texto.startswith("--- "):
            viejo = texto[6:]
        elif cabecera and texto.startswith("+++ "):
            if texto == "+++ /dev/null":
                if coincide(viejo, globs):
                    res.append(Hallazgo(viejo, 0, "archivo de prueba borrado"))
            elif coincide(texto[6:], globs):
                archivo = texto[6:]
        elif m := _HUNK.match(texto):
            cabecera, linea = False, int(m[1])
            if archivo and m[1] == "0" and m[2] == "0":
                res.append(Hallazgo(archivo, 0, "archivo de prueba vaciado"))
        elif archivo and not cabecera and texto.startswith("+"):
            for p in patrones:
                if hallado := p.search(texto[1:]):
                    res.append(Hallazgo(archivo, linea, hallado.group(0)))
                    break
            linea += 1
    return res
