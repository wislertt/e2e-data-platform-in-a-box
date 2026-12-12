from pathlib import Path

import pytest
from conftest import FakeGitHub, RunBake


@pytest.fixture
def check(run_bakefile: RunBake) -> RunBake:
    """Run `bake check-archived-repos` on a bakebook whose upstream repos are `repos`."""

    def run(repos: list[str], *args: str) -> tuple[int, str]:
        return run_bakefile(
            "from bake import Bakebook\n"
            "from bakelib_next.archived_repos import ArchivedReposSpace\n\n\n"
            "class RepoBakebook(ArchivedReposSpace, Bakebook):\n"
            "    def _get_upstream_repos(self) -> list[str]:\n"
            f"        return {repos!r}\n\n\n"
            "bakebook = RepoBakebook()\n",
            *args,
            "check-archived-repos",
        )

    return run


def tracker_files(project: Path) -> list[str]:
    tracker = project / ".tracker"
    return sorted(str(p.relative_to(tracker)) for p in tracker.rglob("*.md"))


def test_an_archived_repo_gets_a_backlog_issue(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("minio/minio", archived=True)

    code, output = check(["minio/minio"])

    assert code == 0, output
    assert tracker_files(project) == ["backlog/archived-repo-minio-minio.md"]
    issue = (project / ".tracker/backlog/archived-repo-minio-minio.md").read_text()
    assert "Status: needs-triage" in issue
    assert "https://github.com/minio/minio" in issue


def test_an_active_repo_gets_no_issue(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("apache/polaris")

    code, output = check(["apache/polaris"])

    assert code == 0, output
    assert tracker_files(project) == []
    assert "no upstream repo is archived" in output


def test_a_second_run_opens_no_duplicate_issue(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("minio/minio", archived=True)
    check(["minio/minio"])

    code, output = check(["minio/minio"])

    assert code == 0, output
    assert tracker_files(project) == ["backlog/archived-repo-minio-minio.md"]
    assert "minio/minio is archived; already tracked" in output


def test_an_issue_moved_out_of_the_backlog_still_counts_as_tracked(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("minio/minio", archived=True)
    check(["minio/minio"])
    moved = project / ".tracker/active/swap-store/issues/01-replace-minio.md"
    moved.parent.mkdir(parents=True)
    (project / ".tracker/backlog/archived-repo-minio-minio.md").rename(moved)

    code, output = check(["MinIO/MinIO"])

    assert code == 0, output
    assert tracker_files(project) == ["active/swap-store/issues/01-replace-minio.md"]


def test_dry_run_lists_the_issue_and_writes_nothing(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("minio/minio", archived=True)

    code, output = check(["minio/minio"], "--dry-run")

    assert code == 0, output
    assert "minio/minio is archived; would open" in output
    assert tracker_files(project) == []


def test_a_missing_repo_fails_the_check_after_the_others_are_handled(
    github: FakeGitHub, check: RunBake, project: Path
) -> None:
    github.add_repo("minio/minio", archived=True)

    code, output = check(["gone/away", "minio/minio"])

    assert code == 1
    assert "gone/away: not found on GitHub" in output
    assert tracker_files(project) == ["backlog/archived-repo-minio-minio.md"]
