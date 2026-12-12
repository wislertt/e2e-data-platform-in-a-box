"""Object store adapters: everything store-specific lives behind `ObjectStore`."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from undercurrents.platform.core.compose import Compose

ObjectStoreName = Literal["rustfs", "seaweedfs"]

# the port every store serves S3 on inside the Compose network
S3_PORT = 9000
S3_SERVICE = "store"


@dataclass(frozen=True)
class StoreUser:
    name: str
    secret: str
    policy: dict[str, Any]


class ObjectStore(Protocol):
    name: str
    compose_file: Path
    root_user: str
    root_secret: str
    # the Compose volume holding the store's data, part of the state
    data_volume: str
    # the role Polaris assumes for vended credentials; None calls AssumeRole with no role
    sts_role_arn: str | None

    def apply_iam(self, compose: Compose, users: list[StoreUser]) -> list[str]:
        """Create or update the users and their policies; return what changed."""
        ...


def get_store(name: str) -> ObjectStore:
    from undercurrents.platform.stores.rustfs.adapter import RustFS
    from undercurrents.platform.stores.seaweedfs.adapter import SeaweedFS

    stores: dict[str, ObjectStore] = {"rustfs": RustFS(), "seaweedfs": SeaweedFS()}
    if name not in stores:
        raise ValueError(f"unknown OBJECT_STORE {name!r}; options: {sorted(stores)}")
    return stores[name]
