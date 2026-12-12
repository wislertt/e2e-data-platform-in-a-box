"""`p` across business days: each run restores the state store's newest snapshot, runs the day and pushes the state back."""

import os
import shutil
import subprocess
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path

import pytest
from test_staged_run import Page, built_page, local_asset_links

from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.core.terraform import CORE_DIR
from undercurrents.platform.stages.site.stage import site_dir

REPO = Path(__file__).parents[2]
PROJECT = "e2e-p-state-test"

Bake = Callable[..., str]


@pytest.fixture(scope="module")
def state_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("state")


@pytest.fixture(scope="module")
def bake(state_dir: Path) -> Iterator[Bake]:
    env = {
        **os.environ,
        "ENV": "p",
        "COMPOSE_PROJECT_NAME": PROJECT,
        "STATE_BACKEND": "local",
        "STATE_LOCAL_DIR": str(state_dir),
    }

    def run(*args: str) -> str:
        result = subprocess.run(
            ["bake", *args],
            cwd=REPO,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        output = result.stdout + result.stderr
        assert result.returncode == 0, f"bake {' '.join(args)} failed:\n{output}"
        return output

    run("down", "--volumes")
    try:
        yield run
    finally:
        run("down", "--volumes")
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)
        shutil.rmtree(site_dir(Platform("p", project=PROJECT)), ignore_errors=True)


@pytest.fixture(scope="module")
def platform() -> Platform:
    return Platform("p", project=PROJECT)


def run_p(bake: Bake, day: str) -> str:
    """One `p` run as CI does it, on a machine that keeps nothing between runs."""
    output = bake("state", "pull")
    output += bake("e2e", "--business-day", day, "--catch-up")
    output += bake("state", "push", "--label", day)
    bake("down", "--volumes")
    return output


def snapshots(bake: Bake) -> list[str]:
    return [
        line
        for line in bake("state", "list").splitlines()
        if line.startswith("state-p-")
    ]


def test_two_p_business_days_show_two_rows_on_the_root_site(
    bake: Bake, platform: Platform
) -> None:
    run_p(bake, "2026-12-10")

    output = run_p(bake, "2026-12-11")

    assert "restored state-p-000001-2026-12-10.tar.gz" in output
    assert built_page(platform) == Page(2, date(2026, 12, 11))
    links = local_asset_links(platform)
    assert links, "page links no assets"
    assert all(
        link.startswith("/") and not link.startswith(("/d/", "/n/", "/p/"))
        for link in links
    ), links
    assert snapshots(bake) == [
        "state-p-000002-2026-12-11.tar.gz",
        "state-p-000001-2026-12-10.tar.gz",
    ]


def test_a_missed_business_day_is_caught_up_one_day_at_a_time(
    bake: Bake, platform: Platform
) -> None:
    output = run_p(bake, "2026-12-13")

    assert output.index("stage-batch-2026-12-12") < output.index(
        "stage-batch-2026-12-13"
    )
    assert built_page(platform) == Page(4, date(2026, 12, 13))
    assert snapshots(bake)[0] == "state-p-000003-2026-12-13.tar.gz"


def test_the_next_run_after_a_rollback_continues_from_the_older_snapshot(
    bake: Bake, platform: Platform
) -> None:
    bake("state", "rollback", "--to", "state-p-000002-2026-12-11.tar.gz")

    run_p(bake, "2026-12-12")

    assert built_page(platform) == Page(3, date(2026, 12, 12))
    run_p(bake, "2026-12-13")
    assert snapshots(bake) == [
        "state-p-000004-2026-12-13.tar.gz",
        "state-p-000003-2026-12-12.tar.gz",
        "state-p-000002-2026-12-11.tar.gz",
    ]


def test_the_next_run_after_a_reset_rebuilds_from_the_seed(
    bake: Bake, platform: Platform
) -> None:
    bake("state", "reset")

    output = run_p(bake, "2026-12-15")

    assert "no state saved" in output
    assert built_page(platform) == Page(1, date(2026, 12, 15))
