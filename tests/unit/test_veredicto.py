from fabrica.dominio.veredicto import cambios_pendientes, validar_informe


def _h(id: str = "G-1", severidad: str = "P1", estado: str = "abierto") -> dict[str, object]:
    return {
        "id": id,
        "severidad": severidad,
        "estado": estado,
        "categoria": "regla-de-spec",
        "archivo": "src/m.py",
        "linea_inicio": 1,
        "linea_fin": 1,
        "cita": "x",
        "descripcion": "d",
        "esperado": "e",
        "requiere_tdd": True,
    }


def test_un_informe_correcto_no_tiene_problemas() -> None:
    assert validar_informe([_h(), _h("G-2", "P3")], previos=[]) == []


def test_rechaza_severidades_fuera_de_p1_p2_p3() -> None:
    (problema,) = validar_informe([_h(severidad="P4")], previos=[])
    assert "G-1" in problema and "P4" in problema


def test_rechaza_estados_desconocidos() -> None:
    (problema,) = validar_informe([_h(estado="cerrado")], previos=[])
    assert "G-1" in problema and "cerrado" in problema


def test_rechaza_ids_repetidos() -> None:
    (problema,) = validar_informe([_h(), _h()], previos=[])
    assert "G-1" in problema


def test_rechaza_un_hallazgo_sin_alguna_clave() -> None:
    incompleto = {k: v for k, v in _h().items() if k != "cita"}
    (problema,) = validar_informe([incompleto], previos=[])
    assert "G-1" in problema and "cita" in problema


def test_en_una_ronda_incremental_un_hallazgo_previo_no_puede_desaparecer() -> None:
    (problema,) = validar_informe([_h("G-2")], previos=[_h("G-1"), _h("G-2")])
    assert "G-1" in problema


def test_un_hallazgo_previo_puede_pasar_a_resuelto() -> None:
    assert validar_informe([_h(estado="resuelto")], previos=[_h()]) == []


def test_hay_cambios_pendientes_con_un_p1_o_p2_abierto() -> None:
    assert cambios_pendientes([_h(severidad="P1")])
    assert cambios_pendientes([_h(severidad="P3"), _h("G-2", "P2")])


def test_no_hay_cambios_pendientes_con_solo_p3_o_todo_resuelto() -> None:
    assert not cambios_pendientes([_h(severidad="P3")])
    assert not cambios_pendientes([_h(estado="resuelto"), _h("G-2", "P2", "resuelto")])
    assert not cambios_pendientes([])
