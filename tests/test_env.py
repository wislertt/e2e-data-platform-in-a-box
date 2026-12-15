"""Choosing the root's bakebook from `ENV`, as root `bake` loads it."""

import pytest

from tests.helpers import REPO, loaded_bakebook, run_bake


def test_without_env_the_root_runs_as_d() -> None:
    code, output = run_bake("-n", "down", unset=("ENV",))
    assert code == 0, output
    assert "dpbox-d-" in output


def test_env_n_runs_the_root_as_n() -> None:
    code, output = run_bake("-n", "down", env={"ENV": "n"})
    assert code == 0, output
    assert "dpbox-n-" in output


@pytest.mark.parametrize("env", ["x", "s"])
def test_an_unknown_env_is_refused_at_load_naming_d_n_and_p(env: str) -> None:
    code, output = run_bake("-n", "down", env={"ENV": env})
    assert code != 0
    assert "Available envs: ['d', 'n', 'p']" in output, output


@pytest.mark.parametrize(
    ("env", "folder"), [(None, "d"), ("d", "d"), ("n", "n"), ("p", "")]
)
def test_each_env_has_its_own_site_folder(
    monkeypatch: pytest.MonkeyPatch, env: str | None, folder: str
) -> None:
    assert loaded_bakebook(monkeypatch, REPO / "bakefile.py", env).site_folder == folder
