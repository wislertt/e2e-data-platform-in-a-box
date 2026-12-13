import json
import os
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config

from object_store import DEFAULT_OBJECT_STORE, Compose, ObjectStore, get_store

LEAF = Path(__file__).parent.parent
REPO = LEAF.parent.parent.parent
MARKER_BUCKET = "raw-marker"
# keeps test runs from rewriting the developer's own .aws/config
LOCAL_AWS_CONFIG = (
    Path(tempfile.gettempdir()) / f"dpbox-test-aws-{uuid.uuid4().hex[:6]}" / "config"
)


@dataclass(frozen=True)
class StoreRun:
    project: str
    s3: Any
    before_second_up: list[dict[str, Any]]
    after_second_up: list[dict[str, Any]]


def bake(
    *args: str, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run `bake` as a developer would, outside this test's venv and Compose project."""
    child_env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("VIRTUAL_ENV", "COMPOSE_PROJECT_NAME")
    } | {"LOCAL_AWS_CONFIG": str(LOCAL_AWS_CONFIG)}
    return subprocess.run(
        ["bake", *args],
        cwd=cwd,
        env=child_env | (env or {}),
        capture_output=True,
        text=True,
        check=False,
    )


def bake_ok(*args: str, cwd: Path, env: dict[str, str] | None = None) -> str:
    result = bake(*args, cwd=cwd, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout + result.stderr


def store_under_test() -> ObjectStore:
    return get_store(os.environ.get("OBJECT_STORE", DEFAULT_OBJECT_STORE))


def s3_client(compose: Compose) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=f"http://{compose.s3_address()}",
        aws_access_key_id=compose.store.root_user,
        aws_secret_access_key=compose.store.root_secret,
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


def services(project: str) -> list[dict[str, Any]]:
    """Every container of `project`, running or not, as `docker compose ps` reports it."""
    result = subprocess.run(
        ["docker", "compose", "--project-name", project, "ps", "--all"]
        + ["--format", "json"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [json.loads(line) for line in result.stdout.splitlines() if line]
