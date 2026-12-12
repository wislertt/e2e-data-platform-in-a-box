"""The platform core for one environment: the object store, Polaris and its Postgres, and their setup."""

import os
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from undercurrents.platform.core.compose import Compose
from undercurrents.platform.core.config import PLATFORM_DIR, PlatformConfig, load_config
from undercurrents.platform.core.polaris import Polaris, principal_credentials
from undercurrents.platform.core.s3 import S3
from undercurrents.platform.core.terraform import CORE_DIR, Terraform
from undercurrents.platform.images import load_jars
from undercurrents.platform.stores.protocol import (
    S3_PORT,
    S3_SERVICE,
    StoreUser,
    get_store,
)

IMAGES_ENV = PLATFORM_DIR / ".env.images"
# in run order
STAGE_PROFILES = ("streaming", "batch", "catalog", "ai", "site")
STAGE_COMPOSE_FILES = tuple(
    PLATFORM_DIR / "stages" / profile / "compose.yaml" for profile in STAGE_PROFILES
)
REGION = "us-east-1"


@dataclass(frozen=True)
class LocalCredentials:
    """Credentials of throwaway local containers; P0 has no real secrets."""

    postgres_password: str = "postgres"
    polaris_db_password: str = "sa-polaris-db"
    polaris_root_secret: str = "s3cr3t"
    polaris_store_user: str = "sa-polaris"
    polaris_store_secret: str = "sa-polaris-store"
    site_store_user: str = "sa-site"
    site_store_secret: str = "sa-site-store"


