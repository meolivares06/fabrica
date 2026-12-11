"""git local con `subprocess` y listas de argumentos, sin shell (R-4). No es un puerto."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


class ErrorGit(Exception):
    pass


@dataclass(frozen=True)
class Commit:
    sha: str
    mensaje: str
    archivos: tuple[str, ...]
    trailers: dict[str, str]


def _correr(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=cwd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _git(cwd: Path, *args: str) -> str:
    r = _correr(cwd, *args)
    if r.returncode != 0:
        raise ErrorGit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def sha(cwd: Path, ref: str = "HEAD") -> str:
    return _git(cwd, "rev-parse", ref).strip()


def fetch(cwd: Path, rama: str) -> None:
    _git(cwd, "fetch", "-q", "origin", rama)


def crear_worktree(repo: Path, ruta: Path, rama: str, base: str) -> str:
    """Crea la rama desde `origin/<base>` actualizado y devuelve el SHA de partida."""
    _git(repo, "fetch", "-q", "origin", base)
    _git(repo, "worktree", "add", "-q", "-b", rama, str(ruta), f"origin/{base}")
    return sha(ruta)


def eliminar_worktree(repo: Path, ruta: Path) -> None:
    _git(repo, "worktree", "remove", "--force", str(ruta))


def pendientes(cwd: Path) -> list[str]:
    """Cambios sin commit, uno por línea de `git status --porcelain`."""
    return _git(cwd, "status", "--porcelain", "--untracked-files=all").splitlines()


def estado_limpio(cwd: Path) -> bool:
    return not pendientes(cwd)


def commits_desde(cwd: Path, desde: str) -> list[Commit]:
    """Commits de `desde..HEAD`, del más viejo al más nuevo."""
    res = []
    for s in _git(cwd, "rev-list", "--reverse", f"{desde}..HEAD").split():
        mensaje, trailers = _git(
            cwd, "show", "-s", "--format=%B%x00%(trailers:only,unfold)", s
        ).split("\0")
        archivos = _git(cwd, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", s)
        res.append(
            Commit(
                sha=s,
                mensaje=mensaje.strip(),
                archivos=tuple(archivos.split("\n")[:-1]),
                trailers=dict(
                    linea.split(": ", 1) for linea in trailers.splitlines() if ": " in linea
                ),
            )
        )
    return res


def diff(cwd: Path, desde: str, hasta: str = "HEAD", contexto: int | None = None) -> str:
    extra = [] if contexto is None else [f"-U{contexto}"]
    return _git(cwd, "diff", *extra, desde, hasta)


def show(cwd: Path, sha: str, archivo: str) -> str | None:
    """Contenido de `archivo` en `sha`, o None si no existía."""
    r = _correr(cwd, "show", f"{sha}:{archivo}")
    return r.stdout if r.returncode == 0 else None


def checkout_detach(cwd: Path, sha: str) -> None:
    _git(cwd, "checkout", "-q", "--detach", sha)


def checkout(cwd: Path, rama: str) -> None:
    _git(cwd, "checkout", "-q", rama)


def conflictos(cwd: Path, base: str) -> list[str]:
    """Archivos en conflicto entre HEAD y `origin/<base>` actualizado, sin tocar el worktree."""
    _git(cwd, "fetch", "-q", "origin", base)
    r = _correr(
        cwd, "merge-tree", "--write-tree", "--name-only", "--no-messages", "HEAD", f"origin/{base}"
    )
    if r.returncode == 0:
        return []
    if r.returncode == 1:
        return [linea for linea in r.stdout.splitlines()[1:] if linea]
    raise ErrorGit(f"git merge-tree: {r.stderr.strip()}")


def push(cwd: Path, rama: str) -> None:
    """Sin `--force`: si el remoto rechaza, se lanza `ErrorGit` y no se reescribe historia."""
    _git(cwd, "push", "-q", "-u", "origin", rama)
