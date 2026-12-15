import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from object_store.images import ENV_FILE
from object_store.store import (
    CONSOLE_CONTAINER_PORT,
    S3_CONTAINER_PORT,
    S3_SERVICE,
    ObjectStore,
)

Env = Literal["d", "n", "p"]
IN_NETWORK_S3_ENDPOINT = f"http://{S3_SERVICE}:{S3_CONTAINER_PORT}"


def env_code(env: str) -> Env:
    """`env` as the plain `d`, `n` or `p` the naming functions take."""
    # str() first: an env class such as bakelib's GcpLandingZoneEnv never equals a plain str
    match str(env):
        case "d" | "n" | "p" as code:
            return code
    raise ValueError(f"env {env!r} is not one of d, n or p")


def project_name(env: Env, worktree: Path) -> str:
    """One Compose project per environment and worktree, so two worktrees never share containers."""
    digest = hashlib.sha256(str(worktree.resolve()).encode()).hexdigest()[:4]
    return f"dpbox-{env}-{digest}"


def worktree_root(path: Path) -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=path,
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(result.stdout.strip())


def current_project(env: Env, path: Path, override: str = "") -> str:
    """`override` when set, else the project of the worktree that holds `path`."""
    return override or project_name(env, worktree_root(path))


def project_down_command(project: str, volumes: bool) -> list[str]:
    """Stop every component's containers in `project`; with `volumes` also delete its data."""
    return [
        "docker",
        "compose",
        "--project-name",
        project,
        "down",
        *(["--volumes"] if volumes else []),
    ]


def project_network(project: str) -> str:
    """The Docker network of `project`, on which containers reach the store at `IN_NETWORK_S3_ENDPOINT`."""
    return f"{project}_default"


def store_running(project: str) -> bool:
    """Whether the object store's service is running in `project`."""
    result = subprocess.run(
        ["docker", "compose", "--project-name", project, "ps"]
        + ["--status", "running", "--services"],
        capture_output=True,
        text=True,
        check=True,
    )
    return S3_SERVICE in result.stdout.split()


@dataclass(frozen=True)
class Compose:
    project: str
    store: ObjectStore

    def command(self, *args: str) -> list[str]:
        return [
            "docker",
            "compose",
            "--project-name",
            self.project,
            "--env-file",
            str(ENV_FILE),
            "--file",
            str(self.store.compose_file),
            *args,
        ]

    def env(self) -> dict[str, str]:
        return {
            **os.environ,
            "STORE_ROOT_USER": self.store.root_user,
            "STORE_ROOT_SECRET": self.store.root_secret,
        }

    def up_command(self) -> list[str]:
        return self.command("up", "--detach", "--wait", S3_SERVICE)

    def down_command(self, volumes: bool) -> list[str]:
        return self.command("down", *(["--volumes"] if volumes else []))

    def s3_address(self) -> str:
        """The `host:port` Compose bound to the store's S3 port, for example `127.0.0.1:55012`."""
        return self._address(S3_CONTAINER_PORT)

    def console_url(self) -> str | None:
        """The store's web console, or None when the store has none."""
        if self.store.console_path is None:
            return None
        return (
            f"http://{self._address(CONSOLE_CONTAINER_PORT)}{self.store.console_path}"
        )

    def _address(self, container_port: int) -> str:
        result = subprocess.run(
            self.command("port", S3_SERVICE, str(container_port)),
            env=self.env(),
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
