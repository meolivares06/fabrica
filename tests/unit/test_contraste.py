from fabrica.dominio.citas import validar_contraste

REQUISITOS = ("FR-014", "SC-002")


def _fila(requisito: str, resultado: str = "cumple", evidencia: str = "x") -> dict[str, str]:
    return {"requisito": requisito, "resultado": resultado, "evidencia": evidencia}


def test_una_fila_por_requisito_y_todo_cumple_es_valido() -> None:
    contraste = [_fila("FR-014"), _fila("SC-002", "no_aplica")]
    assert validar_contraste(contraste, REQUISITOS, set()) == []


def test_exige_una_fila_por_requisito_de_la_unidad() -> None:
    (problema,) = validar_contraste([_fila("FR-014")], REQUISITOS, set())
    assert "SC-002" in problema


def test_rechaza_una_fila_repetida_para_un_requisito() -> None:
    contraste = [_fila("FR-014"), _fila("FR-014"), _fila("SC-002")]
    (problema,) = validar_contraste(contraste, REQUISITOS, set())
    assert "FR-014" in problema


def test_rechaza_resultados_fuera_de_cumple_no_cumple_no_aplica() -> None:
    contraste = [_fila("FR-014", "quizas"), _fila("SC-002")]
    (problema,) = validar_contraste(contraste, REQUISITOS, set())
    assert "quizas" in problema


def test_un_no_cumple_debe_referenciar_un_hallazgo_abierto() -> None:
    contraste = [_fila("FR-014", "no_cumple", "G-1"), _fila("SC-002")]
    assert validar_contraste(contraste, REQUISITOS, {"G-1"}) == []
    (problema,) = validar_contraste(contraste, REQUISITOS, {"G-2"})
    assert "FR-014" in problema and "G-1" in problema


def test_una_fila_de_un_requisito_ajeno_a_la_unidad_es_invalida() -> None:
    contraste = [_fila("FR-014"), _fila("SC-002"), _fila("FR-999")]
    (problema,) = validar_contraste(contraste, REQUISITOS, set())
    assert "FR-999" in problema
