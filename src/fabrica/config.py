"""Carga y validación de `.fabrica/fabrica.toml` (contracts/fabrica-toml.md)."""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fabrica.dominio.modelos import Comando

ROLES = ("builder", "revisor", "planificador")
EXENTO_SIEMPRE = "**/tasks.md"


class ConfiguracionInvalida(Exception):
    def __init__(self, campo: str, motivo: str) -> None:
        super().__init__(f"{campo}: {motivo}")
        self.campo = campo
        self.motivo = motivo


@dataclass(frozen=True)
class Preparacion:
    comandos: tuple[Comando, ...]
    depende_de: tuple[str, ...]


@dataclass(frozen=True)
class PruebaPuntual:
    glob: str
    cmd: str
    timeout_s: int


@dataclass(frozen=True)
class Pruebas:
    globs: tuple[str, ...]
    marcadores_debilitamiento: tuple[str, ...]
    puntuales: tuple[PruebaPuntual, ...]


@dataclass(frozen=True)
class Modelos:
    builder: str
    revisor: str
    planificador: str | None


@dataclass(frozen=True)
class Agente:
    prompt: Path | None
    estandares: tuple[Path, ...]


@dataclass(frozen=True)
class Topes:
    intentos_construccion: int
    rondas_correccion: int


@dataclass(frozen=True)
class Configuracion:
    raiz: Path
    rama_base: str
    pipeline: tuple[str, ...]
    preparacion: Preparacion
    gate_comandos: tuple[Comando, ...]
    pruebas: Pruebas
    tdd_exentas: tuple[str, ...]
    modelos: Modelos
    agentes: dict[str, Agente]
    topes: Topes
    puerto_tablero: int


# --- helpers de validación: cada uno recibe la ruta del campo para el mensaje de error ---


def _tabla(d: Mapping[str, Any], clave: str, campo: str, permitidas: set[str]) -> dict[str, Any]:
    v = d.get(clave, {})
    if not isinstance(v, dict):
        raise ConfiguracionInvalida(campo, "debe ser una tabla")
    _sin_desconocidos(v, campo, permitidas)
    return v


def _sin_desconocidos(d: Mapping[str, Any], campo: str, permitidas: set[str]) -> None:
    for k in d:
        if k not in permitidas:
            raise ConfiguracionInvalida(f"{campo}.{k}" if campo else k, "campo desconocido")


