import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.dominio.modelos import Bloquear, Ok, Reintentar, Respuesta
from fabrica.etapas.corregir import Corregir
from fabrica.infra import git as g
from fabrica.puertos import ContextoTrabajo

from ..conftest import Dobles
from .conftest import Proyecto, contexto, wt
from .revision import carpeta, con_cambios, con_trabajo, hallazgo

pytestmark = pytest.mark.integration

TASKS_MD = "specs/001-demo/tasks.md"
ROJO = {
    "tests/test_saludo.py": "def test_hola():\n    from app.saludo import HOLA\n    assert HOLA == 'hola'\n"
}
VERDE = {"app/saludo.py": "HOLA = 'hola'\n"}


def _commit(mensaje: str, archivos: dict[str, str]) -> dict[str, Any]:
    return {"mensaje": mensaje, "archivos": archivos}


def _ctx(hallazgos: list[dict[str, Any]], proyecto: Proyecto, ronda: int = 0) -> ContextoTrabajo:
    ctx = contexto(proyecto, "corregir")
    sha = con_cambios(ctx, {"app/saludo.py": "HOLA = 'hello'\n"})
    destino = carpeta(ctx) / f"ronda-{ronda}"
    destino.mkdir(parents=True)
    (destino / "hallazgos.json").write_text(json.dumps(hallazgos), encoding="utf-8")
    return con_trabajo(ctx, ronda=ronda, sha_revisado=sha)


def _correr(
    ctx: ContextoTrabajo, dobles: Dobles, tmp_path: Path, **guion: Any
) -> tuple[Any, dict[str, Any] | None]:
    registro = tmp_path / "registro.json"
    informe = carpeta(ctx) / f"ronda-{ctx.trabajo.ronda}" / "informe.json"
    por_defecto = {"informe": {"ruta": str(informe), "contenido": {"estado": "hecho"}}}
    dobles.guion_claude.write_text(
        json.dumps({"registro": str(registro), **por_defecto, **guion}), encoding="utf-8"
    )
    r = Corregir().ejecutar(ctx)
    return r, json.loads(registro.read_text("utf-8")) if registro.exists() else None


def test_sin_p1_ni_p2_abiertos_no_llama_al_builder(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1", "P3"), hallazgo("G-2", "P1", estado="resuelto")], proyecto)
    r, visto = _correr(ctx, dobles, tmp_path)
    assert r == Ok()
    assert visto is None


def test_con_hallazgos_llama_al_builder_con_ellos_y_vuelve_a_verificar(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx(
        [hallazgo("G-1", "P1"), hallazgo("G-2", "P3", descripcion="NOMBRE-POCO-CLARO")], proyecto
    )
    commits = [_commit("test: hola\n\nTDD: rojo", ROJO), _commit("fix: hola\n\nTDD: verde", VERDE)]
    r, visto = _correr(ctx, dobles, tmp_path, commits=commits)
    assert r == Reintentar(volver_a="verificar", motivo=r.motivo)  # type: ignore[union-attr]
    assert visto is not None
    prompt, argv = visto["stdin"], visto["argv"]
    assert "G-1" in prompt and "FR-001 pide «hola» en minúsculas." in prompt
    assert "HOLA = 'hello'" in prompt  # la cita
    assert "NOMBRE-POCO-CLARO" not in prompt  # un P3 no bloquea
    assert "Instrucciones del proyecto: usa snake_case." in prompt
    assert argv[argv.index("--model") + 1] == "modelo-builder"
    assert "Bash(git push:*)" in argv[argv.index("--disallowedTools") + 1]


def test_un_hallazgo_con_tdd_exige_rojo_y_luego_verde(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1", requiere_tdd=True)], proyecto)
    r, _ = _correr(ctx, dobles, tmp_path, commits=[_commit("fix: hola\n\nTDD: verde", VERDE)])
    assert isinstance(r, Reintentar)
    assert r.volver_a == "corregir"
    assert "G-1" in r.motivo and "rojo" in r.motivo


def test_un_hallazgo_sin_tdd_acepta_un_verde(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1", requiere_tdd=False)], proyecto)
    r, _ = _correr(ctx, dobles, tmp_path, commits=[_commit("fix: hola\n\nTDD: verde", VERDE)])
    assert isinstance(r, Reintentar) and r.volver_a == "verificar"


def test_un_hallazgo_sin_tdd_acepta_un_commit_exento(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1", requiere_tdd=False)], proyecto)
    exento = _commit("docs: nota", {TASKS_MD: "# Tasks: Demo\n\n- [X] T001 Crear el proyecto\n"})
    r, _ = _correr(ctx, dobles, tmp_path, commits=[exento])
    assert isinstance(r, Reintentar) and r.volver_a == "verificar"


def test_sin_commits_nuevos_no_hay_correccion(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1")], proyecto)
    r, _ = _correr(ctx, dobles, tmp_path)
    assert isinstance(r, Reintentar) and r.volver_a == "corregir"
    assert "commits" in r.motivo
    assert g.sha(wt(ctx)) == ctx.trabajo.sha_revisado


def test_al_superar_el_tope_de_rondas_bloquea_con_los_hallazgos_abiertos(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1"), hallazgo("G-2", "P2")], proyecto, ronda=2)  # tope por defecto: 2
    r, visto = _correr(ctx, dobles, tmp_path)
    assert isinstance(r, Bloquear)
    assert "G-1" in r.motivo and "G-2" in r.motivo
    assert visto is None


def test_un_informe_bloqueado_del_builder_bloquea_con_la_pregunta(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1")], proyecto)
    informe = {"ruta": str(carpeta(ctx) / "ronda-0" / "informe.json")}
    pregunta = "¿«hola» lleva signos de exclamación?"
    r, _ = _correr(
        ctx,
        dobles,
        tmp_path,
        informe={**informe, "contenido": {"estado": "bloqueado", "pregunta": pregunta}},
    )
    assert isinstance(r, Bloquear) and r.pregunta == pregunta


def test_registra_el_consumo_del_builder_en_la_correccion(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = _ctx([hallazgo("G-1")], proyecto)
    consumo = {"tokens_entrada": 11, "tokens_salida": 3, "tokens_cache": 1, "costo_usd": 0.1}
    _correr(ctx, dobles, tmp_path, consumo=consumo)
    (linea,) = (carpeta(ctx) / "consumo.jsonl").read_text(encoding="utf-8").splitlines()
    registro = json.loads(linea)
    assert (registro["rol"], registro["modelo"], registro["etapa"]) == (
        "builder",
        "modelo-builder",
        "corregir",
    )
    assert registro["tokens_entrada"] == 11


def test_las_respuestas_de_la_persona_llegan_al_builder_de_la_correccion(
    proyecto: Proyecto, dobles: Dobles, tmp_path: Path
) -> None:
    ctx = con_trabajo(
        _ctx([hallazgo("G-1")], proyecto),
        respuestas=(Respuesta("usa la fecha de creación", "2026-12-11T00:00:00Z"),),
    )
    _, visto = _correr(ctx, dobles, tmp_path)
    assert visto is not None
    assert "usa la fecha de creación" in visto["stdin"]
