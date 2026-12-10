"""`AlmacenEstado` en archivos: `<raiz>/<id>/job.json`, `eventos.jsonl`, `consumo.jsonl` (R-8)."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Consumo, Trabajo


class AlmacenJson:
    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz

    def carpeta(self, id: str) -> Path:
        c = self.raiz / id
        (c / "logs").mkdir(parents=True, exist_ok=True)
        return c

    def cargar(self, id: str) -> Trabajo | None:
        job = self.raiz / id / "job.json"
        if not job.is_file():
            return None
        return Trabajo.desde_dict(json.loads(job.read_text(encoding="utf-8")))

    def guardar(self, trabajo: Trabajo) -> None:
        # Se serializa antes de tocar el disco y se reemplaza de una vez: un corte deja el anterior.
        texto = json.dumps(trabajo.a_dict(), ensure_ascii=False, indent=2)
        job = self.carpeta(trabajo.id) / "job.json"
        temporal = job.with_suffix(".tmp")
        temporal.write_text(texto, encoding="utf-8")
        os.replace(temporal, job)

    def listar(self) -> list[str]:
        return sorted(p.parent.name for p in self.raiz.glob("*/job.json"))

    def agregar_evento(self, evento: Evento) -> None:
        self._agregar(evento.trabajo, "eventos.jsonl", evento.a_linea())

    def eventos(self, id: str | None = None) -> Iterator[Evento]:
        archivos = [self.raiz / id / "eventos.jsonl"] if id else self.raiz.glob("*/eventos.jsonl")
        for archivo in sorted(archivos):
            if archivo.is_file():
                with archivo.open(encoding="utf-8") as f:
                    yield from (Evento.desde_linea(linea) for linea in f if linea.strip())

    def agregar_consumo(self, registro: Consumo) -> None:
        self._agregar(registro.trabajo, "consumo.jsonl", json.dumps(asdict(registro)))

    def _agregar(self, id: str, nombre: str, linea: str) -> None:
        with (self.carpeta(id) / nombre).open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
