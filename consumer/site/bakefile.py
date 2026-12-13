import configparser
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Literal

import typer
import yaml
from bake import Bakebook, command, console, spawn_env

LEAF = Path(__file__).parent
OBJECT_STORE_LEAF = LEAF.parents[1] / "undercurrents" / "platform" / "object-store"
PIN_FILE = LEAF / "images.yaml"
BUILD_DIR = LEAF / "build"
NPM_CACHE = LEAF / ".npm-cache"
# the object store's S3 address inside its Compose network
TEST_S3_ENDPOINT = "http://store:9000"
COPIED_SOURCE = (
    "mkdir /tmp/site && tar -C /src"
    " --exclude=./node_modules --exclude=./build --exclude=./dist"
    " --exclude=./.astro --exclude=./.npm-cache -cf - . | tar -C /tmp/site -xf -"
    " && cd /tmp/site && npm ci --ignore-scripts --prefer-offline"
)

ComposeProjectOption = Annotated[
    str, typer.Option(help="The Compose project whose network holds the object store")
]
S3EndpointOption = Annotated[
    str, typer.Option(help="The store's S3 endpoint URL inside the Compose network")
]
ExpBucketOption = Annotated[str, typer.Option(help="The exp bucket's full name")]


def node_image(registry: str) -> str:
    """The pinned Node image under `registry`; an empty registry gives the upstream ref."""
    ref = yaml.safe_load(PIN_FILE.read_text())["images"]["node"]
    return f"{registry}/{ref}" if registry else ref


def site_dir(compose_project: str) -> Path:
    """Where `build` puts the site, one folder per Compose project so two worktrees never share one."""
    return BUILD_DIR / compose_project


def store_keys(aws_config: Path) -> dict[str, str]:
    """The store's keys from the AWS config the object store leaf writes, as the Node jobs read them."""
    config = configparser.ConfigParser()
    if not config.read(aws_config):
        raise FileNotFoundError(f"no AWS config at {aws_config}; run bake up")
    profile = config["default"]
    return {
        "AWS_ACCESS_KEY_ID": profile["aws_access_key_id"],
        "AWS_SECRET_ACCESS_KEY": profile["aws_secret_access_key"],
        "AWS_REGION": profile["region"],
    }


class SiteBakebook(Bakebook):
    image_registry: str = ""
    env: Literal["d", "n", "p"] = "d"

    def _node(
        self,
        script: str,
        env: dict[str, str],
        compose_project: str | None = None,
        out: Path | None = None,
    ) -> None:
        """Run an npm script in the pinned Node image, on a copy of the leaf installed with `npm ci`."""
        NPM_CACHE.mkdir(exist_ok=True)
        mounts = ["-v", f"{LEAF}:/src:ro", "-v", f"{NPM_CACHE}:/npm-cache"]
        shell = f"{COPIED_SOURCE} && npm run {script}"
        if out is not None:
            mounts += ["-v", f"{out}:/out"]
            shell += " && cp -R dist/. /out/"
        network = ["--network", f"{compose_project}_default"] if compose_project else []
        # the user's own ids, so the npm cache and the built site stay the user's files
        user = ["--user", f"{os.getuid()}:{os.getgid()}"]
        names = [arg for name in env for arg in ("-e", name)]
        self.ctx.run(
            ["docker", "run", "--rm", "--init", *user, *network, *mounts]
            + ["-e", "HOME=/tmp", "-e", "npm_config_cache=/npm-cache", *names]
            + [node_image(self.image_registry), "sh", "-c", shell],
            env=env,
        )

    def _keys(self) -> dict[str, str]:
        aws_config = Path(os.environ.get("AWS_CONFIG_FILE", "~/.aws/config"))
        try:
            return store_keys(aws_config.expanduser())
        except (FileNotFoundError, KeyError) as error:
            console.error(str(error), markup=False)
            raise typer.Exit(1) from error

    @command()
    def export(
        self,
        raw_bucket: Annotated[str, typer.Option(help="The raw bucket's full name")],
        exp_bucket: ExpBucketOption,
        s3_endpoint: S3EndpointOption,
        compose_project: ComposeProjectOption,
    ) -> None:
        """Write every hello row in the raw bucket to `exp__hello.parquet` in the exp bucket, with DuckDB."""
        env = {
            **self._keys(),
            "S3_ENDPOINT": s3_endpoint,
            "RAW_BUCKET": raw_bucket,
            "EXP_BUCKET": exp_bucket,
        }
        self._node("export", env, compose_project=compose_project)

    @command()
    def build(
        self,
        exp_bucket: ExpBucketOption,
        s3_endpoint: S3EndpointOption,
        compose_project: ComposeProjectOption,
    ) -> None:
        """Build the page from the export under ENV's base path, into `build/<compose project>/`."""
        out = site_dir(compose_project)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        env = {
            **self._keys(),
            "S3_ENDPOINT": s3_endpoint,
            "EXP_BUCKET": exp_bucket,
            "ENV": self.env,
            "ASTRO_TELEMETRY_DISABLED": "1",
        }
        self._node("build", env, compose_project=compose_project, out=out)
        console.echo(f"built the site in {out}", highlight=False)

    @command()
    def lint(self) -> None:
        """Type-check the site in the pinned Node image."""
        self._node("lint", {})

    @command()
    def test(self) -> None:
        """Run the site's tests in the pinned Node image, against an object store in a Compose project of their own."""
        project = f"dpbox-test-{uuid.uuid4().hex[:6]}"
        aws_config = Path(tempfile.mkdtemp(prefix="dpbox-test-aws-")) / "config"
        store_env = spawn_env(OBJECT_STORE_LEAF, prepend_venv=True) | {
            "COMPOSE_PROJECT_NAME": project,
            "LOCAL_AWS_CONFIG": str(aws_config),
        }
        store = ["bake", "-C", str(OBJECT_STORE_LEAF)]
        try:
            self.ctx.run([*store, "up"], env=store_env)
            env = {**store_keys(aws_config), "S3_ENDPOINT": TEST_S3_ENDPOINT}
            self._node("test", env, compose_project=project)
        finally:
            self.ctx.run([*store, "down", "--volumes"], env=store_env)
            shutil.rmtree(aws_config.parent, ignore_errors=True)


bakebook = SiteBakebook()
