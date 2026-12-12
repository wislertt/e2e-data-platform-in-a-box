"""Stage 5 stub on the platform core: export `raw.hello` as `exp` data, then build the site from the export."""

import io
import os
import tempfile
from pathlib import Path

import pyarrow.parquet as pq

from undercurrents.platform.core.catalog import catalog
from undercurrents.platform.core.config import PLATFORM_DIR
from undercurrents.platform.core.platform_core import SITE_EXPORT_BUCKET, Platform

PROFILE = ("--profile", "site")
SITE_DIR = PLATFORM_DIR.parents[1] / "consumer" / "site"
PRINCIPAL = "sa-site"
# outside the catalog the name carries its prefix: <prefix>__<name>
EXPORTS = {"raw.hello": "exp__hello.parquet"}


def base_path(env: str) -> str:
    """The URL path an environment's site serves under: `p` at the root, `d` and `n` under their own name."""
    return "/" if env == "p" else f"/{env}/"


def site_dir(platform: Platform) -> Path:
    """Where the built site of the platform's Compose project lands."""
    return SITE_DIR / "build" / platform.project


def export(platform: Platform) -> list[str]:
    """Write each exported table to the `exp` bucket as Parquet; return the object keys."""
    tables = catalog(platform, PRINCIPAL)
    s3 = platform.s3_site()
    bucket = platform.config.bucket(SITE_EXPORT_BUCKET)
    for table, key in EXPORTS.items():
        buffer = io.BytesIO()
        pq.write_table(tables.load_table(table).scan().to_arrow(), buffer)
        s3.client.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())
    return list(EXPORTS.values())


def build(platform: Platform, keys: list[str]) -> Path:
    """Build the site from the `exp` objects; return the built site's folder."""
    s3 = platform.s3_site()
    bucket = platform.config.bucket(SITE_EXPORT_BUCKET)
    out = site_dir(platform)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as exp:
        for key in keys:
            s3.client.download_file(bucket, key, str(Path(exp) / key))
        platform.compose.run(
            *PROFILE,
            "run",
            "--rm",
            "--no-deps",
            "--volume",
            f"{exp}:/exp:ro",
            "--volume",
            f"{out}:/out",
            "--env",
            f"SITE_BASE={base_path(platform.config.env)}",
            "--env",
            f"HOST_UID={os.getuid()}",
            "--env",
            f"HOST_GID={os.getgid()}",
            "site",
        )
    return out


def run(platform: Platform) -> Path:
    return build(platform, export(platform))
