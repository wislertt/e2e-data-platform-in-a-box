"""Iceberg catalog access from this machine, as one Polaris principal, with vended storage credentials."""

from typing import TYPE_CHECKING

from pyiceberg.catalog.rest import RestCatalog
from pyiceberg.io import FileIO
from pyiceberg.typedef import EMPTY_DICT, Properties

from undercurrents.platform.core.polaris import principal_credentials

if TYPE_CHECKING:
    from undercurrents.platform.core.platform_core import Platform


class HostCatalog(RestCatalog):
    """Polaris hands out the store's in-network endpoint; code on the host reaches the same store on its published port."""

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
