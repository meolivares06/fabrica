from fabrica.dominio.debilitamiento import Hallazgo, detectar

GLOBS = ("tests/**/*.py", "src/**/*.spec.ts")
MARCADORES = (r"\bxit\(", r"\bfit\(", r"\.skip\(", r"\.only\(", r"@pytest\.mark\.skip")


def _diff(archivo: str, agregadas: list[str], desde: int = 1) -> str:
    cuerpo = "".join(f"+{linea}\n" for linea in agregadas)
    return (
        f"diff --git a/{archivo} b/{archivo}\n--- a/{archivo}\n+++ b/{archivo}\n"
        f"@@ -0,0 +{desde},{len(agregadas)} @@\n{cuerpo}"
    )


def test_detecta_cada_marcador_con_archivo_linea_y_marcador() -> None:
    diff = _diff("src/a.spec.ts", ["ok()", "xit('x', () => {})", "fit('y', f)", "a.skip('z')"], 10)
    assert detectar(diff, GLOBS, MARCADORES) == [
        Hallazgo("src/a.spec.ts", 11, "xit("),
        Hallazgo("src/a.spec.ts", 12, "fit("),
        Hallazgo("src/a.spec.ts", 13, ".skip("),
    ]


def test_detecta_un_marcador_de_python() -> None:
    diff = _diff("tests/test_a.py", ["@pytest.mark.skip", "def test_a(): ..."])
    assert detectar(diff, GLOBS, MARCADORES) == [
        Hallazgo("tests/test_a.py", 1, "@pytest.mark.skip")
    ]


def test_ignora_archivos_que_no_son_de_prueba() -> None:
    assert detectar(_diff("src/app.ts", ["fit(1)"]), GLOBS, MARCADORES) == []


def test_ignora_lineas_quitadas_y_de_contexto() -> None:
    diff = (
        "diff --git a/tests/t.py b/tests/t.py\n--- a/tests/t.py\n+++ b/tests/t.py\n"
        "@@ -1,2 +1,1 @@\n-@pytest.mark.skip\n--- una línea que empieza con guiones\n+ok\n"
    )
    assert detectar(diff, GLOBS, MARCADORES) == []


def test_detecta_un_archivo_de_prueba_borrado() -> None:
    diff = (
        "diff --git a/tests/t.py b/tests/t.py\ndeleted file mode 100644\n"
        "--- a/tests/t.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-a\n-b\n"
    )
    (h,) = detectar(diff, GLOBS, MARCADORES)
    assert (h.archivo, h.marcador) == ("tests/t.py", "archivo de prueba borrado")


def test_detecta_un_archivo_de_prueba_vaciado() -> None:
    diff = "diff --git a/tests/t.py b/tests/t.py\n--- a/tests/t.py\n+++ b/tests/t.py\n@@ -1,2 +0,0 @@\n-a\n-b\n"
    (h,) = detectar(diff, GLOBS, MARCADORES)
    assert (h.archivo, h.marcador) == ("tests/t.py", "archivo de prueba vaciado")


def test_borrar_un_archivo_que_no_es_de_prueba_no_cuenta() -> None:
    diff = "diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-a\n"
    assert detectar(diff, GLOBS, MARCADORES) == []
