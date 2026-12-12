"""Polaris setup through its REST APIs: catalog, namespaces, principals and grants, idempotent."""

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from undercurrents.platform.core.config import PlatformConfig, Principal

# the catalog-level grant every principal gets, so engines can list the namespaces
BROWSE = ("NAMESPACE_LIST",)
READ = (
    "NAMESPACE_READ_PROPERTIES",
    "TABLE_LIST",
    "TABLE_READ_PROPERTIES",
    "TABLE_READ_DATA",
)
WRITE = (
    *READ,
    "TABLE_CREATE",
    "TABLE_DROP",
    "TABLE_WRITE_PROPERTIES",
    "TABLE_WRITE_DATA",
)
NOT_FOUND = 404


class PolarisError(RuntimeError):
    pass


class Polaris:
    def __init__(self, url: str, client_id: str, client_secret: str) -> None:
        self.url = url
        self._token = self.token(client_id, client_secret)

    def token(self, client_id: str, client_secret: str) -> str:
        body = urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "PRINCIPAL_ROLE:ALL",
            }
        ).encode()
        request = urllib.request.Request(
            f"{self.url}/api/catalog/v1/oauth/tokens", data=body, method="POST"
        )
        with urllib.request.urlopen(request) as response:
            return json.load(response)["access_token"]

    def can_log_in(self, client_id: str, client_secret: str) -> bool:
        try:
            self.token(client_id, client_secret)
        except urllib.error.HTTPError:
            return False
        return True

    def setup(
        self,
        config: PlatformConfig,
        internal_s3_endpoint: str,
        region: str,
        role_arn: str | None = None,
    ) -> list[str]:
        catalog = config.domain
        changes: list[str] = []
        changes += self._ensure_catalog(
            config, catalog, internal_s3_endpoint, region, role_arn
        )
        for namespace in config.namespaces:
            changes += self._ensure_namespace(
                catalog, namespace, f"s3://{config.bucket(namespace)}/"
            )
        changes += self._ensure_catalog_role(
            catalog, "cr-browse", [({"type": "catalog"}, BROWSE)]
        )
        for namespace in config.namespaces:
            scope = {"type": "namespace", "namespace": [namespace]}
            changes += self._ensure_catalog_role(
                catalog, f"cr-{namespace}-writer", [(scope, WRITE)]
            )
            changes += self._ensure_catalog_role(
                catalog, f"cr-{namespace}-reader", [(scope, READ)]
            )
        for principal in config.principals:
            changes += self._ensure_principal(catalog, principal)
        return changes

    def _ensure_catalog(
        self,
        config: PlatformConfig,
        catalog: str,
        endpoint: str,
        region: str,
        role_arn: str | None,
    ) -> list[str]:
        locations = sorted(f"s3://{config.bucket(ns)}" for ns in config.namespaces)
        storage = {
            "storageType": "S3",
            "allowedLocations": locations,
            "endpoint": endpoint,
            "stsEndpoint": endpoint,
            "pathStyleAccess": True,
            "region": region,
            **({"roleArn": role_arn} if role_arn else {}),
        }
        properties = {
            "default-base-location": f"s3://{config.bucket('raw')}",
            # each namespace lives in its own prefix's bucket, outside the catalog's base location
            "polaris.config.namespace-custom-location.enabled": "true",
        }
        current = self._get(f"/api/management/v1/catalogs/{catalog}")
        if current is None:
            self._call(
                "POST",
                "/api/management/v1/catalogs",
                {
                    "catalog": {
                        "name": catalog,
                        "type": "INTERNAL",
                        "properties": properties,
                        "storageConfigInfo": storage,
                    }
                },
            )
            return [f"catalog {catalog} created"]
        stale_storage = (
            sorted(current["storageConfigInfo"].get("allowedLocations", []))
            != locations
        )
        stale_properties = any(
            current["properties"].get(k) != v for k, v in properties.items()
        )
        if stale_storage or stale_properties:
            self._call(
                "PUT",
                f"/api/management/v1/catalogs/{catalog}",
                {
                    "currentEntityVersion": current["entityVersion"],
                    "properties": {**current["properties"], **properties},
                    "storageConfigInfo": storage,
                },
            )
            return [f"catalog {catalog} updated"]
        return []

    def _ensure_namespace(
        self, catalog: str, namespace: str, location: str
    ) -> list[str]:
        path = f"/api/catalog/v1/{catalog}/namespaces"
        current = self._get(f"{path}/{namespace}")
        if current is None:
            self._call(
                "POST",
                path,
                {"namespace": [namespace], "properties": {"location": location}},
            )
            return [f"namespace {namespace} created"]
        if current.get("properties", {}).get("location") != location:
            self._call(
                "POST",
                f"{path}/{namespace}/properties",
                {"updates": {"location": location}},
            )
            return [f"namespace {namespace} location set"]
        return []

    def _ensure_catalog_role(
        self,
        catalog: str,
        role: str,
        grants: list[tuple[dict[str, Any], tuple[str, ...]]],
    ):
        changes: list[str] = []
        base = f"/api/management/v1/catalogs/{catalog}/catalog-roles"
        if self._get(f"{base}/{role}") is None:
            self._call("POST", base, {"catalogRole": {"name": role}})
            changes.append(f"catalog role {role} created")
        current = self._get(f"{base}/{role}/grants") or {"grants": []}
        have = {json.dumps(g, sort_keys=True) for g in current["grants"]}
        for scope, privileges in grants:
            for privilege in privileges:
                grant = {**scope, "privilege": privilege}
                if json.dumps(grant, sort_keys=True) not in have:
                    self._call("PUT", f"{base}/{role}/grants", {"grant": grant})
                    changes.append(f"catalog role {role} granted {privilege}")
        return changes

    def _ensure_principal(self, catalog: str, principal: Principal) -> list[str]:
        changes: list[str] = []
        name, role = principal.name, f"pr-{principal.name}"
        client_id, client_secret = principal_credentials(principal.name)
        if self._get(f"/api/management/v1/principals/{name}") is None:
            self._call(
                "POST", "/api/management/v1/principals", {"principal": {"name": name}}
            )
            changes.append(f"principal {name} created")
        if not self.can_log_in(client_id, client_secret):
            self._call(
                "POST",
                f"/api/management/v1/principals/{name}/reset",
                {"clientId": client_id, "clientSecret": client_secret},
            )
            changes.append(f"principal {name} credentials set")
        if self._get(f"/api/management/v1/principal-roles/{role}") is None:
            self._call(
                "POST",
                "/api/management/v1/principal-roles",
                {"principalRole": {"name": role}},
            )
            changes.append(f"principal role {role} created")
        assigned = self._get(
            f"/api/management/v1/principals/{name}/principal-roles"
        ) or {"roles": []}
        if role not in {r["name"] for r in assigned["roles"]}:
            self._call(
                "PUT",
                f"/api/management/v1/principals/{name}/principal-roles",
                {"principalRole": {"name": role}},
            )
            changes.append(f"principal role {role} assigned to {name}")
        wanted = ["cr-browse"]
        wanted += [f"cr-{ns}-writer" for ns in principal.write]
        wanted += [f"cr-{ns}-reader" for ns in principal.read]
        path = f"/api/management/v1/principal-roles/{role}/catalog-roles/{catalog}"
        have = {r["name"] for r in (self._get(path) or {"roles": []})["roles"]}
        for catalog_role in wanted:
            if catalog_role not in have:
                self._call("PUT", path, {"catalogRole": {"name": catalog_role}})
                changes.append(f"catalog role {catalog_role} assigned to {role}")
        return changes

    def _get(self, path: str) -> dict[str, Any] | None:
        try:
            return self._call("GET", path)
        except PolarisError as error:
            if error.args[1] == NOT_FOUND:
                return None
            raise

    def _call(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.url}{path}",
            data=json.dumps(body).encode() if body is not None else None,
            method=method,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request) as response:
                raw = response.read()
        except urllib.error.HTTPError as error:
            raise PolarisError(
                f"{method} {path}: {error.code} {error.read().decode()}", error.code
            ) from error
        return json.loads(raw) if raw else {}


def principal_credentials(name: str) -> tuple[str, str]:
    """Fixed local client credentials of a principal, so engines need no file carried between stages."""
    return name, f"{name}-local-secret"
