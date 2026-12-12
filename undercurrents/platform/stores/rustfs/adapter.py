"""RustFS: IAM through its admin API with the `rc` CLI. RustFS has no role objects: STS AssumeRole is allowed by
an `sts:AssumeRole` statement in the calling user's policy."""

import json
from typing import Any

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.config import PLATFORM_DIR
from undercurrents.platform.stores.protocol import StoreUser

CLI = "store-cli"


class RustFS:
    name = "rustfs"
    compose_file = PLATFORM_DIR / "stores" / "rustfs" / "compose.yaml"
    root_user = "rustfsadmin"
    root_secret = "rustfsadmin"  # local-only root key of a throwaway store
    state_volume = "store-data"
    vending_role_arn: str | None = None

    def apply_iam(self, compose: Compose, users: list[StoreUser]) -> list[str]:
        changes: list[str] = []
        for user in users:
            if (
                _rc(compose, "admin", "user", "info", "store", user.name).get("type")
                == "not_found"
            ):
                _rc(compose, "admin", "user", "add", "store", user.name, user.secret)
                changes.append(f"store user {user.name} created")
            current = _rc(compose, "admin", "policy", "info", "store", user.name)
            if _policy_document(current) != user.policy:
                _rc_with_file(
                    compose,
                    json.dumps(user.policy),
                    "admin",
                    "policy",
                    "create",
                    "store",
                    user.name,
                )
                changes.append(f"store policy {user.name} written")
            info = _rc(compose, "admin", "user", "info", "store", user.name)
            if user.name not in info.get("policies", []):
                _rc(
                    compose,
                    "admin",
                    "policy",
                    "attach",
                    "store",
                    user.name,
                    "--user",
                    user.name,
                )
                changes.append(f"store policy {user.name} attached to {user.name}")
        return changes


def _rc(compose: Compose, *args: str) -> dict[str, Any]:
    # rc exits non-zero for "not found" too, so the JSON body decides
    run = compose.run(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        CLI,
        *args,
        "--json",
        capture=True,
        check=False,
    )
    out = run.stdout if run.returncode == 0 else run.stderr[run.stderr.find("{") :]
    result = json.loads(out)
    if "error" in result and result.get("details", {}).get("type") != "not_found":
        raise RuntimeError(f"rc {' '.join(args)}: {result['error']}")
    return result.get("details", result) if "error" in result else result


def _rc_with_file(compose: Compose, content: str, *args: str) -> None:
    # rc reads the policy from a path, so the document goes in through stdin
    compose.run(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "--entrypoint",
        "sh",
        CLI,
        "-c",
        'cat > /tmp/doc.json && rc "$@" /tmp/doc.json --json',
        "sh",
        *args,
        capture=True,
        input=content,
    )


def _policy_document(info: dict[str, Any]) -> dict[str, Any] | None:
    document = info.get("policy", {}).get("policy")
    if document is None:
        return None
    return {"Version": document.get("Version"), "Statement": document.get("Statement")}
