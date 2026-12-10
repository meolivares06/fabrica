"""Doble de `gh`: `pr list/create/comment/ready/view` y `api .../issues/<n>/comments`.

Guarda el estado en el JSON de `$FABRICA_ESTADO_GH`:

    {"prs": [{"number", "url", "headRefName", "baseRefName", "title", "body", "isDraft",
              "state": "OPEN" | "MERGED" | "CLOSED"}],
     "comentarios": {"<n>": [{"id", "body"}]}}

Una prueba simula un merge o un cierre editando `state` en ese archivo.
Solo usa la biblioteca estándar.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

URL = "https://github.com/dueno/proyecto"


def _cargar(ruta: Path) -> dict[str, Any]:
    if ruta.is_file():
        estado: dict[str, Any] = json.loads(ruta.read_text(encoding="utf-8"))
        return estado
    return {"prs": [], "comentarios": {}}


def _pr(estado: dict[str, Any], numero: str) -> dict[str, Any]:
    for pr in estado["prs"]:
        if str(pr["number"]) == numero:
            return dict(pr)
    sys.exit(f"no pull requests found for {numero}")


def _campos(pr: dict[str, Any], json_: str | None) -> dict[str, Any]:
    return {k: pr.get(k) for k in json_.split(",")} if json_ else pr


def main(argv: list[str]) -> int:
    # como el comando real, siempre UTF-8 (en Windows un pipe usaría cp1252)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ruta = Path(os.environ["FABRICA_ESTADO_GH"])
    estado = _cargar(ruta)
    p = argparse.ArgumentParser(prog="gh")
    p.add_argument("grupo")
    p.add_argument("accion")
    p.add_argument("objetivo", nargs="?")
    for opcion in (
        "--head",
        "--base",
        "--title",
        "--body",
        "--body-file",
        "--json",
        "--state",
        "-X",
    ):
        p.add_argument(opcion)
    p.add_argument("--draft", action="store_true")
    p.add_argument("--paginate", action="store_true")
    a, _ = p.parse_known_args(argv)
    if a.body_file == "-":
        a.body = sys.stdin.read()

    if a.grupo == "api":
        m = re.search(r"/issues/(\d+)/comments$", a.accion)
        if not m:
            sys.exit(f"gh_falso: api no simulada: {a.accion}")
        print(json.dumps(estado["comentarios"].get(m.group(1), [])))
        return 0
    if a.grupo != "pr":
        sys.exit(f"gh_falso: comando no simulado: {a.grupo}")

    match a.accion:
        case "list":
            prs = [pr for pr in estado["prs"] if a.head in (None, pr["headRefName"])]
            if a.state != "all":
                prs = [pr for pr in prs if pr["state"] == "OPEN"]
            print(json.dumps([_campos(pr, a.json) for pr in prs]))
        case "create":
            if any(pr["headRefName"] == a.head and pr["state"] == "OPEN" for pr in estado["prs"]):
                sys.exit(f'a pull request for branch "{a.head}" already exists')
            n = len(estado["prs"]) + 1
            pr = {
                "number": n,
                "url": f"{URL}/pull/{n}",
                "headRefName": a.head,
                "baseRefName": a.base,
                "title": a.title,
                "body": a.body,
                "isDraft": a.draft,
                "state": "OPEN",
            }
            estado["prs"].append(pr)
            print(pr["url"])
        case "comment":
            _pr(estado, a.objetivo)
            lista = estado["comentarios"].setdefault(a.objetivo, [])
            lista.append({"id": sum(map(len, estado["comentarios"].values())), "body": a.body})
            print(f"{URL}/pull/{a.objetivo}#issuecomment-{lista[-1]['id']}")
        case "ready":
            pr = _pr(estado, a.objetivo)
            for original in estado["prs"]:
                if original["number"] == pr["number"]:
                    original["isDraft"] = False
        case "view":
            print(json.dumps(_campos(_pr(estado, a.objetivo), a.json)))
        case _:
            sys.exit(f"gh_falso: pr {a.accion} no simulado")
    ruta.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
