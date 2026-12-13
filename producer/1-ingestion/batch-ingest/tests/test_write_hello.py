import io
import uuid
from datetime import UTC, date, datetime
from typing import Any

import pyarrow.parquet as pq
from helpers import write_hello


def new_bucket(s3: Any) -> str:
    name = f"raw-hello-{uuid.uuid4().hex[:6]}"
    s3.create_bucket(Bucket=name)
    return name


def day_objects(s3: Any, bucket: str, day: str) -> list[str]:
    listed = s3.list_objects_v2(Bucket=bucket, Prefix=f"hello/_logical_date={day}/")
    return [item["Key"] for item in listed.get("Contents", [])]


def read_rows(s3: Any, bucket: str, key: str) -> list[dict[str, Any]]:
    body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    return pq.read_table(io.BytesIO(body)).to_pylist()


def test_one_write_lands_one_row_with_the_metadata_columns(s3: Any) -> None:
    bucket = new_bucket(s3)
    result = write_hello("2026-01-01", "2026-12-13T08:30:00+00:00", bucket)
    assert result.returncode == 0, result.stdout + result.stderr
    [key] = day_objects(s3, bucket, "2026-01-01")
    [row] = read_rows(s3, bucket, key)
    assert row["_logical_date"] == date(2026, 1, 1)
    assert row["_loaded_at"] == datetime(2026, 12, 13, 8, 30, tzinfo=UTC)
    assert row["_source"] == "batch-ingest.hello-stub"
    assert row["greeting"]


def test_a_rerun_keeps_the_one_object_and_its_original_loaded_at(s3: Any) -> None:
    bucket = new_bucket(s3)
    first = write_hello("2026-01-02", "2026-12-13T08:30:00+00:00", bucket)
    rerun = write_hello("2026-01-02", "2026-12-14T09:00:00+00:00", bucket)
    assert first.returncode == 0, first.stdout + first.stderr
    assert rerun.returncode == 0, rerun.stdout + rerun.stderr
    [key] = day_objects(s3, bucket, "2026-01-02")
    [row] = read_rows(s3, bucket, key)
    assert row["_loaded_at"] == datetime(2026, 12, 13, 8, 30, tzinfo=UTC)


def test_a_missing_bucket_fails_and_creates_nothing(s3: Any) -> None:
    bucket = f"raw-missing-{uuid.uuid4().hex[:6]}"
    result = write_hello("2026-01-01", "2026-12-13T08:30:00+00:00", bucket)
    assert result.returncode != 0
    assert "NoSuchBucket" in result.stdout + result.stderr
    names = [b["Name"] for b in s3.list_buckets()["Buckets"]]
    assert bucket not in names
