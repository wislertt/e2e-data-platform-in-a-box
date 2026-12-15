import subprocess
from pathlib import Path

import pytest
from bakelib_next.pages import ATTEMPTS, BRANCH, BranchMovedError, publish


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


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "--all")
    git(
        repo,
        "-c",
        "user.name=dev",
        "-c",
        "user.email=dev@example.com",
        "commit",
        "--quiet",
        "-m",
        message,
    )


@pytest.fixture
def repo(tmp_path: Path, remote: Path) -> Path:
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "--quiet", "-b", "main", str(path)], check=True)
    (path / "README.md").write_text("code\n")
    commit_all(path, "code")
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


def test_a_first_deploy_lands_under_its_folder_with_jekyll_off(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    built = site(tmp_path, "d", {"index.html": "d1", "_astro/app.js": "js"})

    publish(repo, built, folder="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "d/index.html": "d1",
        "d/_astro/app.js": "js",
    }
    assert pages_commits(remote) == 1


def test_a_redeploy_replaces_only_its_folder_and_keeps_one_orphan_commit(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    publish(repo, site(tmp_path, "n", {"index.html": "n1"}), folder="n")
    publish(
        repo, site(tmp_path, "d1", {"index.html": "d1", "gone.html": "d"}), folder="d"
    )

    publish(repo, site(tmp_path, "d2", {"index.html": "d2"}), folder="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "n/index.html": "n1",
        "d/index.html": "d2",
    }
    assert pages_commits(remote) == 1
    assert git(remote, "show", "main:README.md") == "code\n"


def test_publishing_to_the_root_replaces_it_and_keeps_the_kept_folders(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    publish(repo, site(tmp_path, "d", {"index.html": "d1"}), folder="d")
    publish(repo, site(tmp_path, "n", {"index.html": "n1"}), folder="n")
    publish(
        repo,
        site(tmp_path, "p1", {"index.html": "p1", "gone.html": "p", "old/a.js": "a"}),
        folder="",
        keep=("d", "n"),
    )

    publish(
        repo,
        site(tmp_path, "p2", {"index.html": "p2", "_astro/app.js": "js"}),
        folder="",
        keep=("d", "n"),
    )

    assert pages_files(remote) == {
        ".nojekyll": "",
        "index.html": "p2",
        "_astro/app.js": "js",
        "d/index.html": "d1",
        "n/index.html": "n1",
    }
    assert pages_commits(remote) == 1


def test_publishing_to_a_folder_keeps_the_root(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    publish(
        repo,
        site(tmp_path, "p", {"index.html": "p1", "_astro/app.js": "js"}),
        folder="",
        keep=("d", "n"),
    )

    publish(repo, site(tmp_path, "d", {"index.html": "d1"}), folder="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "index.html": "p1",
        "_astro/app.js": "js",
        "d/index.html": "d1",
    }
    assert pages_commits(remote) == 1


def move_branch_before_push(
    tmp_path: Path, repo: Path, remote: Path, times: int
) -> None:
    """Make another deploy push `n/` to the remote's pages branch during each of the next `times` pushes from `repo`."""
    other = tmp_path / "other"
    subprocess.run(["git", "init", "--quiet", "-b", BRANCH, str(other)], check=True)
    (other / "n").mkdir()
    (other / "n" / "index.html").write_text("n1")
    commit_all(other, "deploy n")
    count = tmp_path / "moves"
    count.write_text("")
    hook = repo / ".git" / "hooks" / "pre-push"
    hook.write_text(
        "#!/bin/sh\n"
        "unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE\n"
        f'[ "$(wc -c < {count})" -ge {times} ] && exit 0\n'
        f"printf x >> {count}\n"
        # a new date gives a new commit with the same files, so each push moves the branch
        f'export GIT_COMMITTER_DATE="@$((1700000000 + $(wc -c < {count}))) +0000"\n'
        f"git -C {other} -c user.name=dev -c user.email=dev@example.com"
        " commit --quiet --amend --no-edit\n"
        f"git -C {other} push --quiet --force {remote} {BRANCH}\n"
    )
    hook.chmod(0o755)


def test_a_branch_moved_between_fetch_and_push_is_retried_and_keeps_both_deploys(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    move_branch_before_push(tmp_path, repo, remote, times=1)

    publish(repo, site(tmp_path, "d", {"index.html": "d1"}), folder="d")

    assert pages_files(remote) == {
        ".nojekyll": "",
        "n/index.html": "n1",
        "d/index.html": "d1",
    }
    assert pages_commits(remote) == 1


def test_a_branch_moved_on_every_attempt_fails_and_keeps_the_other_deploy(
    tmp_path: Path, repo: Path, remote: Path
) -> None:
    move_branch_before_push(tmp_path, repo, remote, times=ATTEMPTS)

    with pytest.raises(BranchMovedError):
        publish(repo, site(tmp_path, "d", {"index.html": "d1"}), folder="d")

    assert pages_files(remote) == {"n/index.html": "n1"}
