"""Llama al builder con el pedido del bloque y decide solo con su `informe.json` (FR-010, FR-012).

Si las tareas quedaron hechas lo comprueba después `verificar`, con evidencia de git.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import fabrica
from fabrica.dominio import tasks_md
from fabrica.dominio.eventos import Evento, ahora
from fabrica.dominio.modelos import Bloquear, Consumo, Ok, Reintentar, ResultadoEtapa, Tarea
from fabrica.etapas._comun import log, worktree
from fabrica.puertos import ContextoTrabajo, PedidoAgente

PROMPT_SISTEMA = Path(fabrica.__file__).parent / "prompts" / "builder.md"
PERMITIDAS = (
    "Read",
    "Edit",
    "Write",
    "Glob",
    "Grep",
    "Bash(git add:*)",
    "Bash(git commit:*)",
    "Bash(git status:*)",
    "Bash(git diff:*)",
    "Bash(git log:*)",
)
DENEGADAS = ("Bash(git push:*)", "Bash(gh:*)", "WebFetch", "WebSearch")


def linea_tarea(t: Tarea) -> str:
    marcas = (" [P]" if t.paralela else "") + (f" [{t.historia}]" if t.historia else "")
    return f"{t.id}{marcas} {t.descripcion}"


def _seccion(lineas: list[str], titulo: re.Pattern[str]) -> str:
    """Desde el encabezado que coincide hasta el siguiente `##`/`###`."""
    res: list[str] = []
    for linea in lineas:
        if linea.startswith(("## ", "### ")):
            if res:
                break
            if titulo.match(linea):
                res.append(linea)
        elif res:
            res.append(linea)
    return "\n".join(res).strip()


def _requisito(lineas: list[str], req: str) -> str:
    """El ítem `- **FR-001**: …` con sus líneas de continuación."""
    res: list[str] = []
    for linea in lineas:
        if linea.startswith(f"- **{req}**"):
            res.append(linea)
        elif res and linea.startswith((" ", "\t")):
            res.append(linea)
        elif res:
            break
    return "\n".join(res)


def _diagnostico_previo(ctx: ContextoTrabajo) -> str | None:
    """El motivo del último `Reintentar` hacia construir, si llegó después del último construir."""
    motivo = None
    for e in ctx.almacen.eventos(ctx.trabajo.id):
        if e.tipo != "etapa_terminada":
            continue
        if e.datos.get("resultado") == "reintentar" and e.datos.get("volver_a") == "construir":
            motivo = e.datos.get("motivo")
        elif e.datos.get("etapa") == "construir":
            motivo = None
    return motivo


def _prompt(ctx: ContextoTrabajo, wt: Path, informe: Path) -> str:
    t = ctx.trabajo
    carpeta_spec = tasks_md.resolver_spec(wt, t.spec)
    spec_md = carpeta_spec / "spec.md"
    lineas = spec_md.read_text(encoding="utf-8").splitlines()
    tareas = [x for x in ctx.unidad.tareas if x.id in t.bloque.tareas]
    partes = [
        f"# Bloque {t.id}: {ctx.unidad.titulo}",
        "## Tareas del bloque\n\n" + "\n".join(f"- {linea_tarea(x)}" for x in tareas),
    ]
    if m := re.fullmatch(r"US(\d+)", ctx.unidad.id):
        partes.append(_seccion(lineas, re.compile(rf"### User Story {m.group(1)}\b")))
    partes.append(_seccion(lineas, re.compile(r"### Edge Cases")))
    citados = [_requisito(lineas, r) for r in tasks_md.requisitos(spec_md, ctx.unidad)]
    if citados := [c for c in citados if c]:
        partes.append("## Requisitos citados\n\n" + "\n".join(citados))
    docs = [
        (carpeta_spec / n).relative_to(wt).as_posix()
        for n in ("spec.md", "plan.md", "data-model.md", "research.md", "contracts")
        if (carpeta_spec / n).exists()
    ]
    partes.append(
        "## Documentos de la spec (léelos en el worktree)\n\n" + "\n".join(f"- {d}" for d in docs)
    )
    agente = ctx.config.agentes.get("builder")
    if agente and agente.prompt:
        partes.append(
            "## Instrucciones del proyecto\n\n" + agente.prompt.read_text(encoding="utf-8")
        )
    for estandar in agente.estandares if agente else ():
        partes.append(f"## Estándar: {estandar.name}\n\n" + estandar.read_text(encoding="utf-8"))
    partes.append(
        "## Pruebas puntuales\n\n"
        + "\n".join(f"- `{p.glob}`: `{p.cmd}`" for p in ctx.config.pruebas.puntuales)
    )
    if diagnostico := _diagnostico_previo(ctx):
        partes.append("## Diagnóstico del intento anterior\n\n" + diagnostico)
    if t.respuestas:
        partes.append(
            "## Respuestas de la persona\n\n" + "\n".join(f"- {r.texto}" for r in t.respuestas)
        )
    partes.append(f"## Informe\n\nAl terminar, escribe el informe JSON en: {informe}")
    return "\n\n".join(p for p in partes if p) + "\n"


class Construir:
    nombre = "construir"

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        t = ctx.trabajo
        wt = worktree(ctx)
        carpeta = ctx.almacen.carpeta(t.id)
        ronda = carpeta / f"ronda-{t.ronda}"
        ronda.mkdir(parents=True, exist_ok=True)
        informe = ronda / "informe.json"
        informe.unlink(missing_ok=True)
        modelo = ctx.config.modelos.builder
        puntuales = tuple(
            f"Bash({p.cmd.split('{archivos}')[0].strip()}:*)" for p in ctx.config.pruebas.puntuales
        )
        ruta = log(ctx, self.nombre)
        rel = ruta.relative_to(carpeta).as_posix()
        comunes = {"etapa": self.nombre, "rol": "builder", "modelo": modelo}

        ctx.bus.publicar(Evento.nuevo("agente_iniciado", t.id, **comunes, log=rel))
        r = ctx.agente.ejecutar(
            PedidoAgente(
                rol="builder",
                modelo=modelo,
                prompt=_prompt(ctx, wt, informe),
                cwd=wt,
                dirs_extra=(ronda,),
                herramientas_permitidas=PERMITIDAS + puntuales,
                herramientas_denegadas=DENEGADAS,
                prompt_sistema=PROMPT_SISTEMA,
            ),
            ruta,
        )
        ctx.almacen.agregar_consumo(
            Consumo(
                trabajo=t.id,
                bloque=t.bloque.numero,
                rol="builder",
                modelo=modelo,
                etapa=self.nombre,
                sesion=r.sesion,
                tokens_entrada=r.tokens_entrada,
                tokens_salida=r.tokens_salida,
                tokens_cache=r.tokens_cache,
                costo_usd=r.costo_usd,
                duracion_s=r.duracion_s,
                fecha=ahora(),
            )
        )
        ctx.bus.publicar(
            Evento.nuevo(
                "agente_terminado",
                t.id,
                **comunes,
                tokens_entrada=r.tokens_entrada,
                tokens_salida=r.tokens_salida,
                costo_usd=r.costo_usd,
                duracion_s=r.duracion_s,
                ok=r.ok,
            )
        )
        if not r.ok:
            return Reintentar(self.nombre, f"el builder terminó con error: {r.error}")
        try:
            datos = json.loads(informe.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return Reintentar(self.nombre, f"el builder no dejó un informe.json válido: {e}")
        match datos:
            case {"estado": "hecho"}:
                return Ok()
            case {"estado": "bloqueado", "pregunta": str(pregunta)} if pregunta.strip():
                return Bloquear("el builder necesita una definición", pregunta)
        return Reintentar(self.nombre, f"informe.json con un estado inválido: {datos!r}"[:500])
