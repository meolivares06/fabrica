"""Recorre el pipeline guardado en el trabajo, con topes, bloqueo y reanudación (R-7)."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Bloquear, Bloqueo, EstadoEtapa, Ok, Reintentar, Trabajo
from fabrica.puertos import ContextoTrabajo, Etapa

_RESULTADO = {Ok: "ok", Reintentar: "reintentar", Bloquear: "bloquear"}


def _bloquear(
    ctx: ContextoTrabajo, t: Trabajo, etapa: str, motivo: str, pregunta: str | None = None
) -> Trabajo:
    t = t.reemplazar(
        etapa_actual=etapa,
        bloqueo=Bloqueo(motivo, pregunta, etapa),
        bloque=replace(t.bloque, estado="bloqueado"),
    )
    ctx.almacen.guardar(t)
    datos: dict[str, Any] = {"etapa": etapa, "motivo": motivo}
    if pregunta is not None:
        datos["pregunta"] = pregunta
    ctx.bus.publicar(Evento.nuevo("bloqueado", t.id, **datos))
    return t


def recorrer(ctx: ContextoTrabajo, etapas: Mapping[str, Etapa]) -> Trabajo:
    """Ejecuta desde `etapa_actual` hasta el final o hasta un bloqueo; guarda tras cada etapa.

    Se usa `trabajo.pipeline`, no el de la config: el pipeline no cambia al retomar.
    """
    t = ctx.trabajo
    topes = ctx.config.topes
    i = t.pipeline.index(t.etapa_actual)
    while i < len(t.pipeline):
        nombre = t.pipeline[i]
        if nombre == "construir":
            if t.intentos_construccion >= topes.intentos_construccion:
                n = topes.intentos_construccion
                return _bloquear(ctx, t, nombre, f"se agotaron los {n} intentos de construcción")
            t = t.reemplazar(intentos_construccion=t.intentos_construccion + 1)

        previo = t.etapas.get(nombre)
        intento = previo.intento + 1 if previo else 1
        inicio = ahora()
        t = t.reemplazar(
            etapa_actual=nombre,
            etapas={**t.etapas, nombre: EstadoEtapa("en_curso", intento, inicio, None)},
        )
        ctx.almacen.guardar(t)
        ctx.bus.publicar(
            Evento.nuevo(
                "etapa_iniciada",
                t.id,
                etapa=nombre,
                intento=intento,
                ronda=t.ronda,
                log=f"logs/{nombre}-{intento}.log",
            )
        )
        reloj = time.monotonic()
        r = etapas[nombre].ejecutar(replace(ctx, trabajo=t))
        resultado = _RESULTADO[type(r)]
        t = t.reemplazar(
            etapas={**t.etapas, nombre: EstadoEtapa(resultado, intento, inicio, ahora())}
        )
        datos: dict[str, Any] = {
            "etapa": nombre,
            "resultado": resultado,
            "intento": intento,
            "ronda": t.ronda,
            "duracion_s": round(time.monotonic() - reloj, 3),
        }
        if not isinstance(r, Ok):
            datos["motivo"] = r.motivo
        if isinstance(r, Reintentar):
            datos["volver_a"] = r.volver_a
        ctx.bus.publicar(Evento.nuevo("etapa_terminada", t.id, **datos))

        match r:
            case Ok(cambios=cambios):
                t = t.reemplazar(**cambios)
                i += 1
            case Reintentar(volver_a=destino):
                if destino != "construir":  # volver por hallazgos abre una ronda de corrección
                    if t.ronda >= topes.rondas_correccion:
                        n = topes.rondas_correccion
                        return _bloquear(
                            ctx, t, nombre, f"se agotaron las {n} rondas de corrección"
                        )
                    t = t.reemplazar(ronda=t.ronda + 1)
                i = t.pipeline.index(destino)
            case Bloquear(motivo=motivo, pregunta=pregunta):
                return _bloquear(ctx, t, nombre, motivo, pregunta)
        if i < len(t.pipeline):
            t = t.reemplazar(etapa_actual=t.pipeline[i])
        ctx.almacen.guardar(t)
    return t
