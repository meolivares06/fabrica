"""Casos de uso que llaman las interfaces (contracts/cli.md). Devuelven el código de salida."""

from __future__ import annotations

import re
import sys
from dataclasses import replace
from pathlib import Path

from fabrica import arranque
from fabrica.aplicacion.orquestador import recorrer
from fabrica.dominio import tasks_md
from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Bloque, Trabajo, Unidad, id_trabajo
from fabrica.etapas._comun import linea_tarea
from fabrica.infra import git
from fabrica.infra.lock import TrabajoOcupado, adquirir
from fabrica.puertos import ContextoTrabajo


def _error(texto: str) -> int:
    print(f"fabrica: {texto}", file=sys.stderr)
    return 1


def _aprobado() -> bool:
    try:
        return input("¿Apruebas el plan? [s/N] ").strip().lower() in ("s", "si", "sí")
    except EOFError:
        return False


def _consola(e: Evento) -> None:
    detalle = " ".join(str(e.datos[k]) for k in ("etapa", "resultado", "motivo") if k in e.datos)
    print(f"[{e.tipo}] {detalle}".rstrip())


def _unidad_de_la_base(raiz: Path, spec: str, id: str, base: str) -> Unidad | str:
    """La unidad según el `tasks.md` de `origin/<base>`, o por qué no se puede correr."""
    carpeta = tasks_md.resolver_spec(raiz, spec)
    archivo = carpeta / "tasks.md"
    git.fetch(raiz, base)
    texto = git.show(raiz, f"origin/{base}", archivo.relative_to(raiz).as_posix())
    if texto is None:
        return f"origin/{base} no tiene {archivo.relative_to(raiz).as_posix()}"
    unidades = tasks_md.leer(archivo, texto)
    i = next((n for n, x in enumerate(unidades) if x.id.lower() == id.lower()), None)
    if i is None:
        return f"{archivo.name} no tiene una unidad {id!r}"
    u = unidades[i]
    for previa in unidades[:i]:
        if not re.fullmatch(r"US\d+", previa.id) and previa.pendientes:
            return (
                f"la fase {previa.id} tiene tareas pendientes en origin/{base}; "
                f"córrela primero: fabrica run {spec} {previa.id}"
            )
    return replace(u, requisitos=tasks_md.requisitos(carpeta / "spec.md", u))


def run(raiz: Path, spec: str, unidad: str, aprobar: bool) -> int:
    config = arranque.configuracion(raiz)
    base = config.rama_base
    try:
        u = _unidad_de_la_base(raiz, spec, unidad, base)
    except git.ErrorGit as e:
        return _error(str(e))
    if isinstance(u, str):
        return _error(u)

    almacen = arranque.almacen(raiz)
    bus = arranque.bus(almacen)
    bus.suscribir(_consola)
    id = id_trabajo(u.spec, u.id, 1)
    t = almacen.cargar(id)
    bloque = Bloque.nuevo(u.spec, u.id, 1, tuple(x.id for x in u.pendientes))
    if t is None:
        if not bloque.tareas:
            print(f"{u.id} no tiene tareas pendientes en origin/{base}: no hay nada que hacer.")
            return 0
        print(f"Plan de {id} (un bloque, FR-006)\n\nTareas:")
        print("\n".join(f"  - {linea_tarea(x)}" for x in u.pendientes))
        print(f"\nRama: {bloque.rama} (desde origin/{base})")
        print("Gate: " + ", ".join(c.nombre for c in config.gate_comandos) + "\n")
        if not (aprobar or _aprobado()):
            print("Plan no aprobado: no se creó la rama.")
            return 4

    try:
        with adquirir(almacen.carpeta(id)):
            if t is None:
                wt = almacen.carpeta(id) / "worktree"
                sha = git.crear_worktree(raiz, wt, bloque.rama, base)
                t = Trabajo.nuevo(u.spec, u.id, replace(bloque, estado="en_curso"), config.pipeline)
                t = t.reemplazar(plan_aprobado_en=ahora(), worktree=str(wt), sha_partida=sha)
                almacen.guardar(t)
                bus.publicar(
                    Evento.nuevo(
                        "trabajo_creado",
                        id,
                        unidad=u.id,
                        bloque=1,
                        tareas=list(bloque.tareas),
                        rama=bloque.rama,
                        pipeline=list(t.pipeline),
                    )
                )
                bus.publicar(
                    Evento.nuevo("plan_aprobado", id, por="--aprobar" if aprobar else "terminal")
                )
            if t.bloqueo is None:
                ctx = ContextoTrabajo(
                    trabajo=t,
                    config=config,
                    unidad=u,
                    agente=arranque.agente(),
                    remoto=arranque.remoto(raiz),
                    gate=arranque.gate(),
                    almacen=almacen,
                    bus=bus,
                )
                t = recorrer(ctx, arranque.etapas(t.pipeline))
    except TrabajoOcupado as e:
        print(f"fabrica: {e}", file=sys.stderr)
        return 3
    except git.ErrorGit as e:
        return _error(str(e))

    if t.bloqueo:
        print(f"\n{id} bloqueado en {t.bloqueo.etapa}: {t.bloqueo.motivo}")
        if t.bloqueo.pregunta:
            print(f"Pregunta: {t.bloqueo.pregunta}")
        print(f'Responde con: fabrica rework {id} "<respuesta>"')
        return 2
    if t.pr:
        print(f"\n{id}: PR en borrador {t.pr.url}")
    return 0


def status(raiz: Path, id: str | None) -> int:
    raise NotImplementedError("status llega con US4")


def rework(raiz: Path, id: str, respuesta: str | None) -> int:
    raise NotImplementedError("rework llega con US4")


def merged(raiz: Path, id: str) -> int:
    raise NotImplementedError("merged llega con US4")


def board(raiz: Path, puerto: int | None) -> int:
    raise NotImplementedError("board llega con US5")
