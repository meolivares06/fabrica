import importlib


def test_el_paquete_y_sus_capas_se_importan() -> None:
    for modulo in (
        "fabrica",
        "fabrica.dominio",
        "fabrica.aplicacion",
        "fabrica.etapas",
        "fabrica.adaptadores",
        "fabrica.infra",
        "fabrica.tablero",
    ):
        importlib.import_module(modulo)
