import importlib
import pkgutil
from pathlib import Path
from typing import Protocol

S3_SERVICE = "store"
S3_CONTAINER_PORT = 9000
CONSOLE_CONTAINER_PORT = 9001
DEFAULT_OBJECT_STORE = "rustfs"


class ObjectStore(Protocol):
    name: str
    compose_file: Path
    root_user: str
    root_secret: str
    console_path: str | None


def options() -> dict[str, ObjectStore]:
    """Each subpackage of `object_store` is one option, exposing its adapter as `STORE`."""
    found = {}
    for module in pkgutil.iter_modules([str(Path(__file__).parent)]):
        if module.ispkg:
            store = importlib.import_module(f"object_store.{module.name}").STORE
            found[store.name] = store
    return found


def get_store(name: str) -> ObjectStore:
    stores = options()
    if name not in stores:
        raise ValueError(f"unknown OBJECT_STORE {name!r}; options: {sorted(stores)}")
    return stores[name]
