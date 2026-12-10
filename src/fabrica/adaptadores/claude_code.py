"""`Agente` con Claude Code: `claude -p` en stream-json y entorno sin credenciales (R-2, R-3)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from fabrica.puertos import PedidoAgente, RespuestaAgente

SENSIBLES = ("TOKEN", "SECRET", "KEY")
# Lo que la CLI del agente necesita para autenticarse con Anthropic.
PERMITIDAS = {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"}


def entorno_agente(base: Mapping[str, str], gh_vacio: Path) -> dict[str, str]:
    """Sin credenciales del host: `gh` sin sesión y `git push` imposible (FR-011, FR-043).

    shortcut: el agente corre con el mismo usuario del sistema y podría leer archivos de
    credenciales del disco; aislarlo del todo exige un contenedor (otra implementación del puerto).
    """
    env = {
        k: v
        for k, v in base.items()
        if k.upper() in PERMITIDAS
        or not (any(s in k.upper() for s in SENSIBLES) or k.upper().startswith("GIT_CONFIG"))
    }
    env.update(
        GH_CONFIG_DIR=str(gh_vacio),
        GIT_TERMINAL_PROMPT="0",
        GIT_CONFIG_COUNT="2",
        GIT_CONFIG_KEY_0="credential.helper",
        GIT_CONFIG_VALUE_0="",
        # Con prefijo vacío, todo push va a un protocolo inexistente; fetch sigue funcionando.
        GIT_CONFIG_KEY_1="url.fabrica-sin-push://.pushInsteadOf",
        GIT_CONFIG_VALUE_1="",
    )
    return env


def _argv(exe: str, p: PedidoAgente) -> list[str]:
    argv = [exe, "-p", "--output-format", "stream-json", "--verbose", "--model", p.modelo]
    if p.prompt_sistema:
        argv += ["--append-system-prompt-file", str(p.prompt_sistema)]
    for d in p.dirs_extra:
        argv += ["--add-dir", str(d)]
    if p.herramientas_permitidas:
        argv += ["--allowedTools", ",".join(p.herramientas_permitidas)]
    if p.herramientas_denegadas:
        argv += ["--disallowedTools", ",".join(p.herramientas_denegadas)]
    if p.sesion_a_retomar:
        argv += ["--resume", p.sesion_a_retomar]
    return argv


def _fallo(error: str, inicio: float) -> RespuestaAgente:
    return RespuestaAgente(False, None, "", 0, 0, 0, 0.0, time.monotonic() - inicio, error)


class ClaudeCode:
    def ejecutar(self, pedido: PedidoAgente, log: Path) -> RespuestaAgente:
        inicio = time.monotonic()
        exe = shutil.which("claude")
        if exe is None:
            return _fallo("no se encontró el comando claude en el PATH", inicio)
        log.parent.mkdir(parents=True, exist_ok=True)
        resultado: dict[str, Any] | None = None
        with (
            tempfile.TemporaryDirectory(prefix="fabrica-gh-") as gh_vacio,
            log.open("a", encoding="utf-8") as f,
        ):
            p = subprocess.Popen(
                _argv(exe, pedido),
                cwd=pedido.cwd,
                env=entorno_agente(os.environ, Path(gh_vacio)),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert p.stdin is not None and p.stdout is not None
            # El prompt va por stdin: puede superar el largo máximo de una línea de comandos.
            p.stdin.write(pedido.prompt)
            p.stdin.close()
            for linea in p.stdout:
                f.write(linea)
                f.flush()
                try:
                    evento = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(evento, dict) and evento.get("type") == "result":
                    resultado = evento
            codigo = p.wait()
        if resultado is None:
            return _fallo(f"claude terminó con código {codigo} sin evento result", inicio)
        uso = resultado.get("usage") or {}
        ok = codigo == 0 and not resultado.get("is_error")
        texto = str(resultado.get("result") or "")
        return RespuestaAgente(
            ok=ok,
            sesion=resultado.get("session_id"),
            texto_final=texto,
            tokens_entrada=int(uso.get("input_tokens", 0)),
            tokens_salida=int(uso.get("output_tokens", 0)),
            tokens_cache=int(uso.get("cache_read_input_tokens", 0))
            + int(uso.get("cache_creation_input_tokens", 0)),
            costo_usd=float(resultado.get("total_cost_usd") or 0.0),
            duracion_s=float(resultado.get("duration_ms") or 0) / 1000,
            error=None if ok else (texto or f"claude terminó con código {codigo}"),
        )
