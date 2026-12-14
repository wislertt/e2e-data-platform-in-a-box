from collections.abc import Iterator

import pytest
from helpers import (
    MARKER_BUCKET,
    PROJECT,
    StoreRun,
    bake_in_project,
    services,
    store_under_test,
)

from object_store import Compose
from object_store.buckets import s3_client
from object_store.naming import platform_buckets


@pytest.fixture(scope="session")
def store_run() -> Iterator[StoreRun]:
    try:
        bake_in_project("up")
        compose = Compose(PROJECT, store_under_test())
        s3 = s3_client(compose.store, compose.s3_address())
        s3.create_bucket(Bucket=MARKER_BUCKET)
        s3.put_object(Bucket=MARKER_BUCKET, Key="marker", Body=b"kept")
        for bucket in platform_buckets("d"):
            s3.put_object(Bucket=bucket, Key="marker", Body=b"kept")
        before = services(PROJECT)
        buckets_before = s3.list_buckets()["Buckets"]
        bake_in_project("up")
        yield StoreRun(
            project=PROJECT,
            s3=s3,
            before_second_up=before,
            after_second_up=services(PROJECT),
            buckets_before_second_up=buckets_before,
            buckets_after_second_up=s3.list_buckets()["Buckets"],
        )
    finally:
        bake_in_project("down", "--volumes")
