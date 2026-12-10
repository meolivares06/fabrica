"""`RepositorioRemoto` con la CLI `gh`; cada efecto consulta antes al host (R-4, R-9).

Los cuerpos van por stdin (`--body-file -`): pueden ser largos y tener saltos de línea.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from fabrica.dominio.modelos import PR
from fabrica.puertos import ErrorRemoto, EstadoPR

ESTADOS: dict[str, EstadoPR] = {"OPEN": "abierto", "MERGED": "mergeado", "CLOSED": "cerrado"}


class GithubGh:
    def __init__(self, cwd: Path) -> None:
        self.cwd = cwd

    def _gh(self, *args: str, entrada: str | None = None) -> str:
        exe = shutil.which("gh")
        if exe is None:
            raise ErrorRemoto("no se encontró el comando gh en el PATH")
        r = subprocess.run(
            [exe, *args],
            cwd=self.cwd,
            input=entrada,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if r.returncode != 0:
            raise ErrorRemoto(f"gh {' '.join(args[:2])}: {r.stderr.strip() or r.stdout.strip()}")
        return r.stdout

    def _json(self, *args: str) -> Any:
        return json.loads(self._gh(*args))

    def buscar_pr(self, rama: str) -> PR | None:
        prs = self._json("pr", "list", "--head", rama, "--state", "open", "--json", "number,url")
        return PR(prs[0]["number"], prs[0]["url"]) if prs else None

    def abrir_pr_borrador(self, rama: str, base: str, titulo: str, cuerpo: str) -> PR:
        if pr := self.buscar_pr(rama):
            return pr
        self._gh(
            "pr", "create", "--draft", "--base", base, "--head", rama, "--title", titulo,
            "--body-file", "-", entrada=cuerpo,
        )  # fmt: skip
        pr = self.buscar_pr(rama)
        if pr is None:
            raise ErrorRemoto(f"gh pr create no dejó un PR abierto para {rama}")
        return pr

    def _comentarios(self, pr: PR) -> list[dict[str, Any]]:
        # --paginate concatena un arreglo JSON por página.
        texto = self._gh(
            "api", f"repos/{{owner}}/{{repo}}/issues/{pr.numero}/comments", "--paginate"
        )
        decodificador, res, i = json.JSONDecoder(), [], 0
        while i < len(texto.rstrip()):
            pagina, i = decodificador.raw_decode(texto, i)
            res += pagina
            while i < len(texto) and texto[i].isspace():
                i += 1
        return res

    def comentar(self, pr: PR, cuerpo: str, marcador: str) -> None:
        if any(marcador in c.get("body", "") for c in self._comentarios(pr)):
            return
        texto = cuerpo if marcador in cuerpo else f"{marcador}\n\n{cuerpo}"
        self._gh("pr", "comment", str(pr.numero), "--body-file", "-", entrada=texto)

    def marcar_listo(self, pr: PR) -> None:
        if self._json("pr", "view", str(pr.numero), "--json", "isDraft")["isDraft"]:
            self._gh("pr", "ready", str(pr.numero))

    def estado_pr(self, pr: PR) -> EstadoPR:
        return ESTADOS[self._json("pr", "view", str(pr.numero), "--json", "state")["state"]]
