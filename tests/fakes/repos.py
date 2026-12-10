"""Repos git temporales para pruebas de integración: un remoto bare y un clon con la rama base."""

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Repos:
    remoto: Path
    local: Path
    base: str


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return r.stdout.strip()


def commit(repo: Path, archivos: dict[str, str], mensaje: str) -> str:
    """Escribe los archivos, hace commit con todo y devuelve el SHA."""
    for rel, contenido in archivos.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(contenido, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", mensaje)
    return git(repo, "rev-parse", "HEAD")


def crear_repos(tmp: Path, base: str = "main") -> Repos:
    remoto, local = tmp / "remoto.git", tmp / "local"
    git(tmp, "init", "-q", "--bare", "-b", base, str(remoto))
    git(tmp, "init", "-q", "-b", base, str(local))
    for clave, valor in (
        ("user.name", "Fabrica Pruebas"),
        ("user.email", "pruebas@fabrica.invalid"),
        ("commit.gpgsign", "false"),
        ("core.autocrlf", "false"),
    ):
        git(local, "config", clave, valor)
    commit(local, {"README.md": "# demo\n"}, "docs: readme")
    commit(local, {"src/app.py": "x = 1\n"}, "feat: app")
    git(local, "remote", "add", "origin", str(remoto))
    git(local, "push", "-q", "-u", "origin", base)
    return Repos(remoto=remoto, local=local, base=base)
