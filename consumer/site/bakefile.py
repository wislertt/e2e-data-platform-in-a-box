import configparser
import json
import os
import shlex
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Annotated

import typer
import yaml
from bake import command, console, spawn_env
from bakelib import EnvBakebook, EnvBakebooks, GcpLandingZoneEnv

LEAF = Path(__file__).parent
OBJECT_STORE_LEAF = LEAF.parents[1] / "undercurrents" / "platform" / "object-store"
PIN_FILE = LEAF / "images.yaml"
NPM_CACHE = LEAF / ".npm-cache"
COPIED_SOURCE = (
    "mkdir /tmp/site && tar -C /src"
    " --exclude=./node_modules --exclude=./build --exclude=./dist"
    " --exclude=./.astro --exclude=./.npm-cache -cf - . | tar -C /tmp/site -xf -"
    " && cd /tmp/site && npm ci --ignore-scripts --prefer-offline"
)

NetworkOption = Annotated[
    str, typer.Option(help="The Docker network the object store runs on")
]
S3EndpointOption = Annotated[
    str, typer.Option(help="The store's S3 endpoint URL on that network")
]
ExpBucketOption = Annotated[str, typer.Option(help="The exp bucket's full name")]


def node_image(registry: str) -> str:
    """The pinned Node image under `registry`; an empty registry gives the upstream ref."""
    ref = yaml.safe_load(PIN_FILE.read_text())["images"]["node"]
    return f"{registry}/{ref}" if registry else ref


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


class BaseSiteBakebook(EnvBakebook[GcpLandingZoneEnv]):
    image_registry: str = ""
    site_folder: str
    # the root passes the Pages prefix; "/" serves the folders at the host's root
    site_base_prefix: str = "/"

    def _site_base(self) -> str:
        """The path the site is served under: the prefix, then this env's folder when it has one."""
        folder = f"{self.site_folder}/" if self.site_folder else ""
        return f"{self.site_base_prefix.rstrip('/')}/{folder}"

    def _node(
        self,
        script: str,
        env: dict[str, str],
        args: tuple[str, ...] = (),
        network: str | None = None,
        out: Path | None = None,
    ) -> None:
        """Run an npm script in the pinned Node image, on a copy of the leaf installed with `npm ci`."""
        NPM_CACHE.mkdir(exist_ok=True)
        mounts = ["-v", f"{LEAF}:/src:ro", "-v", f"{NPM_CACHE}:/npm-cache"]
        script_args = f" -- {shlex.join(args)}" if args else ""
        shell = f"{COPIED_SOURCE} && npm run {script}{script_args}"
        if out is not None:
            mounts += ["-v", f"{out}:/out"]
            shell += " && cp -R dist/. /out/"
        network_args = ["--network", network] if network else []
        # the user's own ids, so the npm cache and the built site stay the user's files
        user = ["--user", f"{os.getuid()}:{os.getgid()}"]
        names = [arg for name in env for arg in ("-e", name)]
        self.ctx.run(
            ["docker", "run", "--rm", "--init", *user, *network_args, *mounts]
            + ["-e", "HOME=/tmp", "-e", "npm_config_cache=/npm-cache", *names]
            + [node_image(self.image_registry), "sh", "-c", shell],
            env=env,
        )

    def _keys(self) -> dict[str, str]:
        aws_config = os.environ.get("AWS_CONFIG_FILE")
        if not aws_config:
            console.error("AWS_CONFIG_FILE is not set; run the site through root bake")
            raise typer.Exit(1)
        try:
            return store_keys(Path(aws_config))
        except (FileNotFoundError, KeyError) as error:
            console.error(str(error), markup=False)
            raise typer.Exit(1) from error

    @command()
    def export(
        self,
        raw_bucket: Annotated[str, typer.Option(help="The raw bucket's full name")],
        exp_bucket: ExpBucketOption,
        s3_endpoint: S3EndpointOption,
        network: NetworkOption,
    ) -> None:
        """Write every hello row in the raw bucket to `exp__hello.parquet` in the exp bucket, with DuckDB."""
        env = {
            **self._keys(),
            "S3_ENDPOINT": s3_endpoint,
            "RAW_BUCKET": raw_bucket,
            "EXP_BUCKET": exp_bucket,
        }
        self._node("export", env, network=network)

    @command()
    def build(
        self,
        exp_bucket: ExpBucketOption,
        s3_endpoint: S3EndpointOption,
        network: NetworkOption,
        out: Annotated[Path, typer.Option(help="The folder to build the site into")],
    ) -> None:
        """Build the page from the export under SITE_BASE_PREFIX plus ENV's folder, into `--out`, replacing what is there."""
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        env = {
            **self._keys(),
            "S3_ENDPOINT": s3_endpoint,
            "EXP_BUCKET": exp_bucket,
            "ASTRO_TELEMETRY_DISABLED": "1",
        }
        base = ("--base", self._site_base())
        self._node("build", env, args=base, network=network, out=out)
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
            listed = self.ctx.run(
                [*store, "network"], env=store_env, capture_output=True
            )
            store_network = json.loads(listed.stdout)
            env = {
                **store_keys(aws_config),
                "S3_ENDPOINT": store_network["s3_endpoint"],
            }
            self._node("test", env, network=store_network["network"])
        finally:
            self.ctx.run([*store, "down", "--volumes"], env=store_env)
            shutil.rmtree(aws_config.parent, ignore_errors=True)


class SiteD(BaseSiteBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("d")
    site_folder: str = "d"


class SiteN(BaseSiteBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("n")
    site_folder: str = "n"


class SiteP(BaseSiteBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("p")
    site_folder: str = ""


class Site(EnvBakebooks[BaseSiteBakebook]):
    d: BaseSiteBakebook = SiteD()
    n: BaseSiteBakebook = SiteN()
    p: BaseSiteBakebook = SiteP()


bakebook = Site.get()
