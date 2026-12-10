"""Batería de contrato de `Agente` (contracts/puertos.md, research.md R-3).

Una implementación nueva hereda `ContratoAgente` y define los fixtures `agente` y `guion`
(una función que fija lo que hará el doble del agente; ver tests/fakes/claude_falso.py).
"""

import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica.puertos import Agente, PedidoAgente

from ..fakes.repos import crear_repos

Guion = Callable[[dict[str, Any]], None]


def pedido(cwd: Path, **cambios: Any) -> PedidoAgente:
    datos: dict[str, Any] = {
        "rol": "builder",
        "modelo": "modelo-de-prueba",
        "prompt": "hacé T001",
        "cwd": cwd,
    }
    return PedidoAgente(**{**datos, **cambios})


class ContratoAgente:
    def test_corre_sin_credenciales_del_host(
        self, agente: Agente, guion: Guion, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for var in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "MI_SECRET", "AWS_KEY"):
            monkeypatch.setenv(var, "secreto")
        registro = tmp_path / "registro.json"
        guion(
            {
                "registro": str(registro),
                "comandos": [["git", "config", "--get", "credential.helper"]],
            }
        )
        r = agente.ejecutar(pedido(tmp_path), tmp_path / "agente.log")
        assert r.ok, r.error
        visto = json.loads(registro.read_text(encoding="utf-8"))
        nombres = {v.upper() for v in visto["variables"]}
        assert not nombres & {
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "GH_ENTERPRISE_TOKEN",
            "MI_SECRET",
            "AWS_KEY",
        }
        gh = Path(visto["entorno"]["GH_CONFIG_DIR"])
        assert gh.is_dir() or not gh.exists()
        assert not gh.exists() or list(gh.iterdir()) == []
        (helper,) = visto["comandos"]
        assert helper["salida"].strip() == ""

    def test_un_git_push_desde_el_agente_falla(
        self, agente: Agente, guion: Guion, tmp_path: Path
    ) -> None:
        repo = crear_repos(tmp_path).local
        registro = tmp_path / "registro.json"
        guion(
            {
                "registro": str(registro),
                "comandos": [["git", "push", "origin", "HEAD:refs/heads/otra"]],
            }
        )
        agente.ejecutar(pedido(repo), tmp_path / "agente.log")
        (push,) = json.loads(registro.read_text(encoding="utf-8"))["comandos"]
        assert push["codigo"] != 0

    def test_el_log_recibe_las_lineas_a_medida_que_llegan(
        self, agente: Agente, guion: Guion, tmp_path: Path
    ) -> None:
        log, senal = tmp_path / "agente.log", tmp_path / "visto"
        guion({"esperar": str(senal)})

        def mirar() -> None:
            limite = time.monotonic() + 5
            while time.monotonic() < limite:
                if log.exists() and '"init"' in log.read_text(encoding="utf-8"):
                    senal.touch()
                    return
                time.sleep(0.05)

        hilo = threading.Thread(target=mirar)
        hilo.start()
        r = agente.ejecutar(pedido(tmp_path), log)
        hilo.join()
        assert r.ok, r.error
        assert '"result"' in log.read_text(encoding="utf-8")

    def test_el_consumo_se_lee_del_evento_result(
        self, agente: Agente, guion: Guion, tmp_path: Path
    ) -> None:
        guion(
            {
                "sesion": "s-42",
                "texto_final": "hice T001",
                "consumo": {
                    "tokens_entrada": 120,
                    "tokens_salida": 30,
                    "tokens_cache": 7,
                    "costo_usd": 0.42,
                },
            }
        )
        r = agente.ejecutar(pedido(tmp_path), tmp_path / "agente.log")
        assert r.ok
        assert (r.sesion, r.texto_final) == ("s-42", "hice T001")
        assert (r.tokens_entrada, r.tokens_salida, r.tokens_cache) == (120, 30, 7)
        assert r.costo_usd == pytest.approx(0.42)
        assert r.duracion_s > 0

    def test_un_error_devuelve_ok_false_sin_excepcion(
        self, agente: Agente, guion: Guion, tmp_path: Path
    ) -> None:
        guion({"error": "límite de uso alcanzado"})
        r = agente.ejecutar(pedido(tmp_path), tmp_path / "agente.log")
        assert not r.ok
        assert r.error is not None and "límite de uso" in r.error
