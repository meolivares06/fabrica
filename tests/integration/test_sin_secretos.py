import pytest

from fabrica.aplicacion import casos_uso

from ..conftest import Dobles
from .conftest import Proyecto
from .test_run_us1 import _builder, revisar  # noqa: F401  (fixture autouse)

pytestmark = pytest.mark.integration

SECRETOS = {"GH_TOKEN": "gh-secreto-12345", "ANTHROPIC_API_KEY": "sk-secreto-67890"}


def test_ningun_archivo_de_estado_contiene_los_secretos(
    proyecto: Proyecto, dobles: Dobles, monkeypatch: pytest.MonkeyPatch
) -> None:
    for k, v in SECRETOS.items():
        monkeypatch.setenv(k, v)
    _builder(dobles, proyecto)
    assert casos_uso.run(proyecto.raiz, "001", "US1", aprobar=True) == 0

    archivos = [f for f in (proyecto.raiz / ".fabrica" / "estado").rglob("*") if f.is_file()]
    assert archivos
    for f in archivos:
        texto = f.read_bytes().decode("utf-8", errors="replace")
        for v in SECRETOS.values():
            assert v not in texto, f"{f} contiene un secreto"
