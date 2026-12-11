from fabrica.dominio.citas import validar_citas

ARCHIVO = "def a():\n    return   1\n\n\ndef b():\n    return 2\n"


def _h(**campos: object) -> dict[str, object]:
    base = {
        "id": "G-1",
        "archivo": "src/m.py",
        "linea_inicio": 5,
        "linea_fin": 6,
        "cita": "def b():\n    return 2",
    }
    return {**base, **campos}


def _leer(ruta: str) -> str | None:
    return ARCHIVO if ruta == "src/m.py" else None


def test_una_cita_literal_dentro_del_rango_es_valida() -> None:
    assert validar_citas([_h()], _leer) == []


def test_normaliza_espacios_de_la_cita_y_del_archivo() -> None:
    assert validar_citas([_h(linea_inicio=1, linea_fin=2, cita="return 1")], _leer) == []
    assert validar_citas([_h(linea_inicio=1, linea_fin=2, cita="def a():  return 1")], _leer) == []


def test_una_parafrasis_es_invalida() -> None:
    (problema,) = validar_citas([_h(cita="devuelve dos")], _leer)
    assert "G-1" in problema and "src/m.py" in problema


def test_una_cita_fuera_del_rango_de_lineas_es_invalida() -> None:
    (problema,) = validar_citas([_h(linea_inicio=1, linea_fin=2)], _leer)
    assert "G-1" in problema


def test_un_rango_fuera_del_archivo_es_invalido() -> None:
    assert len(validar_citas([_h(linea_inicio=40, linea_fin=41)], _leer)) == 1
    assert len(validar_citas([_h(linea_inicio=6, linea_fin=5)], _leer)) == 1


def test_un_archivo_inexistente_es_invalido() -> None:
    (problema,) = validar_citas([_h(archivo="src/otro.py")], _leer)
    assert "src/otro.py" in problema


def test_una_cita_vacia_es_invalida() -> None:
    assert len(validar_citas([_h(cita="  ")], _leer)) == 1


def test_informa_un_problema_por_hallazgo_invalido() -> None:
    hallazgos = [_h(), _h(id="G-2", cita="nada"), _h(id="G-3", archivo="no.py")]
    assert [p.split(":")[0] for p in validar_citas(hallazgos, _leer)] == ["G-2", "G-3"]
