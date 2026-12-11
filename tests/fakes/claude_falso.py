"""Doble de `claude -p --output-format stream-json`.

Sigue el guion JSON de `$FABRICA_GUION_CLAUDE` (o una lista de guiones, uno por llamada) dentro
del directorio actual (todas las claves son
opcionales):

    {"archivos": {"ruta": "contenido"},                       # se escriben sin commit
     "commits": [{"mensaje": "...", "archivos": {...}}],      # un commit por elemento
     "comandos": [["git", "push"]],                           # código y salida van al registro
     "esperar": "ruta",              # tras el evento init, espera (hasta 5 s) a que exista
     "informe": {"ruta": "informe.json", "contenido": {...}},
     "registro": "ruta.json",                       # argv, stdin, entorno y comandos
     "consumo": {"tokens_entrada": 0, "tokens_salida": 0, "tokens_cache": 0, "costo_usd": 0.0},
     "sesion": "sesion-falsa", "texto_final": "listo", "error": "mensaje o null"}

Emite líneas stream-json y termina con un evento `result`. Solo usa la biblioteca estándar.
"""

import json
import os
import subprocess
import sys
import time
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
    sys.stdin.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    entrada = sys.stdin.read() if not sys.stdin.isatty() else ""
    ruta_guion = Path(os.environ["FABRICA_GUION_CLAUDE"])
    guion = json.loads(ruta_guion.read_text(encoding="utf-8"))
    if isinstance(
        guion, list
    ):  # una lista de guiones: la llamada n usa el n-ésimo (el último repite)
        contador = ruta_guion.with_name(ruta_guion.name + ".llamadas")
        n = int(contador.read_text()) if contador.exists() else 0
        contador.write_text(str(n + 1))
        guion = guion[min(n, len(guion) - 1)]
    cwd = Path.cwd()
    sesion = guion.get("sesion", "sesion-falsa")
    texto = guion.get("texto_final", "listo")
    error = guion.get("error")
    _emitir({"type": "system", "subtype": "init", "session_id": sesion, "cwd": str(cwd)})
    if "esperar" in guion:
        limite = time.monotonic() + 5
        while not Path(guion["esperar"]).exists():
            if time.monotonic() > limite:
                print("claude_falso: nadie leyó el log en vivo", file=sys.stderr)
                return 9
            time.sleep(0.05)

    _escribir(cwd, guion.get("archivos", {}))
    for c in guion.get("commits", []):
        _escribir(cwd, c["archivos"])
        subprocess.run(["git", "add", "-A"], cwd=cwd, check=True)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=cwd).returncode == 0:
            continue  # un reintento repite el guion: no hay nada nuevo que confirmar
        subprocess.run(["git", "commit", "-q", "-m", c["mensaje"]], cwd=cwd, check=True)
    comandos = []
    for c in guion.get("comandos", []):
        r = subprocess.run(c, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
        comandos.append({"codigo": r.returncode, "salida": r.stdout + r.stderr})
    if "registro" in guion:
        secreto = ("TOKEN", "SECRET", "KEY")
        registro = {
            "argv": sys.argv[1:],
            "stdin": entrada,
            "variables": sorted(os.environ),
            # los valores que podrían ser secretos no se escriben a disco
            "entorno": {k: v for k, v in os.environ.items() if not any(s in k for s in secreto)},
            "comandos": comandos,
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
