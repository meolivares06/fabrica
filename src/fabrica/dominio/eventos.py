"""Eventos de dominio (contracts/eventos.md)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

TIPOS = (
    "trabajo_creado",
    "plan_aprobado",
    "etapa_iniciada",
    "agente_iniciado",
    "agente_terminado",
    "etapa_terminada",
    "pr_abierto",
    "hallazgo_registrado",
    "hallazgo_resuelto",
    "pr_listo",
    "bloqueado",
    "desbloqueado",
    "mergeado",
)


def ahora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Evento:
    tipo: str
    trabajo: str
    fecha: str
    datos: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def nuevo(cls, tipo: str, trabajo: str, **datos: Any) -> Evento:
        if tipo not in TIPOS:
            raise ValueError(f"tipo de evento desconocido: {tipo!r}")
        return cls(tipo=tipo, trabajo=trabajo, fecha=ahora(), datos=datos)

    def a_linea(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def desde_linea(cls, linea: str) -> Evento:
        # Los tipos desconocidos se aceptan al leer: un suscriptor viejo no se rompe.
        return cls(**json.loads(linea))
