"""Lectura de `tasks.md` de Spec Kit (research.md R-12)."""

from __future__ import annotations

import re
from pathlib import Path

from fabrica.dominio.modelos import Tarea, Unidad

FASE = re.compile(r"^## Phase (\d+): (.+)$")
HISTORIA = re.compile(r"^User Story (\d+)\b")
TAREA = re.compile(r"^- \[( |x|X)\] (T\d{3,})( \[P\])?( \[(US\d+)\])? (.+)$")
# Una casilla real, o una marca de un carácter seguida de un ID (p. ej. «- [?] T008»).
# Así no confunde notas como «- [P] tasks = …» de la plantilla.
CASILLA = re.compile(r"^- \[([ xX]\]|.\] T\d)")


class TasksMdInvalido(Exception):
    def __init__(self, archivo: Path, linea: int, motivo: str) -> None:
        super().__init__(f"{archivo}:{linea}: {motivo}")
        self.linea = linea


class SpecInvalida(Exception):
    pass


def resolver_spec(raiz: Path, spec: str) -> Path:
    """`001` o `001-nombre` → `specs/001-nombre` (data-model.md Unidad.spec)."""
    candidatas = [
        d
        for d in sorted((raiz / "specs").glob("*"))
        if d.is_dir() and (d.name == spec or d.name.startswith(f"{spec}-"))
    ]
    if not candidatas:
        raise SpecInvalida(f"no hay ninguna carpeta en specs/ para {spec!r}")
    if len(candidatas) > 1:
        nombres = ", ".join(d.name for d in candidatas)
        raise SpecInvalida(f"hay varias carpetas para {spec!r}: {nombres}")
    return candidatas[0]


def _id_unidad(titulo: str) -> str:
    if m := HISTORIA.match(titulo):
        return f"US{m.group(1)}"
    return re.split(r"[^\w]", titulo, maxsplit=1)[0].lower()


def leer(archivo: Path, texto: str | None = None) -> list[Unidad]:
    """`texto`, si se da, reemplaza al contenido del archivo (p. ej. su versión en un commit)."""
    spec = archivo.parent.name.split("-")[0]
    fases: list[tuple[int, str, list[Tarea]]] = []
    vistos: set[str] = set()
    if texto is None:
        texto = archivo.read_text(encoding="utf-8")
    for n, linea in enumerate(texto.splitlines(), start=1):
        if m := FASE.match(linea):
            fases.append((int(m.group(1)), m.group(2).strip(), []))
            continue
        if not CASILLA.match(linea):
            continue
        t = TAREA.match(linea)
        if not t:
            raise TasksMdInvalido(archivo, n, "tarea mal formada")
        if not fases:
            raise TasksMdInvalido(archivo, n, "tarea fuera de una fase")
        if t.group(2) in vistos:
            raise TasksMdInvalido(archivo, n, f"ID repetido: {t.group(2)}")
        vistos.add(t.group(2))
        fases[-1][2].append(
            Tarea(
                id=t.group(2),
                hecha=t.group(1) != " ",
                paralela=bool(t.group(3)),
                historia=t.group(5),
                descripcion=t.group(6),
                linea=n,
            )
        )
    return [Unidad(spec, _id_unidad(titulo), fase, titulo, tuple(ts)) for fase, titulo, ts in fases]


def unidad(archivo: Path, id: str) -> Unidad:
    for u in leer(archivo):
        if u.id.lower() == id.lower():
            return u
    raise LookupError(f"{archivo}: no hay una unidad {id!r}")


REQUISITO = re.compile(r"\b(FR-\d{3}[a-z]?|SC-\d{3})\b")


def requisitos(spec_md: Path, unidad: Unidad) -> tuple[str, ...]:
    """`FR-`/`SC-` de la sección de la historia en spec.md y de sus tareas (Unidad.requisitos)."""
    texto = ""
    if m := re.fullmatch(r"US(\d+)", unidad.id):
        dentro = False
        for linea in spec_md.read_text(encoding="utf-8").splitlines():
            if linea.startswith(("## ", "### ")):
                dentro = re.match(rf"### User Story {m.group(1)}\b", linea) is not None
            elif dentro:
                texto += linea + "\n"
    texto += "\n".join(t.descripcion for t in unidad.tareas)
    return tuple(dict.fromkeys(REQUISITO.findall(texto)))
