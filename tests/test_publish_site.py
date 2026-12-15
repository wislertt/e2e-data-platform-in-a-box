"""`bake publish-site` publishes to the active env's folder of `gh-pages`, against a bare remote standing in for origin."""

import subprocess
from pathlib import Path

import pytest

from tests.helpers import REPO, run_bake


def git(*args: str, cwd: Path = REPO, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    path = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "--quiet", str(path)], check=True)
    return path


@pytest.fixture
def origin_redirect(tmp_path: Path, remote: Path) -> dict[str, str]:
    """Git config, as environment, that sends this repo's origin fetches and pushes to `remote`."""
    url = git("remote", "get-url", "origin").strip()
    gitconfig = tmp_path / "gitconfig"
    gitconfig.write_text("")
    env = {
        "GIT_CONFIG_GLOBAL": str(gitconfig),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": f"url.{remote}.insteadOf",
        "GIT_CONFIG_VALUE_0": url,
        "GIT_CONFIG_KEY_1": f"url.{remote}.pushInsteadOf",
        "GIT_CONFIG_VALUE_1": url,
    }
    # never let a test push to the real origin
    pushes_to = git("remote", "get-url", "--push", "origin", env=env).strip()
    assert pushes_to == str(remote), pushes_to
    return env


def pages_files(remote: Path) -> dict[str, str]:
    names = git("ls-tree", "-r", "--name-only", "gh-pages", cwd=remote).split()
    return {name: git("show", f"gh-pages:{name}", cwd=remote) for name in names}


def built_site(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.mkdir()
    (path / "index.html").write_text(text)
    return path


def test_p_publishes_to_the_root_and_d_to_its_folder(
    tmp_path: Path, remote: Path, origin_redirect: dict[str, str]
) -> None:
    code, output = run_bake(
        "publish-site",
        "--site",
        str(built_site(tmp_path, "site-d", "d1")),
        env=origin_redirect | {"ENV": "d"},
    )
    assert code == 0, output

    code, output = run_bake(
        "publish-site",
        "--site",
        str(built_site(tmp_path, "site-p", "p1")),
        env=origin_redirect | {"ENV": "p"},
    )
    assert code == 0, output

    assert pages_files(remote) == {
        ".nojekyll": "",
        "index.html": "p1",
        "d/index.html": "d1",
    }
