"""The whole chain through `bake e2e`, on a real object store in a Compose project of its own; needs Docker."""

import os
import re
import shutil
import tempfile
import uuid
from collections.abc import Generator
from html.parser import HTMLParser
from pathlib import Path

import pytest

from bakefile import built_site_dir
from tests.helpers import run_bake

# CI names the project, so it knows where to find the built site to upload
PROJECT = os.environ.get("E2E_COMPOSE_PROJECT") or f"dpbox-test-{uuid.uuid4().hex[:6]}"
AWS_CONFIG = Path(tempfile.mkdtemp(prefix="dpbox-test-aws-")) / "config"


def bake(*args: str) -> None:
    """Run root `bake` in this test's own Compose project and AWS config, and require it to pass."""
    code, output = run_bake(
        *args,
        env={
            "ENV": "d",
            "COMPOSE_PROJECT_NAME": PROJECT,
            "LOCAL_AWS_CONFIG": str(AWS_CONFIG),
        },
    )
    assert code == 0, f"bake {' '.join(args)} failed:\n{output}"


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.by_test_id: dict[str, str] = {}
        self.links: list[str] = []
        self._open: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        self._open = found.get("data-testid")
        self.links += [v for k, v in attrs if k in ("href", "src") and v]

    def handle_data(self, data: str) -> None:
        if self._open:
            self.by_test_id[self._open] = data.strip()
            self._open = None


def built_page() -> _Page:
    page = _Page()
    page.feed((built_site_dir(PROJECT) / "index.html").read_text())
    return page


def row_count_and_last_logical_date() -> tuple[str, str]:
    page = built_page()
    return page.by_test_id["row-count"], page.by_test_id["last-logical-date"]


@pytest.fixture(scope="module")
def project_stopped_afterwards() -> Generator[None]:
    try:
        yield
    finally:
        bake("down", "--volumes")
        shutil.rmtree(AWS_CONFIG.parent, ignore_errors=True)


@pytest.mark.usefixtures("project_stopped_afterwards")
def test_two_logical_dates_grow_the_page_and_a_rerun_keeps_it() -> None:
    bake("e2e", "--logical-date", "2026-01-01")
    assert row_count_and_last_logical_date() == ("1", "2026-01-01")

    bake("e2e", "--logical-date", "2026-01-02")
    assert row_count_and_last_logical_date() == ("2", "2026-01-02")

    bake("e2e", "--logical-date", "2026-01-02")
    assert row_count_and_last_logical_date() == ("2", "2026-01-02")

    local_links = [
        link for link in built_page().links if not re.match(r"[a-z]+:", link)
    ]
    assert local_links
    assert all(
        link.startswith("/e2e-data-platform-in-a-box/d/") for link in local_links
    ), local_links
