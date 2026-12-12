"""Object store adapters: everything store-specific lives behind `ObjectStore`."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from undercurrents.platform.core.compose import Compose

ObjectStoreName = Literal["rustfs", "seaweedfs"]

S3_CONTAINER_PORT = 9000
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
    state_volume: str
    vending_role_arn: str | None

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
