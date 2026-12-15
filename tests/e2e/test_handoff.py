"""`bake handoff` on Compose project volumes made by hand, named as Compose would; needs Docker."""

import subprocess
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest

from bakefile import busybox_image
from tests.helpers import run_bake

PROJECT = f"dpbox-test-{uuid.uuid4().hex[:6]}"
OTHER_PROJECT = f"{PROJECT}-other"
PROJECT_LABEL = "com.docker.compose.project"


def docker(*args: str, stdin: str | None = None) -> str:
    return subprocess.run(
        ["docker", *args], input=stdin, capture_output=True, text=True, check=True
    ).stdout


def bake(*args: str, project: str = PROJECT) -> None:
    code, output = run_bake(*args, env={"ENV": "d", "COMPOSE_PROJECT_NAME": project})
    assert code == 0, f"bake {' '.join(args)} failed:\n{output}"


def volume_file(volume: str) -> str:
    return docker(
        "run",
        "--rm",
        "-v",
        f"{volume}:/volume:ro",
        busybox_image(""),
        "cat",
        "/volume/file",
    )


def project_volume(name: str, key: str) -> str:
    """Create the volume Compose creates for `key` in PROJECT under `name`, holding `/file`."""
    docker(
        "volume",
        "create",
        name,
        "--label",
        f"{PROJECT_LABEL}={PROJECT}",
        "--label",
        f"com.docker.compose.volume={key}",
    )
    docker(
        "run",
        "--rm",
        "-i",
        "-v",
        f"{name}:/volume",
        busybox_image(""),
        "sh",
        "-c",
        "cat > /volume/file",
        stdin=name,
    )
    return name


@pytest.fixture(autouse=True)
def volumes_removed_afterwards() -> Generator[None]:
    yield
    for project in (PROJECT, OTHER_PROJECT):
        listed = docker(
            "volume", "ls", "--quiet", "--filter", f"label={PROJECT_LABEL}={project}"
        )
        for name in listed.split():
            docker("volume", "rm", name)


def test_load_restores_a_volume_whose_compose_file_names_it_under_that_name(
    tmp_path: Path,
) -> None:
    named = project_volume(f"{PROJECT}-named-in-compose-file", "data")
    bake("handoff", "save", "--to", str(tmp_path / "saved"))
    docker("volume", "rm", named)

    bake("handoff", "load", "--from", str(tmp_path / "saved"))

    assert volume_file(named) == named


def test_load_into_another_project_renames_a_default_named_volume_to_it(
    tmp_path: Path,
) -> None:
    default = project_volume(f"{PROJECT}_data", "data")
    bake("handoff", "save", "--to", str(tmp_path / "saved"))

    bake("handoff", "load", "--from", str(tmp_path / "saved"), project=OTHER_PROJECT)

    assert volume_file(f"{OTHER_PROJECT}_data") == default
