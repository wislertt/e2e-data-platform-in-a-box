from pathlib import Path

from object_store.compose import worktree_root
from object_store.store import ObjectStore


def aws_config_path(path: Path, override: str = "") -> Path:
    """`override` when set, else `.aws/config` at the root of the worktree that holds `path`."""
    return Path(override) if override else worktree_root(path) / ".aws" / "config"


def render_aws_config(store: ObjectStore, s3_address: str) -> str:
    """One `default` profile, readable as both the AWS config and credentials file."""
    return (
        "[default]\n"
        f"aws_access_key_id = {store.root_user}\n"
        f"aws_secret_access_key = {store.root_secret}\n"
        "region = us-east-1\n"
        f"endpoint_url = http://{s3_address}\n"
        "s3 =\n"
        "    addressing_style = path\n"
    )


def write_aws_config(path: Path, store: ObjectStore, s3_address: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_aws_config(store, s3_address))
