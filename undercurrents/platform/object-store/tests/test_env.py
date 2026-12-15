"""Choosing the leaf's bakebook from `ENV`, as the leaf's own `bake` loads it."""

import pytest
from bake import strip_ansi
from helpers import LEAF, bake


def test_without_env_the_leaf_runs_as_d() -> None:
    result = bake("-n", "down", cwd=LEAF, unset=("ENV",))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "dpbox-d-" in result.stdout + result.stderr


def test_env_n_runs_the_leaf_as_n() -> None:
    result = bake("-n", "down", cwd=LEAF, env={"ENV": "n"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "dpbox-n-" in result.stdout + result.stderr


@pytest.mark.parametrize("env", ["x", "s"])
def test_an_unknown_env_is_refused_at_load_naming_d_n_and_p(env: str) -> None:
    result = bake("-n", "down", cwd=LEAF, env={"ENV": env})
    assert result.returncode != 0
    output = strip_ansi(result.stdout + result.stderr)
    assert "Available envs: ['d', 'n', 'p']" in output, output