def _texto(v: Any, campo: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ConfiguracionInvalida(campo, "debe ser un texto no vacío")
    return v


def _entero(v: Any, campo: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < minimo or (maximo and v > maximo):
        rango = f"entre {minimo} y {maximo}" if maximo else f">= {minimo}"
        raise ConfiguracionInvalida(campo, f"debe ser un entero {rango}")
    return v


def _textos(v: Any, campo: str, al_menos_uno: bool = False) -> tuple[str, ...]:
    if not isinstance(v, list):
        raise ConfiguracionInvalida(campo, "debe ser una lista")
    if al_menos_uno and not v:
        raise ConfiguracionInvalida(campo, "necesita al menos un elemento")
    return tuple(_texto(x, f"{campo}[{i}]") for i, x in enumerate(v))


def _obligatorio(d: Mapping[str, Any], clave: str, campo: str) -> Any:
    if clave not in d:
        raise ConfiguracionInvalida(campo, "falta el campo")
    return d[clave]


def _comandos(v: Any, campo: str, al_menos_uno: bool) -> tuple[Comando, ...]:
    if not isinstance(v, list) or (al_menos_uno and not v):
        raise ConfiguracionInvalida(campo, "debe ser una lista con al menos un comando")
    res = []
    for i, c in enumerate(v):
        sub = f"{campo}[{i}]"
        if not isinstance(c, dict):
            raise ConfiguracionInvalida(sub, "debe ser una tabla")
        _sin_desconocidos(c, sub, {"nombre", "cmd", "timeout_s"})
        res.append(
            Comando(
                nombre=_texto(_obligatorio(c, "nombre", f"{sub}.nombre"), f"{sub}.nombre"),
                cmd=_texto(_obligatorio(c, "cmd", f"{sub}.cmd"), f"{sub}.cmd"),
                timeout_s=_entero(
                    _obligatorio(c, "timeout_s", f"{sub}.timeout_s"), f"{sub}.timeout_s", 1
                ),
            )
        )
    return tuple(res)


def _pruebas(d: Mapping[str, Any]) -> Pruebas:
    t = _tabla(d, "pruebas", "pruebas", {"globs", "marcadores_debilitamiento", "puntuales"})
    globs = _textos(_obligatorio(t, "globs", "pruebas.globs"), "pruebas.globs", True)
    campo = "pruebas.marcadores_debilitamiento"
    marcadores = _textos(_obligatorio(t, "marcadores_debilitamiento", campo), campo, True)
    for i, m in enumerate(marcadores):
        try:
            re.compile(m)
        except re.error as e:
            raise ConfiguracionInvalida(f"{campo}[{i}]", f"regex inválida: {e}") from e
    campo = "pruebas.puntuales"
    crudos = _obligatorio(t, "puntuales", campo)
    if not isinstance(crudos, list) or not crudos:
        raise ConfiguracionInvalida(campo, "debe ser una lista con al menos un elemento")
    puntuales = []
    for i, p in enumerate(crudos):
        sub = f"{campo}[{i}]"
        if not isinstance(p, dict):
            raise ConfiguracionInvalida(sub, "debe ser una tabla")
        _sin_desconocidos(p, sub, {"glob", "cmd", "timeout_s"})
        cmd = _texto(_obligatorio(p, "cmd", f"{sub}.cmd"), f"{sub}.cmd")
        if "{archivos}" not in cmd:
            raise ConfiguracionInvalida(f"{sub}.cmd", "debe contener {archivos}")
        puntuales.append(
            PruebaPuntual(
                glob=_texto(_obligatorio(p, "glob", f"{sub}.glob"), f"{sub}.glob"),
                cmd=cmd,
                timeout_s=_entero(
                    _obligatorio(p, "timeout_s", f"{sub}.timeout_s"), f"{sub}.timeout_s", 1
                ),
            )
        )
    return Pruebas(globs, marcadores, tuple(puntuales))


def _modelos(d: Mapping[str, Any], entorno: Mapping[str, str]) -> Modelos:
    t = _tabla(d, "modelos", "modelos", set(ROLES))
    variables = {
        "builder": "FABRICA_BUILDER_MODEL",
        "revisor": "FABRICA_REVIEWER_MODEL",
        "planificador": "FABRICA_PLANNER_MODEL",
    }
    valores = {rol: entorno.get(var) or t.get(rol) for rol, var in variables.items()}
    plan = valores["planificador"]
    return Modelos(
        builder=_texto(valores["builder"], "modelos.builder"),
        revisor=_texto(valores["revisor"], "modelos.revisor"),
        planificador=_texto(plan, "modelos.planificador") if plan is not None else None,
    )


def _agentes(d: Mapping[str, Any], carpeta: Path) -> dict[str, Agente]:
    t = _tabla(d, "agentes", "agentes", set(ROLES))
    res = {}
    for rol in t:
        campo = f"agentes.{rol}"
        a = _tabla(t, rol, campo, {"prompt", "estandares"})

        def existente(rel: str, sub: str) -> Path:
            p = carpeta / rel
            if not p.is_file():
                raise ConfiguracionInvalida(sub, f"no existe {p}")
            return p

        prompt = a.get("prompt")
        res[rol] = Agente(
            prompt=existente(_texto(prompt, f"{campo}.prompt"), f"{campo}.prompt")
            if prompt
            else None,
            estandares=tuple(
                existente(rel, f"{campo}.estandares")
                for rel in _textos(a.get("estandares", []), f"{campo}.estandares")
            ),
        )
    return res


def _pipeline(v: Any, registradas: Collection[str]) -> tuple[str, ...]:
    """Etapas registradas, sin repetir, y con los controles obligatorios en orden (FR-015)."""
    p = _textos(v, "pipeline", True)

    def error(motivo: str) -> ConfiguracionInvalida:
        return ConfiguracionInvalida("pipeline", motivo)

    for e in p:
        if e not in registradas:
            raise error(f"etapa no registrada: {e!r}")
    if len(set(p)) != len(p):
        raise error("hay etapas repetidas")
    for obligatoria in ("verificar", "revisar"):
        if obligatoria not in p:
            raise error(f"falta la etapa obligatoria {obligatoria!r}")
    for antes, despues in (("verificar", "gate"), ("verificar", "publicar"), ("revisar", "listo")):
        if despues in p and p.index(antes) > p.index(despues):
            raise error(f"{antes!r} tiene que ir antes de {despues!r}")
    return p


def _exigir_estado_ignorado(raiz: Path) -> None:
    """El estado de los trabajos no se versiona (FR-004)."""
    r = subprocess.run(
        ["git", "check-ignore", "-q", ".fabrica/estado/job.json"],
        cwd=raiz,
        capture_output=True,
    )
    if r.returncode != 0:
        raise ConfiguracionInvalida(
            ".gitignore", "agrega .fabrica/estado/ al .gitignore del proyecto"
        )


def cargar(
    raiz: Path,
    etapas: Collection[str],
    entorno: Mapping[str, str] | None = None,
) -> Configuracion:
    """Lee y valida la configuración completa antes de cualquier efecto (FR-001, FR-002)."""
    entorno = os.environ if entorno is None else entorno
    carpeta = raiz / ".fabrica"
    archivo = carpeta / "fabrica.toml"
    try:
        d = tomllib.loads(archivo.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ConfiguracionInvalida("fabrica.toml", f"no existe {archivo}") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfiguracionInvalida("fabrica.toml", f"TOML inválido: {e}") from e

    _sin_desconocidos(
        d,
        "",
        {
            "rama_base",
            "pipeline",
            "preparacion",
            "gate",
            "pruebas",
            "tdd",
            "modelos",
            "agentes",
            "topes",
            "tablero",
        },
    )
    prep = _tabla(d, "preparacion", "preparacion", {"comandos", "depende_de"})
    gate = _tabla(d, "gate", "gate", {"comandos"})
    tdd = _tabla(d, "tdd", "tdd", {"exentas"})
    topes = _tabla(d, "topes", "topes", {"intentos_construccion", "rondas_correccion"})
    tablero = _tabla(d, "tablero", "tablero", {"puerto"})

    puerto: Any = tablero.get("puerto", 8765)
    campo_puerto = "tablero.puerto"
    if "FABRICA_BOARD_PORT" in entorno:
        campo_puerto = "FABRICA_BOARD_PORT"
        try:
            puerto = int(entorno["FABRICA_BOARD_PORT"])
        except ValueError as e:
            raise ConfiguracionInvalida(campo_puerto, "debe ser un entero") from e

    _exigir_estado_ignorado(raiz)
    exentas = _textos(tdd.get("exentas", []), "tdd.exentas")
    return Configuracion(
        raiz=raiz,
        rama_base=_texto(_obligatorio(d, "rama_base", "rama_base"), "rama_base"),
        pipeline=_pipeline(_obligatorio(d, "pipeline", "pipeline"), etapas),
        preparacion=Preparacion(
            comandos=_comandos(prep.get("comandos", []), "preparacion.comandos", False),
            depende_de=_textos(prep.get("depende_de", []), "preparacion.depende_de"),
        ),
        gate_comandos=_comandos(
            _obligatorio(gate, "comandos", "gate.comandos"), "gate.comandos", True
        ),
        pruebas=_pruebas(d),
        tdd_exentas=exentas if EXENTO_SIEMPRE in exentas else (*exentas, EXENTO_SIEMPRE),
        modelos=_modelos(d, entorno),
        agentes=_agentes(d, carpeta),
        topes=Topes(
            intentos_construccion=_entero(
                topes.get("intentos_construccion", 3), "topes.intentos_construccion", 1
            ),
            rondas_correccion=_entero(
                topes.get("rondas_correccion", 2), "topes.rondas_correccion", 1
            ),
        ),
        puerto_tablero=_entero(puerto, campo_puerto, 1024, 65535),
    )
