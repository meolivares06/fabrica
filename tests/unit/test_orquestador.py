from dataclasses import dataclass, field
from pathlib import Path

import pytest

from fabrica.adaptadores.almacen_json import AlmacenJson
from fabrica.adaptadores.bus_memoria import BusMemoria
from fabrica.aplicacion.orquestador import recorrer
from fabrica.config import cargar
from fabrica.dominio.modelos import Bloque, Bloquear, Ok, Reintentar, ResultadoEtapa, Trabajo
from fabrica.puertos import ContextoTrabajo

from .conftest import ETAPAS


@dataclass
class Falsa:
    """Devuelve sus resultados en orden (después, Ok) y anota cada llamada en `registro`."""

    nombre: str
    registro: list[str]
    resultados: list[ResultadoEtapa] = field(default_factory=list)
    vistos: list[Trabajo] = field(default_factory=list)

    def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
        self.registro.append(self.nombre)
        self.vistos.append(ctx.trabajo)
        return self.resultados.pop(0) if self.resultados else Ok()


@pytest.fixture
def almacen(tmp_path: Path) -> AlmacenJson:
    return AlmacenJson(tmp_path / "estado")


def _ctx(proyecto: Path, almacen: AlmacenJson, pipeline: tuple[str, ...]) -> ContextoTrabajo:
    config = cargar(proyecto, etapas=ETAPAS, entorno={})  # topes: 3 intentos, 2 rondas
    t = Trabajo.nuevo("001", "US1", Bloque.nuevo("001", "US1", 1, ("T001",)), pipeline)
    return ContextoTrabajo(
        trabajo=t,
        config=config,
        unidad=None,  # type: ignore[arg-type]
        agente=None,  # type: ignore[arg-type]
        remoto=None,  # type: ignore[arg-type]
        gate=None,  # type: ignore[arg-type]
        almacen=almacen,
        bus=BusMemoria(almacen),
    )


def _etapas(
    registro: list[str], *nombres: str, **resultados: list[ResultadoEtapa]
) -> dict[str, Falsa]:
    return {n: Falsa(n, registro, list(resultados.get(n, []))) for n in nombres}


def _tipos(almacen: AlmacenJson, id: str = "001-US1-b1") -> list[str]:
    return [e.tipo for e in almacen.eventos(id)]


