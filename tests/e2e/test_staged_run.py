"""The staged run seam: `bake e2e` runs every stage for a business day, on a throwaway platform core."""

import html
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest

from undercurrents.platform.core.catalog import catalog
from undercurrents.platform.core.platform_core import SITE_EXPORT_BUCKET, Platform
from undercurrents.platform.core.terraform import CORE_DIR
from undercurrents.platform.stages.site.stage import site_dir

REPO = Path(__file__).parents[2]
PROJECT = "e2e-staged-run-test"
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


@dataclass(frozen=True)
class Page:
    row_count: int
    last_business_day: date


def built_page(platform: Platform) -> Page:
    text = html.unescape(
        re.sub(r"<[^>]+>", " ", (site_dir(platform) / "index.html").read_text())
    )
    rows = re.search(r"Rows:\s+(\d+)", text)
    last = re.search(r"Last business day:\s+(\d{4}-\d{2}-\d{2})", text)
    assert rows and last, f"page shows no row count or last business day:\n{text}"
    return Page(int(rows.group(1)), date.fromisoformat(last.group(1)))


def local_asset_links(platform: Platform) -> set[str]:
    page = (site_dir(platform) / "index.html").read_text()
    links = re.findall(r'(?:src|href)="([^"]+)"', page)
    return {link for link in links if not re.match(r"[a-z]+:", link)}


def hello_days(platform: Platform) -> list[date]:
    table = catalog(platform, "sa-trino").load_table("raw.hello")
    return sorted(r["_business_date"] for r in table.scan().to_arrow().to_pylist())


def exp_objects(platform: Platform) -> list[str]:
    listed = platform.s3_root().client.list_objects_v2(
        Bucket=platform.config.bucket(SITE_EXPORT_BUCKET)
    )
    return [o["Key"] for o in listed.get("Contents", [])]


def running_services(platform: Platform) -> set[str]:
    out = platform.compose.run("ps", "--services", "--status", "running", capture=True)
    return set(out.stdout.split())


@pytest.fixture(scope="module")
def platform() -> Iterator[Platform]:
    bake("down", "--volumes")
    platform = Platform(ENV, project=PROJECT)
    try:
        yield platform
    finally:
        bake("down", "--volumes")
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)
        shutil.rmtree(site_dir(platform), ignore_errors=True)


def test_two_business_days_grow_the_page_from_one_row_to_two(
    platform: Platform,
) -> None:
    output = bake("e2e", "--business-day", "2026-12-10")
    assert output.index("stage-batch") < output.index("stage-site")
    assert built_page(platform) == Page(1, date(2026, 12, 10))
    links = local_asset_links(platform)
    assert links, "page links no assets"
    assert all(link.startswith("/d/") for link in links), links
    assert (site_dir(platform) / "exp" / "exp__hello.parquet").is_file()

    bake("e2e", "--business-day", "2026-12-11")
    assert built_page(platform) == Page(2, date(2026, 12, 11))

    bake("e2e", "--business-day", "2026-12-11")
    assert built_page(platform) == Page(2, date(2026, 12, 11))
    assert hello_days(platform) == [date(2026, 12, 10), date(2026, 12, 11)]
    assert exp_objects(platform) == ["exp__hello.parquet"]
    assert running_services(platform) == CORE_SERVICES


def test_a_run_with_no_state_rebuilds_from_the_seed(platform: Platform) -> None:
    bake("down", "--volumes")

    bake("e2e", "--business-day", "2026-12-14")

    assert built_page(platform) == Page(1, date(2026, 12, 14))
    assert hello_days(platform) == [date(2026, 12, 14)]


def test_stage_5_sees_the_row_stage_2_wrote_through_the_packed_state(
    platform: Platform, tmp_path: Path
) -> None:
    # the CI handoff: each stage is its own job, and only the packed volumes travel between them
    bake("down", "--volumes")
    bake("e2e", "--business-day", "2026-12-15", "--stage", "batch")

    bake("pack-state", "--to", str(tmp_path))
    assert running_services(platform) == set()
    bake("down", "--volumes")
    bake("unpack-state", "--from", str(tmp_path))
    bake("e2e", "--business-day", "2026-12-15", "--stage", "site")

    assert built_page(platform) == Page(1, date(2026, 12, 15))
