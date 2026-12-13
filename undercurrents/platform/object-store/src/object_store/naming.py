import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from object_store.compose import Env

PLATFORM_FILE = Path(__file__).parent / "platform.yaml"
BUSINESS_UNIT_CODE = re.compile(r"[a-z][a-z0-9]{2}")
BUCKET_SUFFIX = re.compile(r"[a-z0-9]{4}")


@dataclass(frozen=True)
class BusinessUnit:
    code: str
    name: str


@dataclass(frozen=True)
class Bucket:
    prefix: str
    platform: str | None = None


@dataclass(frozen=True)
class PlatformConfig:
    business_unit: BusinessUnit
    bucket_suffix: str
    buckets: list[Bucket]


def load_platform_config(path: Path = PLATFORM_FILE) -> PlatformConfig:
    raw = yaml.safe_load(path.read_text())
    business_unit = BusinessUnit(**raw["business_unit"])
    if not BUSINESS_UNIT_CODE.fullmatch(business_unit.code):
        raise ValueError(
            f"business unit code {business_unit.code!r} must be 3 lowercase"
            " characters starting with a letter"
        )
    suffix = str(raw["bucket_suffix"])
    if not BUCKET_SUFFIX.fullmatch(suffix):
        raise ValueError(
            f"bucket suffix {suffix!r} must be 4 lowercase letters or digits"
        )
    return PlatformConfig(
        business_unit=business_unit,
        bucket_suffix=suffix,
        buckets=[Bucket(**bucket) for bucket in raw["buckets"]],
    )


def bucket_name(env: Env, bucket: Bucket, config: PlatformConfig) -> str:
    """`bkt-<env>-<bu>-<prefix>[-<platform>]-<suffix>`, from the architecture's naming."""
    parts = [
        "bkt",
        env,
        config.business_unit.code,
        bucket.prefix,
        *([bucket.platform] if bucket.platform else []),
        config.bucket_suffix,
    ]
    return "-".join(parts)


def platform_buckets(env: Env, config: PlatformConfig | None = None) -> list[str]:
    """The name of every bucket the platform creates in `env`, in config order."""
    config = config or load_platform_config()
    return [bucket_name(env, bucket, config) for bucket in config.buckets]
