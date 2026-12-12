"""Flag archived upstream GitHub repos as issues in a local markdown tracker, through `gh`."""

from collections.abc import Sequence
from pathlib import Path

import typer
from bake import Bakebook, command, console

from bakelib_next.gh import Gh, GhNotFoundError

__all__ = ["ArchivedReposSpace"]


def marker(repo: str) -> str:
    """The line that ties an issue to its repo, wherever the issue moves in the tracker."""
    return f"Upstream repo: https://github.com/{repo}"


def issue_text(repo: str) -> str:
    return (
        f"# Archived upstream repo: {repo}\n\n"
        "Status: needs-triage\n\n"
        f"{marker(repo)}\n\n"
        "GitHub marks the repo archived, so it gets no more fixes or releases. "
        "Move to a maintained fork or replacement, or record why the risk is accepted.\n"
    )


def tracked_lines(tracker: Path) -> set[str]:
    # GitHub repo names are case-insensitive
    return {
        line.strip().lower()
        for path in tracker.rglob("*.md")
        for line in path.read_text().splitlines()
    }


class ArchivedReposSpace(Bakebook):
    """Adds `bake check-archived-repos`; a bakebook lists its upstream repos in `_get_upstream_repos`."""

    def _get_upstream_repos(self) -> Sequence[str]:
        raise NotImplementedError("list the upstream repos in _get_upstream_repos")

    @command()
    def check_archived_repos(self) -> None:
        """Open a `.tracker/backlog/` issue for each upstream repo GitHub marks archived."""
        gh = Gh()
        tracker = Path(".tracker")
        backlog = tracker / "backlog"
        archived, missing = [], []
        for repo in self._get_upstream_repos():
            try:
                if gh.api("GET", f"repos/{repo}")["archived"]:
                    archived.append(repo)
            except GhNotFoundError:
                missing.append(repo)
        if not archived:
            print("no upstream repo is archived")
        tracked = tracked_lines(tracker)
        for repo in archived:
            if marker(repo).lower() in tracked:
                print(f"{repo} is archived; already tracked")
                continue
            slug = repo.lower().replace("/", "-")
            path = backlog / f"archived-repo-{slug}.md"
            if self.ctx.obj.dry_run:
                print(f"{repo} is archived; would open {path}")
                continue
            backlog.mkdir(parents=True, exist_ok=True)
            path.write_text(issue_text(repo))
            print(f"{repo} is archived; opened {path}")
        for repo in missing:
            console.error(f"{repo}: not found on GitHub")
        if missing:
            raise typer.Exit(1)
