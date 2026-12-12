import os
import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from pyiceberg.catalog.rest import RestCatalog
from pyiceberg.io import FileIO
from pyiceberg.typedef import EMPTY_DICT, Properties

from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.core.polaris import principal_credentials
from undercurrents.platform.core.terraform import CORE_DIR

REPO = Path(__file__).parents[2]
PROJECT = "e2e-conformance"
ENV = "d"


@dataclass(frozen=True)
class CoreRun:
    platform: Platform
    first_up: str
    second_up: str


def bake(*args: str) -> str:
    env = {**os.environ, "ENV": ENV, "COMPOSE_PROJECT_NAME": PROJECT}
    result = subprocess.run(
        ["bake", *args], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"bake {' '.join(args)} failed:\n{output}"
    return output


@pytest.fixture(scope="session")
def core() -> Iterator[CoreRun]:
    """A throwaway platform core brought up twice by `bake up`, removed with its volumes at the end."""
    bake("down", "--volumes")
    try:
        first = bake("up")
        second = bake("up")
        platform = Platform(
            ENV, object_store=os.environ.get("OBJECT_STORE", "rustfs"), project=PROJECT
        )
        yield CoreRun(platform, first, second)
    finally:
        bake("down", "--volumes")
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)


class HostCatalog(RestCatalog):
    """Polaris hands out the store's in-network endpoint; tests on the host reach the same store on its published port."""

    host_s3_endpoint = ""

    def _load_file_io(
        self, properties: Properties = EMPTY_DICT, location: str | None = None
    ) -> FileIO:
        return super()._load_file_io(
            {**properties, "s3.endpoint": self.host_s3_endpoint}, location
        )


def catalog(platform: Platform, principal: str) -> RestCatalog:
    client_id, client_secret = principal_credentials(principal)
    url = platform.polaris_url()
    rest = HostCatalog(
        principal,
        uri=f"{url}/api/catalog",
        warehouse="pay",
        credential=f"{client_id}:{client_secret}",
        scope="PRINCIPAL_ROLE:ALL",
        **{
            "oauth2-server-uri": f"{url}/api/catalog/v1/oauth/tokens",
            "header.X-Iceberg-Access-Delegation": "vended-credentials",
        },
    )
    rest.host_s3_endpoint = platform.s3_endpoint()
    return rest