def test_recorre_el_pipeline_en_orden(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("construir", "verificar", "gate")
    t = recorrer(_ctx(proyecto, almacen, pipeline), _etapas(reg, *pipeline))
    assert reg == ["construir", "verificar", "gate"]
    assert t.bloqueo is None
    assert {n: e.resultado for n, e in t.etapas.items()} == dict.fromkeys(pipeline, "ok")
    assert almacen.cargar(t.id) == t


def test_reintentar_vuelve_a_la_etapa_indicada(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("construir", "verificar", "gate")
    etapas = _etapas(reg, *pipeline, gate=[Reintentar("construir", "lint rojo")])
    t = recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert reg == ["construir", "verificar", "gate", "construir", "verificar", "gate"]
    assert t.intentos_construccion == 2
    assert t.etapas["gate"].intento == 2


def test_bloquea_al_superar_los_intentos_de_construccion(
    proyecto: Path, almacen: AlmacenJson
) -> None:
    reg: list[str] = []
    pipeline = ("construir", "gate")
    etapas = _etapas(reg, *pipeline, gate=[Reintentar("construir", "rojo")] * 5)
    t = recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert reg.count("construir") == 3
    assert t.intentos_construccion == 3
    assert t.bloqueo is not None and t.bloqueo.etapa == "construir"
    assert "intentos" in t.bloqueo.motivo
    assert t.bloque.estado == "bloqueado"
    assert _tipos(almacen)[-1] == "bloqueado"


def test_bloquea_al_superar_las_rondas_de_correccion(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("verificar", "revisar", "corregir", "listo")
    etapas = _etapas(reg, *pipeline, corregir=[Reintentar("verificar", "hallazgos")] * 5)
    t = recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert t.ronda == 2
    assert [tr.ronda for tr in etapas["revisar"].vistos] == [0, 1, 2]
    assert "listo" not in reg
    assert t.bloqueo is not None and t.bloqueo.etapa == "corregir"
    assert "rondas" in t.bloqueo.motivo


def test_bloquear_registra_el_bloqueo_y_detiene(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("construir", "verificar", "gate")
    etapas = _etapas(reg, *pipeline, verificar=[Bloquear("falta definición", "¿fecha o nombre?")])
    t = recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert reg == ["construir", "verificar"]
    assert t.bloqueo is not None
    assert (t.bloqueo.motivo, t.bloqueo.pregunta, t.bloqueo.etapa) == (
        "falta definición",
        "¿fecha o nombre?",
        "verificar",
    )
    assert t.etapa_actual == "verificar"
    assert almacen.cargar(t.id) == t
    ultimo = list(almacen.eventos(t.id))[-1]
    assert (ultimo.tipo, ultimo.datos["pregunta"]) == ("bloqueado", "¿fecha o nombre?")


def test_guarda_job_json_tras_cada_etapa(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    guardados: list[str] = []

    @dataclass
    class Espia(Falsa):
        def ejecutar(self, ctx: ContextoTrabajo) -> ResultadoEtapa:
            previo = almacen.cargar(ctx.trabajo.id)
            assert previo is not None
            guardados.extend(n for n, e in previo.etapas.items() if e.resultado == "ok")
            return super().ejecutar(ctx)

    pipeline = ("construir", "verificar")
    etapas = {"construir": Falsa("construir", reg), "verificar": Espia("verificar", reg)}
    recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert guardados == ["construir"]


def test_emite_eventos_de_etapa(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("construir", "gate")
    etapas = _etapas(reg, *pipeline, gate=[Reintentar("construir", "rojo")])
    recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    eventos = list(almacen.eventos("001-US1-b1"))
    assert [e.tipo for e in eventos] == ["etapa_iniciada", "etapa_terminada"] * 4
    reintento = eventos[3].datos
    assert reintento["etapa"] == "gate"
    assert reintento["resultado"] == "reintentar"
    assert (reintento["motivo"], reintento["volver_a"]) == ("rojo", "construir")
    assert (eventos[4].datos["etapa"], eventos[4].datos["intento"]) == ("construir", 2)
    for clave in ("intento", "ronda", "duracion_s"):
        assert clave in eventos[1].datos


def test_al_retomar_usa_el_pipeline_y_la_etapa_guardados(
    proyecto: Path, almacen: AlmacenJson
) -> None:
    reg: list[str] = []
    ctx = _ctx(proyecto, almacen, ("construir", "verificar", "gate"))
    ctx = ContextoTrabajo(
        **{**ctx.__dict__, "trabajo": ctx.trabajo.reemplazar(etapa_actual="verificar")}
    )
    # La config declara 9 etapas que no están en el registro: si las usara, fallaría.
    t = recorrer(ctx, _etapas(reg, "construir", "verificar", "gate"))
    assert reg == ["verificar", "gate"]
    assert t.pipeline == ("construir", "verificar", "gate")


def test_aplica_los_cambios_de_ok_y_los_guarda(proyecto: Path, almacen: AlmacenJson) -> None:
    reg: list[str] = []
    pipeline = ("preparar", "construir")
    etapas = _etapas(reg, *pipeline, preparar=[Ok(cambios={"hash_preparacion": "h1"})])
    t = recorrer(_ctx(proyecto, almacen, pipeline), etapas)
    assert etapas["construir"].vistos[0].hash_preparacion == "h1"
    assert t.hash_preparacion == "h1"
    guardado = almacen.cargar(t.id)
    assert guardado is not None and guardado.hash_preparacion == "h1"
