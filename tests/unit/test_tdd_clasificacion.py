from fabrica.dominio.tdd import CommitClasificado, clasificar, validar

PRUEBAS = ("tests/**/*.py",)
EXENTAS = ("**/tasks.md", "docs/**")


def _c(sha: str, archivos: list[str], trailer: str | None) -> CommitClasificado:
    return clasificar(sha, tuple(archivos), trailer, PRUEBAS, EXENTAS)


def test_clasifica_los_archivos_por_globs() -> None:
    c = _c("a1", ["tests/test_a.py", "app/a.py", "specs/001/tasks.md", "docs/x.md", "t.py"], "rojo")
    assert c.pruebas == ("tests/test_a.py",)
    assert c.produccion == ("app/a.py", "t.py")
    assert c.exentos == ("specs/001/tasks.md", "docs/x.md")


def test_el_tipo_sale_del_trailer_y_es_exento_si_solo_toca_exentas() -> None:
    assert _c("a", ["tests/t.py"], "rojo").tipo == "rojo"
    assert _c("a", ["app/a.py"], "VERDE ").tipo == "verde"
    assert _c("a", ["specs/001/tasks.md"], None).tipo == "exento"
    assert _c("a", ["specs/001/tasks.md"], "rojo").tipo == "exento"
    assert _c("a", ["app/a.py"], None).tipo is None
    assert _c("a", ["app/a.py"], "azul").tipo is None


def test_acepta_rojo_verde_refactor() -> None:
    commits = [
        _c("r", ["tests/t.py", "specs/001/tasks.md"], "rojo"),
        _c("v", ["app/a.py"], "verde"),
        _c("f", ["app/a.py"], "refactor"),
        _c("d", ["docs/x.md"], None),
    ]
    assert validar(commits) == []


def test_rechaza_un_rojo_con_produccion() -> None:
    (m,) = validar([_c("rojo1234", ["tests/t.py", "app/a.py"], "rojo")])
    assert "rojo1234" in m and "app/a.py" in m


def test_rechaza_verde_o_refactor_con_pruebas() -> None:
    commits = [
        _c("r", ["tests/t.py"], "rojo"),
        _c("verde123", ["app/a.py", "tests/t.py"], "verde"),
        _c("refac123", ["tests/t.py"], "refactor"),
    ]
    motivos = validar(commits)
    assert len(motivos) == 2
    assert "verde123" in motivos[0] and "refac123" in motivos[1]


def test_rechaza_produccion_sin_rojo_previo() -> None:
    (m,) = validar([_c("verde123", ["app/a.py"], "verde")])
    assert "verde123" in m and "rojo" in m


def test_rechaza_refactor_sin_verde_previo() -> None:
    (m,) = validar([_c("r", ["tests/t.py"], "rojo"), _c("refac123", ["app/a.py"], "refactor")])
    assert "refac123" in m and "verde" in m


def test_rechaza_un_commit_sin_trailer_que_toca_produccion() -> None:
    (m,) = validar([_c("r", ["tests/t.py"], "rojo"), _c("sint1234", ["app/a.py"], None)])
    assert "sint1234" in m and "TDD:" in m
