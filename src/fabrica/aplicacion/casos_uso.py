"""Casos de uso que llaman las interfaces (contracts/cli.md). Devuelven el código de salida."""

from __future__ import annotations

import re
import sys
from dataclasses import replace
from pathlib import Path

from fabrica import arranque
from fabrica.aplicacion.orquestador import recorrer
from fabrica.aplicacion.proyecciones import VistaTrabajo, proyectar
from fabrica.config import Configuracion
from fabrica.dominio import tasks_md
from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Bloque, Respuesta, Trabajo, Unidad, id_trabajo
from fabrica.etapas._comun import linea_tarea
from fabrica.infra import git
from fabrica.infra.lock import TrabajoOcupado, adquirir
from fabrica.puertos import AlmacenEstado, BusEventos, ContextoTrabajo, ErrorRemoto
from fabrica.tablero.servidor import crear_servidor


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
                t = _recorrer(raiz, config, u, t, almacen, bus)
    except TrabajoOcupado as e:
        print(f"fabrica: {e}", file=sys.stderr)
        return 3
    except git.ErrorGit as e:
        return _error(str(e))
    return _resultado(id, t)


def _recorrer(
    raiz: Path,
    config: Configuracion,
    u: Unidad,
    t: Trabajo,
    almacen: AlmacenEstado,
    bus: BusEventos,
) -> Trabajo:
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
    return recorrer(ctx, arranque.etapas(t.pipeline))


def _resultado(id: str, t: Trabajo) -> int:
    if t.bloqueo:
        print(f"\n{id} bloqueado en {t.bloqueo.etapa}: {t.bloqueo.motivo}")
        if t.bloqueo.pregunta:
            print(f"Pregunta: {t.bloqueo.pregunta}")
        print(f'Responde con: fabrica rework {id} "<respuesta>"')
        return 2
    if t.pr:
        print(f"\n{id}: PR {'listo' if 'ready' in t.publicaciones else 'en borrador'} {t.pr.url}")
    return 0


def _o(valor: object) -> object:
    return "-" if valor is None else valor


def _linea(v: VistaTrabajo) -> str:
    if v.mergeado:
        estado = "mergeado"
    elif v.bloqueo:
        estado = f"BLOQUEADO en {v.bloqueo.etapa}: {v.bloqueo.motivo}"
    else:
        estado = f"{v.etapa or '-'} (intento {_o(v.intento)}, ronda {_o(v.ronda)})"
        estado += " listo" if v.listo else ""
    return f"{v.id}  {v.unidad}  bloque {_o(v.bloque)}  {estado}  PR {v.pr_url or '-'}"


def _detalle(v: VistaTrabajo) -> str:
    filas = [
        f"Trabajo: {v.id}",
        f"Unidad: {v.unidad}",
        f"Bloque: {_o(v.bloque)}",
        f"Etapa: {v.etapa or '-'}",
        f"Intento: {_o(v.intento)}",
        f"Ronda: {_o(v.ronda)}",
        f"PR: {v.pr_url or '-'}",
    ]
    if v.listo:
        filas.append("Estado: PR listo para revisión humana")
    if v.mergeado:
        filas.append("Estado: mergeado")
    if v.bloqueo:
        filas.append(f"Bloqueo: {v.bloqueo.motivo} (etapa {v.bloqueo.etapa})")
        if v.bloqueo.pregunta:
            filas.append(f"Pregunta: {v.bloqueo.pregunta}")
    return "\n".join(filas)


def status(raiz: Path, id: str | None) -> int:
    almacen = arranque.almacen(raiz)
    vistas = proyectar(almacen.eventos())
    if id is None:
        print("\n".join(_linea(v) for v in vistas) if vistas else "No hay trabajos.")
        return 0
    v = next((v for v in vistas if v.id == id), None)
    if v is None:
        return _error(f"no existe el trabajo {id}")
    print(_detalle(v))
    return 0


def rework(raiz: Path, id: str, respuesta: str | None) -> int:
    config = arranque.configuracion(raiz)
    almacen = arranque.almacen(raiz)
    t = almacen.cargar(id)
    if t is None:
        return _error(f"no existe el trabajo {id}")
    if t.bloqueo is None:
        return _error(f"{id} no está bloqueado")
    try:
        u = _unidad_de_la_base(raiz, t.spec, t.unidad, config.rama_base)
    except git.ErrorGit as e:
        return _error(str(e))
    if isinstance(u, str):
        return _error(u)
    bus = arranque.bus(almacen)
    bus.suscribir(_consola)
    etapa = t.bloqueo.etapa
    try:
        with adquirir(almacen.carpeta(id)):
            t = t.reemplazar(
                bloqueo=None,
                bloque=replace(t.bloque, estado="en_curso"),
                etapa_actual=etapa,
                respuestas=t.respuestas + ((Respuesta(respuesta, ahora()),) if respuesta else ()),
                # una respuesta es información nueva: el builder vuelve a tener todos sus intentos
                intentos_construccion=0 if etapa == "construir" else t.intentos_construccion,
            )
            almacen.guardar(t)
            datos = {"etapa": etapa, **({"respuesta": respuesta} if respuesta else {})}
            bus.publicar(Evento.nuevo("desbloqueado", id, **datos))
            t = _recorrer(raiz, config, u, t, almacen, bus)
    except TrabajoOcupado as e:
        print(f"fabrica: {e}", file=sys.stderr)
        return 3
    except git.ErrorGit as e:
        return _error(str(e))
    return _resultado(id, t)


def merged(raiz: Path, id: str) -> int:
    almacen = arranque.almacen(raiz)
    t = almacen.cargar(id)
    if t is None:
        return _error(f"no existe el trabajo {id}")
    if t.bloque.estado == "mergeado":
        print(f"{id} ya estaba registrado como mergeado.")
        return 0
    if t.pr is None:
        return _error(f"{id} no tiene PR: no hay nada que comprobar")
    try:
        estado = arranque.remoto(raiz).estado_pr(t.pr)
    except ErrorRemoto as e:
        return _error(f"no se pudo consultar el PR en el host: {e}")
    if estado != "mergeado":
        print(f"El PR #{t.pr.numero} está {estado}, no mergeado: no se cambió nada.")
        return 0
    try:
        with adquirir(almacen.carpeta(id)):
            if t.worktree and Path(t.worktree).exists():
                git.eliminar_worktree(raiz, Path(t.worktree))
            almacen.guardar(
                t.reemplazar(bloque=replace(t.bloque, estado="mergeado"), worktree=None)
            )
            arranque.bus(almacen).publicar(Evento.nuevo("mergeado", id, numero=t.pr.numero))
    except TrabajoOcupado as e:
        print(f"fabrica: {e}", file=sys.stderr)
        return 3
    except git.ErrorGit as e:
        return _error(str(e))
    print(f"{id}: PR #{t.pr.numero} mergeado; worktree liberado.")
    return 0


def board(raiz: Path, puerto: int | None) -> int:
    config = arranque.configuracion(raiz)  # trae `tablero.puerto` y `FABRICA_BOARD_PORT`
    p = config.puerto_tablero if puerto is None else puerto
    try:
        srv = crear_servidor(raiz / ".fabrica" / "estado", p)
    except OSError as e:
        return _error(f"no se pudo abrir el puerto {p}: {e}")
    print(f"Tablero en http://127.0.0.1:{p} (solo lectura; Ctrl+C para salir)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.cerrar()
    return 0
