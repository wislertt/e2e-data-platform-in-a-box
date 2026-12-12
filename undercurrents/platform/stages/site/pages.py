"""Publish an environment's built site to the `gh-pages` branch, kept as one orphan commit."""

import os
import shutil
import subprocess
import tarfile
import tempfile
from collections.abc import Sequence
from pathlib import Path

from undercurrents.platform.stages.site.stage import base_path

BRANCH = "gh-pages"
ENVS = ("d", "n", "p")
# files at the root that belong to no environment's site
KEEP_AT_ROOT = ("CNAME",)
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
BOT = {
    "GIT_AUTHOR_NAME": BOT_NAME,
    "GIT_AUTHOR_EMAIL": BOT_EMAIL,
    "GIT_COMMITTER_NAME": BOT_NAME,
    "GIT_COMMITTER_EMAIL": BOT_EMAIL,
}


def env_folder(env: str) -> str:
    """The branch folder an environment's site lives in; empty for the root."""
    return base_path(env).strip("/")


def replace_env_folder(
    pages: Path, built: Path, env: str, envs: Sequence[str] = ENVS
) -> None:
    """Replace only `env`'s folder in a checked-out pages tree with the built site."""
    folder = env_folder(env)
    if folder:
        shutil.rmtree(pages / folder, ignore_errors=True)
    else:
        keep = {env_folder(e) for e in envs} - {""} | set(KEEP_AT_ROOT)
        for entry in pages.iterdir():
            if entry.name not in keep:
                _remove(entry)
    shutil.copytree(built, pages / folder, dirs_exist_ok=True)
    # Astro writes `_astro/`, which Jekyll would drop
    (pages / ".nojekyll").touch()


def publish(
    repo: Path,
    built: Path,
    env: str,
    remote: str = "origin",
    attempts: int = 3,
) -> str:
    """Replace `env`'s folder on the remote's pages branch with one new orphan commit; return its sha.

    The push is a lease on the commit read, so a deploy of another environment in between is retried, not lost.
    """
    for _ in range(attempts - 1):
        try:
            return _publish_once(repo, built, env, remote)
        except LeaseError:
            continue
    return _publish_once(repo, built, env, remote)


class LeaseError(RuntimeError):
    """Another deploy moved the pages branch between fetch and push."""


def _publish_once(repo: Path, built: Path, env: str, remote: str) -> str:
    old = _fetch(repo, remote)
    with tempfile.TemporaryDirectory() as tmp:
        pages = Path(tmp) / "pages"
        pages.mkdir()
        if old:
            _extract(repo, old, pages)
        replace_env_folder(pages, built, env)
        commit = _orphan_commit(repo, pages, Path(tmp) / "index", env)
    pushed = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "push",
            "--quiet",
            f"--force-with-lease=refs/heads/{BRANCH}:{old}",
            remote,
            f"{commit}:refs/heads/{BRANCH}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if pushed.returncode:
        if "stale info" in pushed.stderr or "rejected" in pushed.stderr:
            raise LeaseError(pushed.stderr)
        raise RuntimeError(f"git push of {BRANCH} failed:\n{pushed.stderr}")
    return commit


def _fetch(repo: Path, remote: str) -> str:
    """The remote's pages commit, or empty when the branch does not exist yet."""
    listed = _git(repo, "ls-remote", remote, f"refs/heads/{BRANCH}").split()
    if not listed:
        return ""
    _git(repo, "fetch", "--quiet", "--depth", "1", remote, listed[0])
    return listed[0]


def _extract(repo: Path, commit: str, into: Path) -> None:
    archive = into.parent / "pages.tar"
    _git(repo, "archive", "--output", str(archive), commit)
    with tarfile.open(archive) as tar:
        tar.extractall(into, filter="data")
    archive.unlink()


def _orphan_commit(repo: Path, pages: Path, index: Path, env: str) -> str:
    env_vars = {"GIT_INDEX_FILE": str(index), "GIT_WORK_TREE": str(pages)}
    _git(repo, "add", "--all", "--force", ".", env=env_vars, cwd=pages)
    tree = _git(repo, "write-tree", env=env_vars).strip()
    return _git(repo, "commit-tree", tree, "-m", f"deploy {env}", env=BOT).strip()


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


def _remove(entry: Path) -> None:
    if entry.is_dir() and not entry.is_symlink():
        shutil.rmtree(entry)
    else:
        entry.unlink()
