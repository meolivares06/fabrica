"""Instala un script de Python como comando del PATH (`<nombre>` en POSIX, `<nombre>.cmd` en Windows)."""

import sys
from pathlib import Path


def instalar(carpeta: Path, nombre: str, script: str) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    (carpeta / f"{nombre}.cmd").write_text(f'@"{py}" "{script}" %*\r\n', encoding="utf-8")
    sh = carpeta / nombre
    sh.write_text(f'#!/bin/sh\nexec "{py}" "{script}" "$@"\n', encoding="utf-8")
    sh.chmod(0o755)