class Platform:
    def __init__(
        self,
        env: str,
        object_store: str | None = None,
        project: str | None = None,
        images_env: Path = IMAGES_ENV,
    ) -> None:
        self.images_env = images_env
        self.config: PlatformConfig = load_config(env)
        self.store = get_store(
            object_store or os.environ.get("OBJECT_STORE") or "rustfs"
        )
        self.project = project or os.environ.get("COMPOSE_PROJECT_NAME") or f"e2e-{env}"
        self.credentials = LocalCredentials()

    @cached_property
    def compose(self) -> Compose:
        c = self.credentials
        return Compose(
            project=self.project,
            files=[
                self.store.compose_file,
                PLATFORM_DIR / "compose.yaml",
                *STAGE_COMPOSE_FILES,
            ],
            env_file=self.images_env,
            project_directory=PLATFORM_DIR,
            env={
                "STORE_ROOT_USER": self.store.root_user,
                "STORE_ROOT_SECRET": self.store.root_secret,
                "POSTGRES_PASSWORD": c.postgres_password,
                "POLARIS_DB_PASSWORD": c.polaris_db_password,
                "POLARIS_ROOT_SECRET": c.polaris_root_secret,
                "POLARIS_STORE_USER": c.polaris_store_user,
                "POLARIS_STORE_SECRET": c.polaris_store_secret,
                "ICEBERG_PACKAGES": ",".join(
                    f"{name}:{version}" for name, version in load_jars().items()
                ),
                **{
                    _credential_variable(p.name): ":".join(
                        principal_credentials(p.name)
                    )
                    for p in self.config.principals
                },
            },
        )

    # Steps of `bake up`, in order

    def start_store_and_postgres(self) -> None:
        self.compose.run("up", "--detach", "--wait", S3_SERVICE, "postgres")

    def ensure_state_bucket(self) -> bool:
        return self.s3_root().ensure_bucket(self.config.state_bucket)

    def apply_terraform_core(self) -> bool:
        tf = self.terraform_core()
        tf.init(self.terraform_backend())
        return tf.apply_if_changed(self.terraform_variables())

    def apply_store_iam(self) -> list[str]:
        return self.store.apply_iam(self.compose, self.store_users())

    def start_polaris(self) -> None:
        self.compose.run("--profile", "polaris", "up", "--detach", "--wait", "polaris")

    def setup_polaris(self) -> list[str]:
        return self.polaris().setup(
            self.config,
            internal_s3_endpoint=f"http://{S3_SERVICE}:{S3_PORT}",
            region=REGION,
            role_arn=self.store.sts_role_arn,
        )

    def state_volumes(self) -> tuple[str, ...]:
        """The Compose volumes that hold the state: the object store's and Polaris's Postgres."""
        return (self.store.data_volume, "postgres-data")

    def stage_profile(self, profile: str) -> tuple[str, ...]:
        """The Compose profile flags that select a stage's services plus the core's."""
        return ("--profile", "polaris", "--profile", "tools", "--profile", profile)

    def pull_stage(self, profile: str) -> None:
        self.compose.run(*self.stage_profile(profile), "pull", "--quiet")

    def stage_images(self, profile: str) -> list[str]:
        """Every image a stage's job runs: the core's, its setup tools' and the stage profile's."""
        out = self.compose.run(
            *self.stage_profile(profile), "config", "--images", capture=True
        ).stdout
        return sorted(set(out.split()))

    def down(self, volumes: bool = False) -> None:
        self.compose.run(
            "--profile",
            "polaris",
            "--profile",
            "tools",
            *(arg for profile in STAGE_PROFILES for arg in ("--profile", profile)),
            "down",
            "--remove-orphans",
            *(["--volumes"] if volumes else []),
        )

    # Access for setup steps and tests

    def s3_endpoint(self) -> str:
        return f"http://{self.compose.host_address(S3_SERVICE, S3_PORT)}"

    def polaris_url(self) -> str:
        return f"http://{self.compose.host_address('polaris', 8181)}"

    def s3_root(self) -> S3:
        return S3(
            self.s3_endpoint(), self.store.root_user, self.store.root_secret, REGION
        )

    def s3_site(self) -> S3:
        """The store as the site build, which may only use the `exp` bucket."""
        c = self.credentials
        return S3(self.s3_endpoint(), c.site_store_user, c.site_store_secret, REGION)

    def polaris(self) -> Polaris:
        return Polaris(self.polaris_url(), "root", self.credentials.polaris_root_secret)

    def terraform_core(self, data_dir_name: str | None = None) -> Terraform:
        return Terraform(
            CORE_DIR,
            env={
                "AWS_ACCESS_KEY_ID": self.store.root_user,
                "AWS_SECRET_ACCESS_KEY": self.store.root_secret,
                "TF_PLUGIN_CACHE_DIR": str(_plugin_cache()),
            },
            data_dir=CORE_DIR / ".terraform" / (data_dir_name or self.project),
        )

    def terraform_backend(self) -> str:
        return f'bucket = "{self.config.state_bucket}"\nendpoints = {{ s3 = "{self.s3_endpoint()}" }}\n'

    def terraform_variables(self) -> dict[str, object]:
        host, port = self.compose.host_address("postgres", 5432).rsplit(":", 1)
        return {
            "buckets": [
                b for b in self.config.buckets if b != self.config.state_bucket
            ],
            "s3_endpoint": self.s3_endpoint(),
            "postgres_host": host,
            "postgres_port": int(port),
            "postgres_password": self.credentials.postgres_password,
            "polaris_db_password": self.credentials.polaris_db_password,
        }

    def store_users(self) -> list[StoreUser]:
        catalog_buckets = [self.config.bucket(ns) for ns in self.config.namespaces]
        resources = [f"arn:aws:s3:::{b}" for b in catalog_buckets] + [
            f"arn:aws:s3:::{b}/*" for b in catalog_buckets
        ]
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {"Effect": "Allow", "Action": ["s3:*"], "Resource": resources},
                {"Effect": "Allow", "Action": ["sts:AssumeRole"], "Resource": ["*"]},
            ],
        }
        exp_bucket = self.config.bucket("exp-site")
        site_policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Action": ["s3:*"],
                    "Resource": [
                        f"arn:aws:s3:::{exp_bucket}",
                        f"arn:aws:s3:::{exp_bucket}/*",
                    ],
                }
            ],
        }
        c = self.credentials
        return [
            StoreUser(c.polaris_store_user, c.polaris_store_secret, policy),
            StoreUser(c.site_store_user, c.site_store_secret, site_policy),
        ]


def _credential_variable(principal: str) -> str:
    return "CREDENTIAL_" + principal.upper().replace("-", "_")


def _plugin_cache() -> os.PathLike[str]:
    path = CORE_DIR / ".terraform" / "plugin-cache"
    path.mkdir(parents=True, exist_ok=True)
    return path
