from collections.abc import Iterator
from typing import Any

import pytest
from helpers import OBJECT_STORE_LEAF, bake_ok, s3_client


@pytest.fixture(scope="session")
def s3() -> Iterator[Any]:
    """A real object store in the session's own Compose project, started by its own leaf."""
    try:
        bake_ok("up", cwd=OBJECT_STORE_LEAF)
        yield s3_client()
    finally:
        bake_ok("down", "--volumes", cwd=OBJECT_STORE_LEAF)
