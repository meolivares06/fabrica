import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.dominio.eventos import Evento
from fabrica.dominio.modelos import Bloquear, Ok, Reintentar
from fabrica.etapas.construir import Construir
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from .conftest import Proyecto, contexto

pytestmark = pytest.mark.integration


def _correr(
    ctx: ContextoTrabajo, dobles: Dobles, tmp_path: Path, **guion: Any
) -> tuple[Any, dict[str, Any]]:
    registro = tmp_path / "registro.json"
    dobles.guion_claude.write_text(
        json.dumps({"registro": str(registro), **guion}), encoding="utf-8"
    )
    r = Construir().ejecutar(ctx)
    return r, json.loads(registro.read_text(encoding="utf-8"))


def _informe(ctx: ContextoTrabajo, contenido: dict[str, Any]) -> dict[str, Any]:
    ruta = ctx.almacen.carpeta(ctx.trabajo.id) / "ronda-0" / "informe.json"
    return {"informe": {"ruta": str(ruta), "contenido": contenido}}


def test_arma_el_pedido_del_builder(proyecto: Proyecto, dobles: Dobles, tmp_path: Path) -> None:
    ctx = contexto(proyecto, "construir")
    r, visto = _correr(
        ctx, dobles, tmp_path, **_informe(ctx, {"estado": "hecho", "tareas": ["T002", "T003"]})
    )
    assert r == Ok()
    prompt = visto["stdin"]
    for esperado in (
        "T002 [US1] Prueba del saludo en tests/test_saludo.py (FR-001)",
        "T003 [US1] Implementar el saludo en app/saludo.py (FR-001)",
        "La persona pide un saludo y la app responde «hola»",  # sección de la historia
        "Nombre vacío: saluda sin nombre.",  # casos límite
        "**FR-001**: La app MUST responder «hola»\n  en minúsculas.",  # requisito citado completo
        "specs/001-demo/plan.md",
        "Instrucciones del proyecto: usa snake_case.",
        "Estándar: funciones cortas.",
        "-m pytest -p no:cacheprovider {archivos}",
        str(ctx.almacen.carpeta(ctx.trabajo.id) / "ronda-0" / "informe.json"),
    ):
        assert esperado in prompt, esperado
    assert "T004" not in prompt and "La app se despide" not in prompt

    argv = visto["argv"]
    assert argv[argv.index("--model") + 1] == "modelo-builder"
    assert Path(argv[argv.index("--append-system-prompt-file") + 1]).name == "builder.md"
    assert argv[argv.index("--add-dir") + 1] == str(ctx.almacen.carpeta(ctx.trabajo.id) / "ronda-0")
    denegadas = argv[argv.index("--disallowedTools") + 1]
    assert "Bash(git push:*)" in denegadas and "Bash(gh:*)" in denegadas
    assert "-m pytest -p no:cacheprovider:*)" in argv[argv.index("--allowedTools") + 1]


def test_registra_consumo_y_eventos_del_agente(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = contexto(proyecto, "construir")
    consumo = {"tokens_entrada": 100, "tokens_salida": 20, "tokens_cache": 5, "costo_usd": 0.3}
    _correr(
        ctx,
        dobles,
        tmp_path,
        consumo=consumo,
        sesion="s-9",
        **_informe(ctx, {"estado": "hecho", "tareas": []}),
    )
    carpeta = ctx.almacen.carpeta(ctx.trabajo.id)
    (linea,) = (carpeta / "consumo.jsonl").read_text(encoding="utf-8").splitlines()
    registro = json.loads(linea)
    assert (registro["rol"], registro["modelo"], registro["etapa"], registro["bloque"]) == (
        "builder",
        "modelo-builder",
        "construir",
        1,
    )
    assert (registro["tokens_entrada"], registro["costo_usd"], registro["sesion"]) == (
        100,
        0.3,
        "s-9",
    )
    eventos = list(ctx.almacen.eventos(ctx.trabajo.id))
    assert [e.tipo for e in eventos] == ["agente_iniciado", "agente_terminado"]
    assert eventos[0].datos["log"] == "logs/construir-1.log"
    assert (eventos[1].datos["ok"], eventos[1].datos["tokens_salida"]) == (True, 20)
    assert '"result"' in (carpeta / "logs" / "construir-1.log").read_text(encoding="utf-8")


def test_informe_bloqueado_devuelve_bloquear_con_la_pregunta(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = contexto(proyecto, "construir")
    pregunta = "¿El saludo lleva el nombre? FR-001 no lo dice."
    r, _ = _correr(
        ctx, dobles, tmp_path, **_informe(ctx, {"estado": "bloqueado", "pregunta": pregunta})
    )
    assert isinstance(r, Bloquear)
    assert r.pregunta == pregunta


@pytest.mark.parametrize(
    ("guion", "en_motivo"),
    [
        ({}, "informe.json"),
        ({"informe_invalido": True}, "informe.json"),
        ({"error": "límite de uso alcanzado"}, "límite de uso"),
    ],
    ids=["sin informe", "informe invalido", "error del agente"],
)
def test_un_intento_fallido_vuelve_a_construir(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path, guion: dict[str, Any], en_motivo: str
) -> None:
    ctx = contexto(proyecto, "construir")
    if guion.pop("informe_invalido", False):
        guion.update(_informe(ctx, {"estado": "terminado"}))
    r, _ = _correr(ctx, dobles, tmp_path, **guion)
    assert isinstance(r, Reintentar)
    assert r.volver_a == "construir"
    assert en_motivo in r.motivo


def test_un_reintento_lleva_el_diagnostico_anterior(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = contexto(proyecto, "construir")
    id = ctx.trabajo.id
    ctx.bus.publicar(Evento.nuevo("etapa_terminada", id, etapa="construir", resultado="ok"))
    ctx.bus.publicar(
        Evento.nuevo(
            "etapa_terminada",
            id,
            etapa="gate",
            resultado="reintentar",
            motivo="lint falló: E501 en app/saludo.py",
            volver_a="construir",
        )
    )
    _, visto = _correr(ctx, dobles, tmp_path, **_informe(ctx, {"estado": "hecho", "tareas": []}))
    assert "lint falló: E501 en app/saludo.py" in visto["stdin"]
