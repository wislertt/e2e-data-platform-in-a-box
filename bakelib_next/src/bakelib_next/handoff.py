"""Carry a stopped Compose project's volumes between machines, as one tar archive per volume."""

import subprocess
from pathlib import Path

PROJECT_LABEL = "com.docker.compose.project"
VOLUME_LABEL = "com.docker.compose.volume"
SUFFIX = ".tar"


class HandoffError(RuntimeError):
    """A handoff refused to run; the message says why."""


def save_volumes(project: str, to: Path, image: str) -> list[str]:
    """Write every volume of the stopped `project` to `to` as `<volume>.tar`; return the volume names."""
    if to.exists() and any(to.iterdir()):
        raise HandoffError(f"{to} is not empty; save to an empty or new folder")
    _refuse_while_running(project, "save")
    to.mkdir(parents=True, exist_ok=True)
    volumes = _volumes(project)
    for key, name in volumes.items():
        with (to / f"{key}{SUFFIX}").open("wb") as archive:
            subprocess.run(
                _tar(image, name, "-cf", "-", "."), stdout=archive, check=True
            )
    return sorted(volumes)


def load_volumes(project: str, source: Path, image: str) -> list[str]:
    """Replace every volume of the stopped `project` with the archives in `source`; return the volume names."""
    archives = sorted(source.glob(f"*{SUFFIX}")) if source.is_dir() else []
    if not archives:
        raise HandoffError(f"no volume archives in {source}")
    _refuse_while_running(project, "load")
    for name in _volumes(project).values():
        subprocess.run(
            ["docker", "volume", "rm", name], check=True, capture_output=True
        )
    keys = []
    for archive in archives:
        key = archive.name.removesuffix(SUFFIX)
        name = f"{project}_{key}"
        subprocess.run(
            ["docker", "volume", "create", name]
            + ["--label", f"{PROJECT_LABEL}={project}"]
            + ["--label", f"{VOLUME_LABEL}={key}"],
            check=True,
            capture_output=True,
        )
        with archive.open("rb") as stream:
            subprocess.run(
                ["docker", "run", "--rm", "-i", "-v", f"{name}:/volume", image]
                + ["tar", "-C", "/volume", "-xf", "-"],
                stdin=stream,
                check=True,
            )
        keys.append(key)
    return keys


def _refuse_while_running(project: str, action: str) -> None:
    containers = subprocess.run(
        [
            "docker",
            "ps",
            "--all",
            "--quiet",
            "--filter",
            f"label={PROJECT_LABEL}={project}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    if containers:
        raise HandoffError(
            f"cannot {action} while Compose project {project} has containers;"
            " stop the core with `bake down` first"
        )


def _volumes(project: str) -> dict[str, str]:
    """Every volume of `project`, by its key in the Compose file."""
    lines = subprocess.run(
        ["docker", "volume", "ls", "--filter", f"label={PROJECT_LABEL}={project}"]
        + ["--format", f'{{{{.Name}}}} {{{{.Label "{VOLUME_LABEL}"}}}}'],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return {key: name for name, key in (line.split(" ", 1) for line in lines)}


def _tar(image: str, volume: str, *args: str) -> list[str]:
    return ["docker", "run", "--rm", "-v", f"{volume}:/volume:ro", image] + [
        "tar",
        "-C",
        "/volume",
        *args,
    ]
