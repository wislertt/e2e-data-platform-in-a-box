import subprocess
from pathlib import Path

import pytest

from undercurrents.platform.stages.site.pages import publish

BRANCH = "gh-pages"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture(autouse=True)
def isolated_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # a developer's global hooks (commit signing, for one) must not decide the result
    config = tmp_path / "gitconfig"
    config.write_text("")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    path = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "--quiet", str(path)], check=True)
    return path


@pytest.fixture
def repo(tmp_path: Path, remote: Path) -> Path:
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "--quiet", "-b", "main", str(path)], check=True)
    (path / "README.md").write_text("code\n")
    git(path, "add", "README.md")
    git(
        path,
        "-c",
        "user.name=dev",
        "-c",
        "user.email=dev@example.com",
        "commit",
        "--quiet",
        "-m",
        "code",
    )
    git(path, "remote", "add", "origin", str(remote))
    git(path, "push", "--quiet", "origin", "main")
    return path


def site(tmp_path: Path, name: str, files: dict[str, str]) -> Path:
    path = tmp_path / "sites" / name
    for file, text in files.items():
        (path / file).parent.mkdir(parents=True, exist_ok=True)
        (path / file).write_text(text)
    return path


def pages_files(remote: Path) -> dict[str, str]:
    names = git(remote, "ls-tree", "-r", "--name-only", BRANCH).split()
    return {name: git(remote, "show", f"{BRANCH}:{name}") for name in names}


def pages_commits(remote: Path) -> int:
    return int(git(remote, "rev-list", "--count", BRANCH))


def test_d_lands_under_d_on_a_new_branch_with_jekyll_off(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    built = site(tmp_path, "d", {"index.html": "d1", "_astro/app.js": "js"})

    publish(repo, built, env="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "d/index.html": "d1",
        "d/_astro/app.js": "js",
    }
    assert pages_commits(remote) == 1


def seed_pages(tmp_path: Path, repo: Path) -> None:
    publish(repo, site(tmp_path, "p", {"index.html": "p1", "old.html": "p"}), env="p")
    publish(repo, site(tmp_path, "n", {"index.html": "n1"}), env="n")
    publish(repo, site(tmp_path, "d", {"index.html": "d1", "gone.html": "d"}), env="d")


def add_cname(remote: Path, tmp_path: Path) -> None:
    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "--quiet", "-b", BRANCH, str(remote), str(clone)], check=True
    )
    (clone / "CNAME").write_text("pay.example.com\n")
    git(clone, "add", "CNAME")
    git(clone, "-c", "user.name=dev", "-c", "user.email=d@e", "commit", "-qm", "cname")
    git(clone, "push", "--quiet", "origin", BRANCH)


def test_a_d_deploy_replaces_only_d_and_keeps_one_orphan_commit(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    seed_pages(tmp_path, repo)
    add_cname(remote, tmp_path)

    publish(repo, site(tmp_path, "d2", {"index.html": "d2"}), env="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "CNAME": "pay.example.com\n",
        "index.html": "p1",
        "old.html": "p",
        "n/index.html": "n1",
        "d/index.html": "d2",
    }
    assert pages_commits(remote) == 1
    assert git(remote, "show", "main:README.md") == "code\n"


def test_a_p_deploy_replaces_the_root_and_keeps_the_env_folders_and_cname(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    seed_pages(tmp_path, repo)
    add_cname(remote, tmp_path)

    publish(repo, site(tmp_path, "p2", {"index.html": "p2"}), env="p")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "CNAME": "pay.example.com\n",
        "index.html": "p2",
        "n/index.html": "n1",
        "d/index.html": "d1",
        "d/gone.html": "d",
    }
    assert pages_commits(remote) == 1
