import io
from datetime import UTC, date, datetime
from typing import Any

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.config import Config

# TODO(P0 PR 07): replace this stub with a Spark job writing raw.hello
SOURCE = "batch-ingest.hello-stub"
SCHEMA = pa.schema(
    [
        ("greeting", pa.string()),
        ("_logical_date", pa.date32()),
        ("_loaded_at", pa.timestamp("us", tz="UTC")),
        ("_source", pa.string()),
    ]
)


def s3_client(endpoint: str) -> Any:
    """An S3 client for `endpoint`, with the keys from the AWS config the object store leaf writes."""
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


def day_prefix(logical_date: date) -> str:
    return f"hello/_logical_date={logical_date.isoformat()}/"


def write_hello(s3: Any, bucket: str, logical_date: date, loaded_at: datetime) -> bool:
    """Land one row for `logical_date` in `bucket`, unless that day already has an object; return whether it wrote."""
    prefix = day_prefix(logical_date)
    if s3.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1).get("KeyCount"):
        return False
    table = pa.table(
        {
            "greeting": [f"hello from {logical_date.isoformat()}"],
            "_logical_date": [logical_date],
            "_loaded_at": [loaded_at.astimezone(UTC)],
            "_source": [SOURCE],
        },
        schema=SCHEMA,
    )
    body = io.BytesIO()
    pq.write_table(table, body)
    s3.put_object(Bucket=bucket, Key=f"{prefix}part-0.parquet", Body=body.getvalue())
    return True
