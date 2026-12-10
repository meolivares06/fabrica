"""Doble de `claude -p --output-format stream-json`.

Sigue el guion JSON de `$FABRICA_GUION_CLAUDE` dentro del directorio actual (todas las claves son
opcionales):

    {"archivos": {"ruta": "contenido"},                       # se escriben sin commit
     "commits": [{"mensaje": "...", "archivos": {...}}],      # un commit por elemento
     "comandos": [["git", "push"]],                           # su código de salida va al registro
     "informe": {"ruta": "informe.json", "contenido": {...}},
     "registro": "ruta.json",                                 # argv, entorno y códigos
     "consumo": {"tokens_entrada": 0, "tokens_salida": 0, "tokens_cache": 0, "costo_usd": 0.0},
     "sesion": "sesion-falsa", "texto_final": "listo", "error": "mensaje o null"}

Emite líneas stream-json y termina con un evento `result`. Solo usa la biblioteca estándar.
"""

import json
import os
import subprocess
import sys
from pathlib import Path


def _escribir(cwd: Path, archivos: dict[str, str]) -> None:
    for rel, contenido in archivos.items():
        (cwd / rel).parent.mkdir(parents=True, exist_ok=True)
        (cwd / rel).write_text(contenido, encoding="utf-8")


def _emitir(evento: dict[str, object]) -> None:
    print(json.dumps(evento, ensure_ascii=False), flush=True)


def main() -> int:
    # como el comando real, siempre UTF-8 (en Windows un pipe usaría cp1252)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    guion = json.loads(Path(os.environ["FABRICA_GUION_CLAUDE"]).read_text(encoding="utf-8"))
    cwd = Path.cwd()
    sesion = guion.get("sesion", "sesion-falsa")
    texto = guion.get("texto_final", "listo")
    error = guion.get("error")
    _emitir({"type": "system", "subtype": "init", "session_id": sesion, "cwd": str(cwd)})

    _escribir(cwd, guion.get("archivos", {}))
    for c in guion.get("commits", []):
        _escribir(cwd, c["archivos"])
        subprocess.run(["git", "add", "-A"], cwd=cwd, check=True)
        subprocess.run(["git", "commit", "-q", "-m", c["mensaje"]], cwd=cwd, check=True)
    codigos = [
        subprocess.run(c, cwd=cwd, capture_output=True).returncode
        for c in guion.get("comandos", [])
    ]
    if "registro" in guion:
        secreto = ("TOKEN", "SECRET", "KEY")
        registro = {
            "argv": sys.argv[1:],
            "variables": sorted(os.environ),
            # los valores que podrían ser secretos no se escriben a disco
            "entorno": {k: v for k, v in os.environ.items() if not any(s in k for s in secreto)},
            "comandos": codigos,
        }
        Path(guion["registro"]).write_text(json.dumps(registro), encoding="utf-8")
    if "informe" in guion:
        informe = cwd / guion["informe"]["ruta"]
        informe.parent.mkdir(parents=True, exist_ok=True)
        informe.write_text(json.dumps(guion["informe"]["contenido"]), encoding="utf-8")

    _emitir({"type": "assistant", "message": {"content": [{"type": "text", "text": texto}]}})
    consumo = guion.get("consumo", {})
    _emitir(
        {
            "type": "result",
            "subtype": "error_during_execution" if error else "success",
            "is_error": bool(error),
            "session_id": sesion,
            "result": error or texto,
            "duration_ms": 1200,
            "total_cost_usd": consumo.get("costo_usd", 0.0),
            "usage": {
                "input_tokens": consumo.get("tokens_entrada", 0),
                "output_tokens": consumo.get("tokens_salida", 0),
                "cache_read_input_tokens": consumo.get("tokens_cache", 0),
            },
        }
    )
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
