"""Modelos del dominio (data-model.md)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal, get_args

EstadoBloque = Literal["pendiente", "en_curso", "listo", "mergeado", "bloqueado"]


@dataclass(frozen=True)
class Tarea:
    id: str
    hecha: bool
    paralela: bool
    historia: str | None
    descripcion: str
    linea: int


@dataclass(frozen=True)
class Unidad:
    spec: str
    id: str
    fase: int
    titulo: str
    tareas: tuple[Tarea, ...]
    requisitos: tuple[str, ...] = ()

    @property
    def pendientes(self) -> tuple[Tarea, ...]:
        return tuple(t for t in self.tareas if not t.hecha)


@dataclass(frozen=True)
class Bloque:
    numero: int
    tareas: tuple[str, ...]
    rama: str
    estado: EstadoBloque = "pendiente"

    def __post_init__(self) -> None:
        if self.estado not in get_args(EstadoBloque):
            raise ValueError(f"estado de bloque desconocido: {self.estado!r}")

    @classmethod
    def nuevo(cls, spec: str, unidad: str, numero: int, tareas: tuple[str, ...]) -> Bloque:
        return cls(numero=numero, tareas=tareas, rama=f"fabrica/{spec}-{unidad}-b{numero}")


@dataclass(frozen=True)
class Comando:
    nombre: str
    cmd: str
    timeout_s: int


@dataclass(frozen=True)
class Ok:
    """`cambios`: campos del trabajo que la etapa actualiza; el orquestador los persiste."""

    cambios: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Reintentar:
    volver_a: str
    motivo: str


@dataclass(frozen=True)
class Bloquear:
    motivo: str
    pregunta: str | None = None


ResultadoEtapa = Ok | Reintentar | Bloquear


@dataclass(frozen=True)
class EstadoEtapa:
    resultado: str
    intento: int
    inicio: str | None
    fin: str | None


@dataclass(frozen=True)
class PR:
    numero: int
    url: str


@dataclass(frozen=True)
class Bloqueo:
    motivo: str
    pregunta: str | None
    etapa: str


@dataclass(frozen=True)
class Respuesta:
    texto: str
    fecha: str


@dataclass(frozen=True)
class Consumo:
    trabajo: str
    bloque: int
    rol: str
    modelo: str
    etapa: str
    sesion: str | None
    tokens_entrada: int
    tokens_salida: int
    tokens_cache: int
    costo_usd: float
    duracion_s: float
    fecha: str


def id_trabajo(spec: str, unidad: str, numero: int) -> str:
    return f"{spec}-{unidad}-b{numero}"


@dataclass(frozen=True)
class Trabajo:
    """Estado reanudable de un bloque (`job.json`)."""

    id: str
    spec: str
    unidad: str
    bloque: Bloque
    pipeline: tuple[str, ...]
    etapa_actual: str
    plan_aprobado_en: str | None = None
    etapas: dict[str, EstadoEtapa] = field(default_factory=dict)
    intentos_construccion: int = 0
    ronda: int = 0
    worktree: str | None = None
    sha_partida: str | None = None
    sha_base_verde: str | None = None
    hash_preparacion: str | None = None
    sha_revisado: str | None = None
    pr: PR | None = None
    publicaciones: dict[str, str] = field(default_factory=dict)
    bloqueo: Bloqueo | None = None
    respuestas: tuple[Respuesta, ...] = ()
    sesion_revisor: str | None = None

    @classmethod
    def nuevo(cls, spec: str, unidad: str, bloque: Bloque, pipeline: tuple[str, ...]) -> Trabajo:
        return cls(
            id=id_trabajo(spec, unidad, bloque.numero),
            spec=spec,
            unidad=unidad,
            bloque=bloque,
            pipeline=pipeline,
            etapa_actual=pipeline[0],
        )

    def reemplazar(self, **cambios: Any) -> Trabajo:
        return replace(self, **cambios)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, d: dict[str, Any]) -> Trabajo:
        b = d["bloque"]
        return cls(
            **{
                **d,
                "bloque": Bloque(b["numero"], tuple(b["tareas"]), b["rama"], b["estado"]),
                "pipeline": tuple(d["pipeline"]),
                "etapas": {k: EstadoEtapa(**v) for k, v in d["etapas"].items()},
                "pr": PR(**d["pr"]) if d["pr"] else None,
                "bloqueo": Bloqueo(**d["bloqueo"]) if d["bloqueo"] else None,
                "respuestas": tuple(Respuesta(**r) for r in d["respuestas"]),
            }
        )
