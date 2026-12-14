import os
from collections.abc import Iterator
from typing import Any

import pytest
from helpers import AWS_CONFIG_ENV, OBJECT_STORE_LEAF, bake_ok, s3_endpoint

from batch_ingest.hello import s3_client


@pytest.fixture(scope="session")
def s3() -> Iterator[Any]:
    """A real object store in the session's own Compose project, started by its own leaf."""
    try:
        bake_ok("up", cwd=OBJECT_STORE_LEAF)
        with pytest.MonkeyPatch.context() as env:
            for name in [k for k in os.environ if k.startswith("AWS_")]:
                env.delenv(name)
            for name, value in AWS_CONFIG_ENV.items():
                env.setenv(name, value)
            yield s3_client(s3_endpoint())
    finally:
        bake_ok("down", "--volumes", cwd=OBJECT_STORE_LEAF)
