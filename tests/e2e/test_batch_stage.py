"""Stage 2 through `bake e2e`, on a throwaway platform core removed with its volumes at the end."""

import os
import shutil
import subprocess
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from undercurrents.platform.core.catalog import catalog
from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.core.terraform import CORE_DIR

REPO = Path(__file__).parents[2]
PROJECT = "e2e-stage-batch-test"
ENV = "d"
CORE_SERVICES = {"store", "postgres", "polaris"}


def bake(*args: str) -> str:
    env = {**os.environ, "ENV": ENV, "COMPOSE_PROJECT_NAME": PROJECT}
    result = subprocess.run(
        ["bake", *args], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"bake {' '.join(args)} failed:\n{output}"
    return output


@pytest.fixture(scope="module")
def platform() -> Iterator[Platform]:
    bake("down", "--volumes")
    try:
        yield Platform(ENV, project=PROJECT)
    finally:
        bake("down", "--volumes")
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)


def hello_rows(platform: Platform) -> list[dict[str, object]]:
    table = catalog(platform, "sa-trino").load_table("raw.hello")
    return sorted(
        table.scan().to_arrow().to_pylist(), key=lambda r: r["_business_date"]
    )


def running_services(platform: Platform) -> set[str]:
    out = platform.compose.run("ps", "--services", "--status", "running", capture=True)
    return set(out.stdout.split())


def test_each_business_day_leaves_one_row_and_only_the_core_running(
    platform: Platform,
) -> None:
    before = datetime.now(UTC)

    bake("e2e", "--stage", "batch", "--business-day", "2026-12-10")
    bake("e2e", "--stage", "batch", "--business-day", "2026-12-11")
    first_load = hello_rows(platform)
    bake("e2e", "--stage", "batch", "--business-day", "2026-12-11")

    rows = hello_rows(platform)
    assert rows == first_load, "a rerun of a loaded business day changed its row"
    assert [r["_business_date"] for r in rows] == [
        date(2026, 12, 10),
        date(2026, 12, 11),
    ]
    assert {r["_source"] for r in rows} == {"stage-2-stub"}
    for row in rows:
        loaded_at = row["_loaded_at"]
        assert isinstance(loaded_at, datetime)
        assert loaded_at.utcoffset() == UTC.utcoffset(None)
        assert loaded_at >= before
    assert running_services(platform) == CORE_SERVICES
