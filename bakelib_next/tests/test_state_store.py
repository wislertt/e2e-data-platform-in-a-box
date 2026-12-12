from pathlib import Path

import pytest
from conftest import FakeGitHub, RunBake

STATE_BAKEFILE = """\
import shutil
from pathlib import Path

from bake import Bakebook
from bakelib_next.state_store import StateSpace

WORK = Path("work")


class AppBakebook(StateSpace, Bakebook):
    def _get_state_name(self) -> str:
        return "state-p"

    def _pack_state(self, folder: Path) -> None:
        shutil.copytree(WORK, folder, dirs_exist_ok=True)

    def _unpack_state(self, folder: Path | None) -> None:
        shutil.rmtree(WORK, ignore_errors=True)
        WORK.mkdir()
        if folder is not None:
            shutil.copytree(folder, WORK, dirs_exist_ok=True)


bakebook = AppBakebook()
"""


@pytest.fixture(params=["local", "github-release"])
def state(
    request: pytest.FixtureRequest,
    run_bakefile: RunBake,
    monkeypatch: pytest.MonkeyPatch,
) -> RunBake:
    """Run `bake state <args>` on a bakebook whose state is the `work` folder, on each backend."""
    monkeypatch.setenv("STATE_BACKEND", request.param)
    if request.param == "github-release":
        request.getfixturevalue("github")
        monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")

    def run(*args: str, dry_run: bool = False) -> tuple[int, str]:
        flags = ["--dry-run"] if dry_run else []
        return run_bakefile(STATE_BAKEFILE, *flags, "state", *args)

    return run


def work_day(project: Path, day: str) -> None:
    """Make the work folder hold the state after `day`."""
    work = project / "work"
    work.mkdir(exist_ok=True)
    (work / "day.txt").write_text(day)


def restored_day(project: Path) -> str | None:
    day = project / "work" / "day.txt"
    return day.read_text() if day.exists() else None


def test_pull_restores_the_state_push_saved(state: RunBake, project: Path) -> None:
    work_day(project, "2026-12-10")
    code, output = state("push", "--label", "2026-12-10")
    assert code == 0, output
    work_day(project, "broken")

    code, output = state("pull")

    assert code == 0, output
    assert restored_day(project) == "2026-12-10"
    assert "restored state-p-000001-2026-12-10" in output


def push_days(state: RunBake, project: Path, *days: str) -> None:
    for day in days:
        work_day(project, day)
        code, output = state("push", "--label", day)
        assert code == 0, output


def listed(state: RunBake) -> list[str]:
    code, output = state("list")
    assert code == 0, output
    return [line for line in output.splitlines() if line.startswith("state-p-")]


def test_pull_with_no_state_saved_empties_the_state(
    state: RunBake, project: Path
) -> None:
    work_day(project, "2026-12-10")

    code, output = state("pull")

    assert code == 0, output
    assert restored_day(project) is None
    assert "no state saved" in output


def test_push_keeps_exactly_the_newest_three_snapshots(
    state: RunBake, project: Path
) -> None:
    push_days(state, project, "2026-12-10", "2026-12-11", "2026-12-12")
    work_day(project, "2026-12-13")

    code, output = state("push", "--label", "2026-12-13")

    assert code == 0, output
    assert "dropped state-p-000001-2026-12-10.tar.gz" in output
    assert listed(state) == [
        "state-p-000004-2026-12-13.tar.gz",
        "state-p-000003-2026-12-12.tar.gz",
        "state-p-000002-2026-12-11.tar.gz",
    ]
    state("pull")
    assert restored_day(project) == "2026-12-13"


def test_rollback_makes_the_previous_snapshot_the_one_pull_restores(
    state: RunBake, project: Path
) -> None:
    push_days(state, project, "2026-12-10", "2026-12-11", "2026-12-12")

    code, output = state("rollback")

    assert code == 0, output
    assert "dropped state-p-000003-2026-12-12.tar.gz" in output
    state("pull")
    assert restored_day(project) == "2026-12-11"


def test_the_next_push_after_a_rollback_continues_from_the_restored_snapshot(
    state: RunBake, project: Path
) -> None:
    push_days(state, project, "2026-12-10", "2026-12-11", "2026-12-12")
    state("rollback", "--to", "state-p-000001-2026-12-10.tar.gz")
    state("pull")
    assert restored_day(project) == "2026-12-10"

    push_days(state, project, "2026-12-11")

    assert listed(state) == [
        "state-p-000002-2026-12-11.tar.gz",
        "state-p-000001-2026-12-10.tar.gz",
    ]


def test_rollback_with_no_older_snapshot_fails_and_keeps_the_state(
    state: RunBake, project: Path
) -> None:
    push_days(state, project, "2026-12-10")

    code, output = state("rollback")

    assert code == 1
    assert "no older snapshot" in output
    assert listed(state) == ["state-p-000001-2026-12-10.tar.gz"]


def test_dry_run_rollback_drops_nothing(state: RunBake, project: Path) -> None:
    push_days(state, project, "2026-12-10", "2026-12-11")

    code, output = state("rollback", dry_run=True)

    assert code == 0, output
    assert "would drop state-p-000002-2026-12-11.tar.gz" in output
    assert len(listed(state)) == 2


def test_reset_drops_every_snapshot_so_the_next_pull_starts_empty(
    state: RunBake, project: Path
) -> None:
    push_days(state, project, "2026-12-10", "2026-12-11")

    code, output = state("reset")

    assert code == 0, output
    assert listed(state) == []
    state("pull")
    assert restored_day(project) is None


def test_dry_run_reset_drops_nothing(state: RunBake, project: Path) -> None:
    push_days(state, project, "2026-12-10")

    code, output = state("reset", dry_run=True)

    assert code == 0, output
    assert "would drop state-p-000001-2026-12-10.tar.gz" in output
    assert listed(state) == ["state-p-000001-2026-12-10.tar.gz"]


def test_github_release_snapshots_are_assets_of_one_state_prerelease(
    github: FakeGitHub,
    run_bakefile: RunBake,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STATE_BACKEND", "github-release")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    work_day(project, "2026-12-10")

    code, output = run_bakefile(
        STATE_BAKEFILE, "state", "push", "--label", "2026-12-10"
    )

    assert code == 0, output
    assert github["releases"] == {
        "state": {
            "prerelease": True,
            "latest": False,
            "assets": ["state-p-000001-2026-12-10.tar.gz"],
        }
    }
