"""The whole chain through `bake e2e`, on a real object store in a Compose project of its own; needs Docker."""

import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Generator
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
# CI names the project, so it knows where to find the built site to upload
PROJECT = os.environ.get("E2E_COMPOSE_PROJECT") or f"dpbox-test-{uuid.uuid4().hex[:6]}"
AWS_CONFIG = Path(tempfile.mkdtemp(prefix="dpbox-test-aws-")) / "config"


def site_dir(compose_project: str) -> Path:
    spec = importlib.util.spec_from_file_location(
        "site_bakefile", REPO / "consumer" / "site" / "bakefile.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.site_dir(compose_project)


def bake(*args: str) -> str:
    """Run root `bake` as a developer would, in this test's own Compose project and AWS config."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("VIRTUAL_ENV", "COMPOSE_PROJECT_NAME")
    } | {
        "ENV": "d",
        "COMPOSE_PROJECT_NAME": PROJECT,
        "LOCAL_AWS_CONFIG": str(AWS_CONFIG),
    }
    result = subprocess.run(
        ["bake", *args], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"bake {' '.join(args)} failed:\n{output}"
    return output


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
    page.feed((site_dir(PROJECT) / "index.html").read_text())
    return page


def figures() -> tuple[str, str]:
    page = built_page()
    return page.by_test_id["row-count"], page.by_test_id["last-logical-date"]


@pytest.fixture(scope="module")
def chain() -> Generator[None]:
    try:
        yield
    finally:
        bake("down", "--volumes")
        shutil.rmtree(AWS_CONFIG.parent, ignore_errors=True)


@pytest.mark.usefixtures("chain")
def test_two_logical_dates_grow_the_page_and_a_rerun_keeps_it() -> None:
    bake("e2e", "--logical-date", "2026-01-01")
    assert figures() == ("1", "2026-01-01")

    bake("e2e", "--logical-date", "2026-01-02")
    assert figures() == ("2", "2026-01-02")

    bake("e2e", "--logical-date", "2026-01-02")
    assert figures() == ("2", "2026-01-02")

    local_links = [
        link for link in built_page().links if not re.match(r"[a-z]+:", link)
    ]
    assert local_links
    assert all(link.startswith("/d/") for link in local_links), local_links
