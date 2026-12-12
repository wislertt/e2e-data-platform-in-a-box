import os
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from undercurrents.platform.core.catalog import catalog
from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.core.terraform import CORE_DIR

REPO = Path(__file__).parents[2]
PROJECT = "e2e-conformance"
ENV = "d"

__all__ = ["CoreRun", "catalog"]


@dataclass(frozen=True)
class CoreRun:
    platform: Platform
    first_up: str
    second_up: str


def bake(*args: str) -> str:
    env = {**os.environ, "ENV": ENV, "COMPOSE_PROJECT_NAME": PROJECT}
    result = subprocess.run(
        ["bake", *args], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"bake {' '.join(args)} failed:\n{output}"
    return output


@pytest.fixture(scope="session")
def core() -> Iterator[CoreRun]:
    """A throwaway platform core brought up twice by `bake up`, removed with its volumes at the end."""
    bake("down", "--volumes")
    try:
        first = bake("up")
        second = bake("up")
        platform = Platform(
            ENV, object_store=os.environ.get("OBJECT_STORE", "rustfs"), project=PROJECT
        )
        yield CoreRun(platform, first, second)
    finally:
        bake("down", "--volumes")
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)
