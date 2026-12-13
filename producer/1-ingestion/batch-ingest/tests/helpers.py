import configparser
import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config

LEAF = Path(__file__).parent.parent
OBJECT_STORE_LEAF = LEAF.parents[2] / "undercurrents" / "platform" / "object-store"
PROJECT = f"dpbox-test-{uuid.uuid4().hex[:6]}"
# keeps test runs from rewriting the developer's own .aws/config
LOCAL_AWS_CONFIG = (
    Path(tempfile.gettempdir()) / f"dpbox-test-aws-{uuid.uuid4().hex[:6]}" / "config"
)


def bake(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run `bake` as a developer would, in the session's own Compose project and AWS config."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("VIRTUAL_ENV", "AWS_CONFIG_FILE", "AWS_SHARED_CREDENTIALS_FILE")
    } | {
        "COMPOSE_PROJECT_NAME": PROJECT,
        "LOCAL_AWS_CONFIG": str(LOCAL_AWS_CONFIG),
        "AWS_CONFIG_FILE": str(LOCAL_AWS_CONFIG),
        "AWS_SHARED_CREDENTIALS_FILE": str(LOCAL_AWS_CONFIG),
    }
    return subprocess.run(
        ["bake", *args], cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


def bake_ok(*args: str, cwd: Path) -> str:
    result = bake(*args, cwd=cwd)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout + result.stderr


def s3_endpoint() -> str:
    """The endpoint the object store leaf's `up` wrote to the session's AWS config."""
    config = configparser.ConfigParser()
    config.read(LOCAL_AWS_CONFIG)
    return config["default"]["endpoint_url"]


def s3_client() -> Any:
    config = configparser.ConfigParser()
    config.read(LOCAL_AWS_CONFIG)
    profile = config["default"]
    return boto3.client(
        "s3",
        endpoint_url=profile["endpoint_url"],
        aws_access_key_id=profile["aws_access_key_id"],
        aws_secret_access_key=profile["aws_secret_access_key"],
        region_name=profile["region"],
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


def write_hello(
    logical_date: str, loaded_at: str, bucket: str
) -> subprocess.CompletedProcess[str]:
    return bake(
        "write-hello",
        "--logical-date",
        logical_date,
        "--loaded-at",
        loaded_at,
        "--raw-bucket",
        bucket,
        "--s3-endpoint",
        s3_endpoint(),
        cwd=LEAF,
    )
