from pathlib import Path

import pytest

from fabrica.infra import git as g

from ..fakes.repos import Repos, commit, crear_repos, git

pytestmark = pytest.mark.integration


@pytest.fixture
def repos(tmp_path: Path) -> Repos:
    return crear_repos(tmp_path)


@pytest.fixture
def wt(repos: Repos, tmp_path: Path) -> Path:
    ruta = tmp_path / "wt"
    g.crear_worktree(repos.local, ruta, "fabrica/001-US1-b1", repos.base)
    return ruta


def test_crea_worktree_y_rama_desde_origin_base(repos: Repos, tmp_path: Path) -> None:
    # La base local se queda atrás: la rama tiene que salir de origin/<base> tras un fetch.
    otro = tmp_path / "otro"
    git(tmp_path, "clone", "-q", str(repos.remoto), str(otro))
    git(otro, "config", "user.email", "o@fabrica.invalid")
    git(otro, "config", "user.name", "Otro")
    nuevo = commit(otro, {"b.txt": "b\n"}, "feat: b")
    git(otro, "push", "-q", "origin", repos.base)

    ruta = tmp_path / "wt"
    sha = g.crear_worktree(repos.local, ruta, "fabrica/001-US1-b1", repos.base)
    assert sha == nuevo == g.sha(ruta)
    assert git(ruta, "branch", "--show-current") == "fabrica/001-US1-b1"


def test_estado_limpio(wt: Path) -> None:
    assert g.estado_limpio(wt)
    (wt / "nuevo.txt").write_text("x", encoding="utf-8")
    assert not g.estado_limpio(wt)


def test_commits_desde_con_archivos_y_trailers(wt: Path) -> None:
    partida = g.sha(wt)
    s1 = commit(
        wt,
        {"tests/test_a.py": "def test_a(): assert False\n"},
        "test: a «rojo»\n\nTDD: rojo\nCo-Authored-By: A <a@x>",
    )
    s2 = commit(wt, {"src/a.py": "a = 1\n", "src/b.py": "b = 1\n"}, "feat: a\n\nTDD: verde")
    cs = g.commits_desde(wt, partida)
    assert [c.sha for c in cs] == [s1, s2]
    assert cs[0].mensaje.startswith("test: a «rojo»")
    assert cs[0].archivos == ("tests/test_a.py",)
    assert cs[0].trailers == {"TDD": "rojo", "Co-Authored-By": "A <a@x>"}
    assert sorted(cs[1].archivos) == ["src/a.py", "src/b.py"]
    assert cs[1].trailers == {"TDD": "verde"}
    assert g.commits_desde(wt, s2) == []


def test_diff_y_show(wt: Path) -> None:
    partida = g.sha(wt)
    s = commit(wt, {"src/app.py": "x = 2\n"}, "feat: x")
    assert "+x = 2" in g.diff(wt, partida)
    assert "-x = 1" in g.diff(wt, partida, s)
    assert g.show(wt, partida, "src/app.py") == "x = 1\n"
    assert g.show(wt, s, "src/app.py") == "x = 2\n"
    assert g.show(wt, partida, "no/existe.py") is None


def test_checkout_detach_y_vuelta_a_la_rama(wt: Path) -> None:
    partida = g.sha(wt)
    s = commit(wt, {"c.txt": "c\n"}, "feat: c")
    g.checkout_detach(wt, partida)
    assert g.sha(wt) == partida
    assert git(wt, "branch", "--show-current") == ""
    g.checkout(wt, "fabrica/001-US1-b1")
    assert g.sha(wt) == s


def test_push_al_remoto(repos: Repos, wt: Path) -> None:
    s = commit(wt, {"c.txt": "c\n"}, "feat: c")
    g.push(wt, "fabrica/001-US1-b1")
    assert git(repos.remoto, "rev-parse", "fabrica/001-US1-b1") == s


def test_push_rechazado_lanza_error_git(repos: Repos, wt: Path, tmp_path: Path) -> None:
    commit(wt, {"c.txt": "c\n"}, "feat: c")
    g.push(wt, "fabrica/001-US1-b1")
    git(wt, "reset", "-q", "--hard", "HEAD~1")
    commit(wt, {"d.txt": "d\n"}, "feat: d")
    with pytest.raises(g.ErrorGit) as e:
        g.push(wt, "fabrica/001-US1-b1")
    assert "push" in str(e.value)


def test_eliminar_worktree(repos: Repos, wt: Path) -> None:
    (wt / "sucio.txt").write_text("x", encoding="utf-8")
    g.eliminar_worktree(repos.local, wt)
    assert not wt.exists()
    assert wt.as_posix() not in git(repos.local, "worktree", "list").replace("\\", "/")


def test_conflictos_con_la_base(repos: Repos, wt: Path, tmp_path: Path) -> None:
    commit(wt, {"src/app.py": "x = 2\n"}, "feat: x")
    assert g.conflictos(wt, repos.base) == []
    otro = tmp_path / "otro"
    git(tmp_path, "clone", "-q", str(repos.remoto), str(otro))
    git(otro, "config", "user.email", "o@fabrica.invalid")
    git(otro, "config", "user.name", "Otro")
    commit(otro, {"README.md": "# otro\n"}, "docs: sin conflicto")
    git(otro, "push", "-q", "origin", repos.base)
    assert g.conflictos(wt, repos.base) == []
    commit(otro, {"src/app.py": "x = 3\n"}, "feat: x distinto")
    git(otro, "push", "-q", "origin", repos.base)
    assert g.conflictos(wt, repos.base) == ["src/app.py"]
