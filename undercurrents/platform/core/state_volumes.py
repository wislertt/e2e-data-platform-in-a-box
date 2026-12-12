"""The state volumes (the object store's and Polaris's Postgres) packed into tar files and back, for a handoff
between stages that run on different machines."""

import json
import subprocess
from pathlib import Path

from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.stores.protocol import S3_SERVICE

# the Postgres image carries GNU tar, so no extra image is pinned for the copy
TAR_SERVICE = "postgres"


def volume_names(platform: Platform) -> dict[str, str]:
    """Each state volume's Compose key and its Docker name."""
    config = json.loads(
        platform.compose.run("config", "--format", "json", capture=True).stdout
    )
    return {key: config["volumes"][key]["name"] for key in platform.state_volumes()}


def pack(platform: Platform, to: Path) -> list[Path]:
    """Stop the platform, then write one tar per state volume into `to`."""
    platform.down()
    to = to.resolve()
    to.mkdir(parents=True, exist_ok=True)
    archives = []
    for key, name in volume_names(platform).items():
        _tar(platform, name, to, "--create", "--file", f"/handoff/{key}.tar", ".")
        archives.append(to / f"{key}.tar")
    return archives


def unpack(platform: Platform, source: Path) -> None:
    """Create the state volumes from the tars in `source`; the volumes must not exist yet."""
    source = source.resolve()
    names = volume_names(platform)
    if existing := [name for name in names.values() if _volume_exists(name)]:
        raise FileExistsError(
            f"state volumes {existing} exist; run `bake down --volumes` first"
        )
    missing = [key for key in names if not (source / f"{key}.tar").is_file()]
    if missing:
        raise FileNotFoundError(f"no tar for state volumes {missing} in {source}")
    # Compose creates the volumes with its own labels, so a later `up` adopts them
    platform.compose.run("create", S3_SERVICE, "postgres")
    for key, name in names.items():
        _tar(
            platform,
            name,
            source,
            "--extract",
            "--same-permissions",
            "--file",
            f"/handoff/{key}.tar",
        )


def _tar(platform: Platform, volume: str, folder: Path, *args: str) -> None:
    platform.compose.run(
        "run",
        "--rm",
        "--no-deps",
        "--entrypoint",
        "tar",
        "--volume",
        f"{volume}:/state",
        "--volume",
        f"{folder}:/handoff",
        TAR_SERVICE,
        "--directory",
        "/state",
        "--numeric-owner",
        *args,
    )


def _volume_exists(name: str) -> bool:
    inspected = subprocess.run(
        ["docker", "volume", "inspect", name], capture_output=True, check=False
    )
    return inspected.returncode == 0
