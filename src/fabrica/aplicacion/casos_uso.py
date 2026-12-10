"""Casos de uso que llaman las interfaces (contracts/cli.md). Devuelven el código de salida."""

from __future__ import annotations

from pathlib import Path


def run(raiz: Path, spec: str, unidad: str, aprobar: bool) -> int:
    raise NotImplementedError("run llega con US1")


def status(raiz: Path, id: str | None) -> int:
    raise NotImplementedError("status llega con US4")


def rework(raiz: Path, id: str, respuesta: str | None) -> int:
    raise NotImplementedError("rework llega con US4")


def merged(raiz: Path, id: str) -> int:
    raise NotImplementedError("merged llega con US4")


def board(raiz: Path, puerto: int | None) -> int:
    raise NotImplementedError("board llega con US5")
