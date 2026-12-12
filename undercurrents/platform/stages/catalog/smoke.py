"""Stage 3 smoke workload for `bake measure`: log in to OpenMetadata, register a database service and find it through OpenSearch."""

import json
import time

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.platform_core import Platform

PROFILE = ("--profile", "catalog")
SERVICES = ("catalog-postgres", "opensearch", "openmetadata")
# the OpenMetadata image has no curl, so the calls go from the OpenSearch container
API = "http://openmetadata:8585/api/v1"
CLIENT = "opensearch"
# OpenMetadata's built-in admin; the password is base64 of "admin"
LOGIN = {"email": "admin@open-metadata.org", "password": "YWRtaW4="}
SERVICE = {
    "name": "smoke_trino",
    "serviceType": "Trino",
    "connection": {
        "config": {"type": "Trino", "hostPort": "trino:8080", "username": "smoke"}
    },
}
SEARCH_ATTEMPTS = 30


def run(platform: Platform) -> None:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", *SERVICES)
    try:
        token = json.loads(_call(compose, "POST", "/users/login", LOGIN))["accessToken"]
        _call(compose, "PUT", "/services/databaseServices", SERVICE, token)
        for _ in range(SEARCH_ATTEMPTS):
            found = json.loads(
                _call(
                    compose,
                    "GET",
                    "/search/query?q=smoke_trino&index=database_service_search_index",
                    token=token,
                )
            )
            if found["hits"]["total"]["value"]:
                return
            time.sleep(1)
        raise RuntimeError("OpenSearch never indexed the smoke database service")
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", "--volumes", *SERVICES)


def _call(
    compose: Compose,
    method: str,
    path: str,
    body: object = None,
    token: str | None = None,
) -> str:
    script = f"curl --fail --silent --show-error -X {method} -H 'Content-Type: application/json'"
    if token:
        script += f" -H 'Authorization: Bearer {token}'"
    if body is not None:
        script += " --data @-"
    return compose.run(
        "exec",
        "-T",
        CLIENT,
        "sh",
        "-c",
        f"{script} '{API}{path}'",
        capture=True,
        input=None if body is None else json.dumps(body),
    ).stdout
