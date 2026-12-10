"""CLI `fabrica`: traduce argumentos a casos de uso, sin lógica propia (FR-031)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fabrica.aplicacion import casos_uso
from fabrica.config import ConfiguracionInvalida
from fabrica.dominio.tasks_md import SpecInvalida, TasksMdInvalido


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fabrica", description="Fábrica de PRs.")
    sub = p.add_subparsers(dest="comando", required=True)
    r = sub.add_parser("run", help="crea o retoma el trabajo de una unidad")
    r.add_argument("spec")
    r.add_argument("unidad")
    r.add_argument("--aprobar", action="store_true", help="aprueba el plan sin preguntar")
    s = sub.add_parser("status", help="lista los trabajos o el detalle de uno")
    s.add_argument("id", nargs="?")
    w = sub.add_parser("rework", help="responde un bloqueo y retoma")
    w.add_argument("id")
    w.add_argument("respuesta", nargs="?")
    m = sub.add_parser("merged", help="registra el merge del PR")
    m.add_argument("id")
    b = sub.add_parser("board", help="sirve el tablero en 127.0.0.1")
    b.add_argument("--puerto", type=int)
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        a = _parser().parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 1  # el 2 de argparse es «bloqueado» en este contrato
    raiz = Path.cwd()
    try:
        match a.comando:
            case "run":
                return casos_uso.run(raiz, a.spec, a.unidad, a.aprobar)
            case "status":
                return casos_uso.status(raiz, a.id)
            case "rework":
                return casos_uso.rework(raiz, a.id, a.respuesta)
            case "merged":
                return casos_uso.merged(raiz, a.id)
            case _:
                return casos_uso.board(raiz, a.puerto)
    except (ConfiguracionInvalida, TasksMdInvalido, SpecInvalida) as e:
        print(f"fabrica: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
