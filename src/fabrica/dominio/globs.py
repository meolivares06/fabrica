"""Globs de `.fabrica/` sobre rutas con `/`: `**/` admite cero carpetas, `*` no cruza `/`."""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import cache


@cache
def _regex(glob: str) -> re.Pattern[str]:
    out, i = "", 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif glob.startswith("**", i):
            out, i = out + ".*", i + 2
        elif glob[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif glob[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r"\Z")


def coincide(ruta: str, globs: Iterable[str]) -> bool:
    return any(_regex(g).match(ruta) for g in globs)
