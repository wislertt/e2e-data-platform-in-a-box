"""Publish a built site into one folder of a GitHub Pages branch, kept as one orphan commit."""

import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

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


def publish(
    repo: Path,
    built: Path,
    folder: str,
    *,
    remote: str = "origin",
    branch: str = "gh-pages",
    attempts: int = 3,
) -> str:
    """Replace `folder` on the remote's pages branch with `built`, as one new orphan commit; return its sha.

    The push leases the commit it read, so another deploy that moved the branch in between is retried, not lost.
    """
    for _ in range(attempts):
        old = _fetch(repo, remote, branch)
        commit = _commit_with_folder(repo, old, built, folder)
        pushed = subprocess.run(
            ["git", "--git-dir", str(_git_dir(repo)), "push", "--quiet"]
            + [f"--force-with-lease=refs/heads/{branch}:{old}", remote]
            + [f"{commit}:refs/heads/{branch}"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
        )
        if not pushed.returncode:
            return commit
        if _remote_head(repo, remote, branch) == old:
            raise RuntimeError(f"git push of {branch} failed:\n{pushed.stderr}")
    raise BranchMovedError(
        f"{branch} on {remote} moved during each of {attempts} attempts"
    )


def _commit_with_folder(repo: Path, old: str, built: Path, folder: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        pages = Path(tmp) / "pages"
        pages.mkdir()
        if old:
            _extract(repo, old, pages)
        shutil.rmtree(pages / folder, ignore_errors=True)
        shutil.copytree(built, pages / folder)
        # Astro writes `_astro/`, which Jekyll would drop
        (pages / ".nojekyll").touch()
        return _orphan_commit(repo, pages, Path(tmp) / "index", folder)


def _remote_head(repo: Path, remote: str, branch: str) -> str:
    """The remote's pages commit, or empty when the branch does not exist yet."""
    listed = _git(repo, "ls-remote", remote, f"refs/heads/{branch}").split()
    return listed[0] if listed else ""


def _fetch(repo: Path, remote: str, branch: str) -> str:
    if not _remote_head(repo, remote, branch):
        return ""
    _git(repo, "fetch", "--quiet", "--depth", "1", remote, f"refs/heads/{branch}")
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
