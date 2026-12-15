"""Publish a built site into one folder, or the root, of a GitHub Pages branch, kept as one orphan commit."""

import os
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Collection
from pathlib import Path

REMOTE = "origin"
BRANCH = "gh-pages"
ATTEMPTS = 3
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
BOT = {
    "GIT_AUTHOR_NAME": BOT_NAME,
    "GIT_AUTHOR_EMAIL": BOT_EMAIL,
    "GIT_COMMITTER_NAME": BOT_NAME,
    "GIT_COMMITTER_EMAIL": BOT_EMAIL,
}


class BranchMovedError(RuntimeError):
    """Another deploy moved the pages branch between fetch and push, on every attempt."""


def publish(repo: Path, built: Path, folder: str, keep: Collection[str] = ()) -> str:
    """Replace `folder` on origin's pages branch with `built`, as one new orphan commit; return its sha.

    An empty `folder` is the root: everything goes but the top-level folders in `keep`.

    The push leases the commit it read, so another deploy that moved the branch in between is retried, not lost.
    """
    for _ in range(ATTEMPTS):
        read_head = _fetch(repo)
        commit = _commit_with_folder(repo, read_head, built, folder, keep)
        pushed = subprocess.run(
            ["git", "--git-dir", str(_git_dir(repo)), "push", "--quiet"]
            + [f"--force-with-lease=refs/heads/{BRANCH}:{read_head}", REMOTE]
            + [f"{commit}:refs/heads/{BRANCH}"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
        )
        if not pushed.returncode:
            return commit
        if _remote_head(repo) == read_head:
            raise RuntimeError(f"git push of {BRANCH} failed:\n{pushed.stderr}")
    raise BranchMovedError(
        f"{BRANCH} on {REMOTE} moved during each of {ATTEMPTS} attempts"
    )


def _commit_with_folder(
    repo: Path, read_head: str, built: Path, folder: str, keep: Collection[str]
) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        pages = Path(tmp) / "pages"
        pages.mkdir()
        if read_head:
            _extract(repo, read_head, pages)
        if folder:
            shutil.rmtree(pages / folder, ignore_errors=True)
        else:
            _clear_root(pages, keep)
        shutil.copytree(built, pages / folder, dirs_exist_ok=True)
        # Astro writes `_astro/`, which Jekyll would drop
        (pages / ".nojekyll").touch()
        return _orphan_commit(repo, pages, Path(tmp) / "index", folder or "root")


def _clear_root(pages: Path, keep: Collection[str]) -> None:
    for path in pages.iterdir():
        if path.name in keep:
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


def _remote_head(repo: Path) -> str:
    """The remote's pages commit, or empty when the branch does not exist yet."""
    listed = _git(repo, "ls-remote", REMOTE, f"refs/heads/{BRANCH}").split()
    return listed[0] if listed else ""


def _fetch(repo: Path) -> str:
    if not _remote_head(repo):
        return ""
    _git(repo, "fetch", "--quiet", "--depth", "1", REMOTE, f"refs/heads/{BRANCH}")
    return _git(repo, "rev-parse", "FETCH_HEAD").strip()


def _extract(repo: Path, commit: str, into: Path) -> None:
    archive = into.parent / "pages.tar"
    _git(repo, "archive", "--output", str(archive), commit)
    with tarfile.open(archive) as tar:
        tar.extractall(into, filter="data")
    archive.unlink()


def _orphan_commit(repo: Path, pages: Path, index: Path, folder: str) -> str:
    worktree = {"GIT_INDEX_FILE": str(index), "GIT_WORK_TREE": str(pages)}
    _git(repo, "add", "--all", "--force", ".", env=worktree, cwd=pages)
    tree = _git(repo, "write-tree", env=worktree).strip()
    return _git(repo, "commit-tree", tree, "-m", f"deploy {folder}", env=BOT).strip()


def _git(
    repo: Path, *args: str, env: dict[str, str] | None = None, cwd: Path | None = None
) -> str:
    return subprocess.run(
        ["git", "--git-dir", str(_git_dir(repo)), *args],
        cwd=cwd or repo,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def _git_dir(repo: Path) -> Path:
    return Path(
        subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
