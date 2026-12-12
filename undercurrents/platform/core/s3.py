from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


class S3:
    """An S3 client for one store endpoint, path-style."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        region: str,
        session_token: str | None = None,
    ):
        self.client: Any = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            aws_session_token=session_token,
            region_name=region,
            config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
        )

    def ensure_bucket(self, name: str) -> bool:
        """Create the bucket if missing; return whether it was created."""
        try:
            self.client.head_bucket(Bucket=name)
            return False
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") not in (
                "404",
                "NoSuchBucket",
                "NotFound",
            ):
                raise
        self.client.create_bucket(Bucket=name)
        return True

    def bucket_names(self) -> list[str]:
        return [
            b["Name"]
            for b in self.client.list_buckets().get("Buckets", [])
            if "Name" in b
        ]
