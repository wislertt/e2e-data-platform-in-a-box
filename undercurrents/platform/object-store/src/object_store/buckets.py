from typing import Any

import boto3
from botocore.config import Config

from object_store.store import ObjectStore


def s3_client(store: ObjectStore, s3_address: str) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=f"http://{s3_address}",
        aws_access_key_id=store.root_user,
        aws_secret_access_key=store.root_secret,
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


def create_buckets(s3: Any, names: list[str]) -> list[str]:
    """Create each bucket in `names` that does not exist yet, and return the ones created."""
    existing = {bucket["Name"] for bucket in s3.list_buckets()["Buckets"]}
    created = [name for name in names if name not in existing]
    for name in created:
        s3.create_bucket(Bucket=name)
    return created
