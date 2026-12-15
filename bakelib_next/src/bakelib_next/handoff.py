"""Carry a stopped Compose project's volumes between machines, as one tar archive per volume."""

import json
import subprocess
from pathlib import Path

PROJECT_LABEL = "com.docker.compose.project"
VOLUME_LABEL = "com.docker.compose.volume"
ARCHIVE_SUFFIX = ".tar"
MANIFEST = "volumes.json"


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
        with (to / f"{key}{ARCHIVE_SUFFIX}").open("wb") as archive:
            subprocess.run(
                _tar(image, f"{name}:/volume:ro", "-cf", "-", "."),
                stdout=archive,
                check=True,
            )
    manifest = {"project": project, "volumes": volumes}
    (to / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return sorted(volumes)


def load_volumes(project: str, source: Path, image: str) -> list[str]:
    """Replace every volume of the stopped `project` with the archives in `source`, under the names they were saved from; return the volume names."""
    manifest = source / MANIFEST
    if not manifest.is_file():
        raise HandoffError(f"no volume archives in {source}")
    saved = json.loads(manifest.read_text())
    volumes = {
        key: _compose_name(name, key, saved["project"], project)
        for key, name in saved["volumes"].items()
    }
    _refuse_while_running(project, "load")
    for name in _volumes(project).values():
        subprocess.run(
            ["docker", "volume", "rm", name], check=True, capture_output=True
        )
    for key, name in sorted(volumes.items()):
        subprocess.run(
            ["docker", "volume", "create", name]
            + ["--label", f"{PROJECT_LABEL}={project}"]
            + ["--label", f"{VOLUME_LABEL}={key}"],
            check=True,
            capture_output=True,
        )
        with (source / f"{key}{ARCHIVE_SUFFIX}").open("rb") as archive:
            subprocess.run(
                _tar(image, f"{name}:/volume", "-xf", "-"), stdin=archive, check=True
            )
    return sorted(volumes)


def _compose_name(name: str, key: str, saved_project: str, project: str) -> str:
    """The name Compose gives `key` in `project`: its own when the Compose file sets `name:`, else `<project>_<key>`."""
    return f"{project}_{key}" if name == f"{saved_project}_{key}" else name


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
    """Every volume of `project`, its name by its key in the Compose file."""
    lines = subprocess.run(
        ["docker", "volume", "ls", "--filter", f"label={PROJECT_LABEL}={project}"]
        + ["--format", f'{{{{.Name}}}} {{{{.Label "{VOLUME_LABEL}"}}}}'],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return {key: name for name, key in (line.split(" ", 1) for line in lines)}


def _tar(image: str, mount: str, *args: str) -> list[str]:
    """`tar` with `args` on the volume `mount` puts at `/volume`, in `image`, streaming the archive on stdin or stdout."""
    return [
        "docker",
        "run",
        "--rm",
        "-i",
        "-v",
        mount,
        image,
        "tar",
        "-C",
        "/volume",
        *args,
    ]
