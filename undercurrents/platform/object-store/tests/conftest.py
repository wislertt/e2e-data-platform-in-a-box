import uuid
from collections.abc import Iterator

import pytest
from helpers import (
    LEAF,
    MARKER_BUCKET,
    StoreRun,
    bake_ok,
    s3_client,
    services,
    store_under_test,
)

from object_store import Compose

PROJECT = f"dpbox-test-{uuid.uuid4().hex[:6]}"


def bake_in_project(*args: str) -> str:
    return bake_ok(*args, cwd=LEAF, env={"COMPOSE_PROJECT_NAME": PROJECT})


@pytest.fixture(scope="session")
def store_run() -> Iterator[StoreRun]:
    try:
        bake_in_project("up")
        s3 = s3_client(Compose(PROJECT, store_under_test()))
        s3.create_bucket(Bucket=MARKER_BUCKET)
        s3.put_object(Bucket=MARKER_BUCKET, Key="marker", Body=b"kept")
        before = services(PROJECT)
        bake_in_project("up")
        yield StoreRun(
            project=PROJECT,
            s3=s3,
            before_second_up=before,
            after_second_up=services(PROJECT),
        )
    finally:
        bake_in_project("down", "--volumes")
