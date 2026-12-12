from dataclasses import dataclass, field
from pathlib import Path

import yaml

PLATFORM_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Principal:
    name: str
    write: tuple[str, ...] = ()
    read: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlatformConfig:
    env: str
    domain: str
    bucket_suffix: str
    bucket_prefixes: tuple[str, ...]
    namespaces: tuple[str, ...]
    principals: tuple[Principal, ...] = field(default=())

    def bucket(self, prefix: str) -> str:
        return f"bkt-{self.env}-{self.domain}-{prefix}-{self.bucket_suffix}"

    @property
    def buckets(self) -> list[str]:
        return [self.bucket(prefix) for prefix in self.bucket_prefixes]

    @property
    def state_bucket(self) -> str:
        return self.bucket("tfstate")


def load_config(
    env: str, path: Path = PLATFORM_DIR / "platform.yaml"
) -> PlatformConfig:
    raw = yaml.safe_load(path.read_text())
    return PlatformConfig(
        env=env,
        domain=raw["domain"],
        bucket_suffix=raw["bucket_suffix"],
        bucket_prefixes=tuple(raw["buckets"]),
        namespaces=tuple(raw["namespaces"]),
        principals=tuple(
            Principal(
                name, tuple(grants.get("write", ())), tuple(grants.get("read", ()))
            )
            for name, grants in raw["principals"].items()
        ),
    )
