"""SeaweedFS: IAM through `weed shell` in the store container, against the filer's IAM store. Users and their keys
go in with `s3.iam.import`, policies with `s3.policy`. STS comes from the advanced IAM config in `iam.json`,
whose role `polaris-vending` Polaris assumes: SeaweedFS scopes a session with no role ARN to a role named after the
caller, which does not exist, so every request with it is refused."""

import json
import shlex
from typing import Any

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.config import PLATFORM_DIR
from undercurrents.platform.stores.protocol import S3_SERVICE, StoreUser

SHELL = "weed shell -master=localhost:9333"
POLICY_SEPARATOR = "\n---\n"


class SeaweedFS:
    name = "seaweedfs"
    compose_file = PLATFORM_DIR / "stores" / "seaweedfs" / "compose.yaml"
    root_user = "seaweedfsadmin"
    root_secret = "seaweedfsadmin"  # local-only root key of a throwaway store
    state_volume = "store-data"
    # defined in iam.json, which lets sa-polaris assume it
    vending_role_arn: str | None = "arn:aws:iam::000000000000:role/polaris-vending"

    def apply_iam(self, compose: Compose, users: list[StoreUser]) -> list[str]:
        changes = self._apply_users(compose, users)
        policies = _policies(compose)
        for user in users:
            if _normalized(policies.get(user.name)) != _normalized(user.policy):
                _weed(
                    compose,
                    f"s3.policy -put -name={user.name} -file=/tmp/in.json",
                    file=json.dumps(user.policy),
                )
                changes.append(f"store policy {user.name} written")
        return changes

    def _apply_users(self, compose: Compose, users: list[StoreUser]) -> list[str]:
        current = json.loads(
            _weed(compose, "s3.iam.export -file=/tmp/out.json", out=True) or "{}"
        )
        identities = {i["name"]: i for i in current.get("identities", [])}
        changes: list[str] = []
        for user in users:
            wanted = {
                "name": user.name,
                "credentials": [{"accessKey": user.name, "secretKey": user.secret}],
                "policyNames": [user.name],
            }
            have = identities.get(user.name)
            if have is not None and _identity_view(have) == wanted:
                continue
            changes.append(f"store user {user.name} {'updated' if have else 'created'}")
            identities[user.name] = {**(have or {}), **wanted}
        if changes:
            document = {**current, "identities": list(identities.values())}
            _weed(
                compose,
                "s3.iam.import -file=/tmp/in.json -apply",
                file=json.dumps(document),
            )
        return changes


def _identity_view(identity: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": identity["name"],
        "credentials": [
            {"accessKey": c.get("accessKey"), "secretKey": c.get("secretKey")}
            for c in identity.get("credentials", [])
        ],
        "policyNames": identity.get("policyNames", []),
    }


def _normalized(policy: dict[str, Any] | None) -> dict[str, Any] | None:
    # SeaweedFS stores a one-item Action or Resource list as a plain string
    if policy is None:
        return None
    return {
        **policy,
        "Statement": [
            {
                k: [v] if k in ("Action", "Resource") and isinstance(v, str) else v
                for k, v in s.items()
            }
            for s in policy.get("Statement", [])
        ],
    }


def _policies(compose: Compose) -> dict[str, Any]:
    listed = _weed(compose, "s3.policy -list")
    policies = {}
    for block in listed.split(POLICY_SEPARATOR):
        lines = dict(
            line.split(": ", 1) for line in block.strip().splitlines() if ": " in line
        )
        if "Name" in lines and "Content" in lines:
            policies[lines["Name"]] = json.loads(lines["Content"])
    return policies


def _weed(
    compose: Compose, command: str, file: str | None = None, out: bool = False
) -> str:
    """Run one `weed shell` command in the store container; `file` arrives as /tmp/in.json, `out` returns /tmp/out.json."""
    script = f"echo {shlex.quote(command)} | {SHELL}"
    if file is not None:
        script = f"cat > /tmp/in.json && {script}"
    if out:
        script = f"{script} > /dev/null && cat /tmp/out.json"
    return compose.run(
        "exec", "-T", S3_SERVICE, "sh", "-c", script, capture=True, input=file
    ).stdout
