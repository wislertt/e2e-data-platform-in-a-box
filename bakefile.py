import tomllib
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Annotated, Unpack

import typer
import yaml
from bake import (
    Step,
    SteppedOptions,
    Steps,
    command,
    console,
    spawn_env,
    stepped_command,
)
from bakelib import (
    CiStep,
    EnvBakebook,
    EnvBakebooks,
    ForeachCommand,
    GcpLandingZoneEnv,
    LintStep,
    LintSteps,
    LocalMarkdownTrackerFactory,
    MetaBakebook,
    PreCommitSpace,
    PythonSpace,
    RenovateSpace,
    SecurityGitHubActionsSpace,
    TestStep,
    TestSteps,
    TestTier,
    ZervFlowFactory,
)
from bakelib.bakebooks.meta.bakebook import _ForeachOptions
from bakelib.spaces.github_actions import ZERV_FLOW
from bakelib_next.handoff import HandoffError, load_volumes, save_volumes
from bakelib_next.pages import publish
from object_store import (
    DEFAULT_OBJECT_STORE,
    IN_NETWORK_S3_ENDPOINT,
    Compose,
    Env,
    aws_config_path,
    current_project,
    env_code,
    get_store,
    project_down_command,
    project_network,
    store_running,
)
from object_store.naming import Bucket, bucket_name, load_platform_config

from bakelib_next import GlossaryLayoutFactory

OBJECT_STORE_LEAF = Path("undercurrents/platform/object-store")
CORE_LEAVES = [OBJECT_STORE_LEAF]
BATCH_INGEST_LEAF = Path("producer/1-ingestion/batch-ingest")
SITE_LEAF = Path("consumer/site")
JOB_LEAVES = [BATCH_INGEST_LEAF, SITE_LEAF]
PIN_FILE = Path(__file__).parent / "images.yaml"


class Stage(StrEnum):
    """A stage of `bake e2e`, named `<number>-<short name>`; members are in number order."""

    batch = "2-batch"
    site = "5-site"


def stages_to_run(stage: Stage | None) -> list[Stage]:
    return [stage] if stage else list(Stage)


@contextmanager
def core_started_if_down(
    running: bool, up: Callable[[], object], down: Callable[[], object]
) -> Generator[None]:
    """Start the core when it is not `running`, and stop it afterwards only then."""
    if running:
        yield
        return
    up()
    try:
        yield
    finally:
        down()


@contextmanager
def exit_on_error[E: Exception](error_type: type[E]) -> Generator[None]:
    """Turn an `error_type` raised inside into its message on stderr and exit code 1."""
    try:
        yield
    except error_type as error:
        console.error(str(error), markup=False)
        raise typer.Exit(1) from error


def busybox_image(registry: str) -> str:
    """The pinned BusyBox image under `registry`; an empty registry gives the upstream ref."""
    ref = yaml.safe_load(PIN_FILE.read_text())["images"]["busybox"]
    return f"{registry}/{ref}" if registry else ref


LEAF_PYPROJECT = """\
[project]
name = "{name}"
version = "0.0.0"
description = "{description}"
classifiers = ["Private :: Do Not Upload"]
requires-python = ">={python}"
dependencies = []

[dependency-groups]
dev = [
  "bakefile[lib]>=0.0.105",
  "deptry>=0.24.0",
  "pytest-cov>=7.0.0",
  "pytest>=9.0.2",
  "toml-sort>=0.24.3"
]

[build-system]
requires = ["uv_build>=0.11.0,<0.14"]
build-backend = "uv_build"

[tool.deptry]
# bake tooling, a dev dependency, never imported by the package
extend_exclude = ["bakefile.py"]
known_first_party = ["{package}"]

[tool.deptry.package_module_name_map]
bakefile = ["bake", "bakelib"]

[tool.ruff.lint.isort]
# so root `bake lint` and the leaf's own lint agree on the import groups
known-first-party = ["{package}"]
"""

LEAF_BAKEFILE = '''\
from bakelib import PythonSpace


class {cls}(PythonSpace):
    """{description}"""


bakebook = {cls}()
'''


def new_leaf_files(leaf: Path, description: str, python: str) -> dict[Path, str]:
    """The files of a new Python leaf at `leaf`, relative to it: a package named after the folder, no tests yet."""
    package = leaf.name.replace("-", "_")
    cls = "".join(part.title() for part in package.split("_")) + "Bakebook"
    fields = {
        "name": leaf.name,
        "package": package,
        "description": description,
        "python": python,
        "cls": cls,
    }
    return {
        Path("pyproject.toml"): LEAF_PYPROJECT.format(**fields),
        Path(".python-version"): f"{python}\n",
        Path("bakefile.py"): LEAF_BAKEFILE.format(**fields),
        Path("src") / package / "__init__.py": "",
    }


def root_excludes_missing(root_pyproject: dict, group: str) -> list[str]:
    """The root `pyproject.toml` keys whose exclude list lacks the top-level folder `group`."""
    keys = {
        "tool.ty.src.exclude": root_pyproject["tool"]["ty"]["src"]["exclude"],
        "tool.deptry.extend_exclude": root_pyproject["tool"]["deptry"][
            "extend_exclude"
        ],
    }
    return [key for key, excluded in keys.items() if group not in excluded]


def built_site_dir(project: str) -> Path:
    """Where `5-site` builds the page, one folder per Compose project so two worktrees never share one."""
    return Path(__file__).parent / SITE_LEAF / "build" / project


class BaseRootBakebook(
    EnvBakebook[GcpLandingZoneEnv],
    ZervFlowFactory,
    PythonSpace,
    MetaBakebook,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    GlossaryLayoutFactory,
    SecurityGitHubActionsSpace,
    RenovateSpace,
):
    bake_manage_content = True
    zerv_flow = ZERV_FLOW
    site_folder: str
    # GitHub Pages serves the repo under its name; a custom domain would make it "/"
    site_base_prefix: str = "/e2e-data-platform-in-a-box/"
    compose_project_name: str = ""
    object_store: str = DEFAULT_OBJECT_STORE
    local_aws_config: str = ""
    image_registry: str = ""

    @stepped_command(help="Start the core of the platform and wait until it is healthy")
    def up(self, **_: Unpack[SteppedOptions]) -> Steps[Step]:
        return Steps(
            {
                leaf.name: Step(
                    partial(self._run_leaf, leaf, "up"),
                    help=f"Start the {leaf.name} leaf",
                )
                for leaf in CORE_LEAVES
            }
        )

    @command()
    def down(self, volumes: bool = False) -> None:
        """Stop the core's shared Compose project; with --volumes also delete its data."""
        self.ctx.run(project_down_command(self._project(), volumes))

    @command()
    def e2e(
        self,
        logical_date: Annotated[
            str, typer.Option(help="The logical date to run, as YYYY-MM-DD")
        ],
        stage: Annotated[
            Stage | None,
            typer.Argument(help="Run only this stage (default: every stage)"),
        ] = None,
    ) -> None:
        """Run the stages for one logical date, starting the core first if it is down and stopping it again only then."""
        # the run's one wall clock read, passed into every job as `_loaded_at`
        loaded_at = datetime.now(UTC)
        try:
            day = date.fromisoformat(logical_date)
        except ValueError as error:
            console.error(f"--logical-date: {error}", markup=False)
            raise typer.Exit(1) from error
        project = self._project()
        with core_started_if_down(
            store_running(project),
            up=lambda: self.ctx.run(["bake", "up"]),
            down=lambda: self.down(volumes=False),
        ):
            for current in stages_to_run(stage):
                console.echo(f"stage {current.value}", highlight=False)
                self._run_stage(current, day, loaded_at, project)

    def _run_stage(
        self, stage: Stage, day: date, loaded_at: datetime, project: str
    ) -> None:
        config = load_platform_config()
        raw_bucket = bucket_name(self._env(), Bucket("raw"), config)
        match stage:
            case Stage.batch:
                compose = Compose(project, get_store(self.object_store))
                self._run_leaf(
                    BATCH_INGEST_LEAF,
                    "write-hello",
                    "--logical-date",
                    day.isoformat(),
                    "--loaded-at",
                    loaded_at.isoformat(),
                    "--raw-bucket",
                    raw_bucket,
                    "--s3-endpoint",
                    f"http://{compose.s3_address()}",
                )
            case Stage.site:
                export_location = [
                    "--exp-bucket",
                    bucket_name(self._env(), Bucket("exp", "site"), config),
                    "--s3-endpoint",
                    IN_NETWORK_S3_ENDPOINT,
                    "--network",
                    project_network(project),
                ]
                self._run_leaf(
                    SITE_LEAF, "export", "--raw-bucket", raw_bucket, *export_location
                )
                self._run_leaf(
                    SITE_LEAF,
                    "build",
                    *export_location,
                    "--out",
                    str(built_site_dir(project)),
                )

    @command(group_name="handoff", name="save")
    def handoff_save(
        self,
        to: Annotated[Path, typer.Option(help="An empty or new folder to save into")],
    ) -> None:
        """Stop the core and write one archive per volume of its Compose project into `--to`."""
        self.down(volumes=False)
        with exit_on_error(HandoffError):
            saved = save_volumes(
                self._project(), to, busybox_image(self.image_registry)
            )
        console.echo(f"saved volumes {', '.join(saved)} to {to}", highlight=False)

    @command(group_name="handoff", name="load")
    def handoff_load(
        self,
        source: Annotated[
            Path,
            typer.Option("--from", help="The folder `bake handoff save` wrote"),
        ],
    ) -> None:
        """Replace the stopped core's volumes with the archives in `--from`; refuse while the core is running."""
        with exit_on_error(HandoffError):
            loaded = load_volumes(
                self._project(), source, busybox_image(self.image_registry)
            )
        console.echo(
            f"loaded volumes {', '.join(loaded)} from {source}", highlight=False
        )

    @command(group_name="leaf", name="new")
    def leaf_new(
        self,
        path: Annotated[
            Path, typer.Argument(help="The new leaf's folder, from the repo root")
        ],
        description: Annotated[
            str, typer.Option(help="One sentence on what the leaf does")
        ],
    ) -> None:
        """Create a Python leaf with its pyproject, bakefile and empty package, lock it, and print the steps left by hand."""
        repo = Path(__file__).parent
        leaf = repo / path
        if path.is_absolute() or leaf.exists():
            console.error(
                f"{path} must be a new folder, relative to the repo root", markup=False
            )
            raise typer.Exit(1)
        python = (repo / ".python-version").read_text().strip()
        for name, text in new_leaf_files(path, description, python).items():
            (leaf / name).parent.mkdir(parents=True, exist_ok=True)
            (leaf / name).write_text(text)
        self.ctx.run(["uv", "lock"], cwd=leaf, env=spawn_env(leaf))
        root_pyproject = tomllib.loads((repo / "pyproject.toml").read_text())
        steps = [
            f'add Path("{path}") to CORE_LEAVES or JOB_LEAVES in bakefile.py',
            "write the leaf's first test under tests/; until then its `bake test` runs nothing",
        ] + [
            f'add "{path.parts[0]}" to {key} in the root pyproject.toml'
            for key in root_excludes_missing(root_pyproject, path.parts[0])
        ]
        console.echo(f"created {path}; left to do:", highlight=False)
        for step in steps:
            console.echo(f"- {step}", highlight=False)

    @command()
    def publish_site(
        self,
        site: Annotated[Path, typer.Option(help="The built site to publish")],
    ) -> None:
        """Replace ENV's folder on origin's gh-pages branch with the built site; `p`'s is the root, which keeps the other envs' folders."""
        with exit_on_error(RuntimeError):
            commit = publish(
                Path(__file__).parent,
                site,
                folder=self.site_folder,
                keep=[b.site_folder for b in Root.all()],
            )
        console.echo(
            f"published {site} to gh-pages {self.site_folder or 'the root'} as {commit}",
            highlight=False,
        )

    def _env(self) -> Env:
        return env_code(self.env)

    def _project(self) -> str:
        return current_project(
            self._env(), Path(__file__).parent, self.compose_project_name
        )

    @command()
    def console(self) -> None:
        """Print the URL and login of the running object store's web console."""
        self._run_leaf(OBJECT_STORE_LEAF, "console")

    def _sync_leaf(self, leaf: Path) -> None:
        """Create a Python leaf's environment when it has none."""
        if (leaf / "pyproject.toml").exists() and not (leaf / ".venv").exists():
            # without it bake runs the leaf in the root's .venv, which lacks the leaf's package
            self.ctx.run(
                ["uv", "sync", "--frozen", "--all-groups", "--all-extras"],
                cwd=leaf,
                env=spawn_env(leaf),
            )

    def _run_foreach(
        self, name: str, command_args: list[str], options: _ForeachOptions
    ) -> None:
        for leaf in CORE_LEAVES + JOB_LEAVES:
            self._sync_leaf(leaf)
        super()._run_foreach(name, command_args, options)

    def _run_leaf(self, leaf: Path, *args: str) -> None:
        self._sync_leaf(leaf)
        aws_config = str(aws_config_path(Path(__file__).parent, self.local_aws_config))
        site = {"SITE_BASE_PREFIX": self.site_base_prefix} if leaf == SITE_LEAF else {}
        self.ctx.run(
            ["bake", "-C", str(leaf), *args],
            env=spawn_env(leaf, prepend_venv=True)
            | {
                "AWS_CONFIG_FILE": aws_config,
                "AWS_SHARED_CREDENTIALS_FILE": aws_config,
            }
            | site,
        )

    def _get_test_folders(self) -> dict[TestTier, str]:
        # the default would put tests/e2e in the unit tier; _get_test_steps adds the root's own step
        return {}

    def _get_test_steps(self, **options: object) -> TestSteps:
        durations = options.get("durations")
        unit = TestStep(
            partial(
                self._test,
                tests_paths=["tests/", "bakelib_next/tests/"],
                coverage_report=False,
                # the e2e test needs Docker and runs in its own CI job
                extra_args="--ignore=tests/e2e",
                durations=durations if isinstance(durations, int) else None,
            ),
            at="test",
            tier="unit",
            fold=False,
            help="Run the tests in tests/ and bakelib_next/tests/, without tests/e2e",
        )
        return super()._get_test_steps(**options).add({"pytest-unit": unit})

    def _get_mise_tools(self) -> set[str]:
        return super()._get_mise_tools() | {"lychee", "aws-cli"}

    def _get_required_cli_tools(self) -> dict[str, set[Path] | None]:
        return {**super()._get_required_cli_tools(), "lychee": None}

    def _get_lint_steps(self, **options: object) -> LintSteps:
        links = LintStep(
            lambda: self.ctx.run(
                "lychee --offline --include-fragments --no-progress ."
            ),
            tier="fast",
            at="check",
            parallel=True,
        )
        return super()._get_lint_steps(**options).add({"links": links})

    def _get_ci_steps(self) -> dict[str, CiStep]:
        steps = super()._get_ci_steps()
        del steps["upload-coverage-reports-to-codecov"]
        del steps["sonarqube-scan"]
        return steps


def root_bakebook[B: BaseRootBakebook](cls: type[B]) -> B:
    return cls(
        sub_bakebooks=list(map(str, CORE_LEAVES + JOB_LEAVES)),
        foreach_commands={"lint": ForeachCommand(), "test": ForeachCommand()},
    )


class RootD(BaseRootBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("d")
    site_folder: str = "d"


class RootN(BaseRootBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("n")
    site_folder: str = "n"


class RootP(BaseRootBakebook):
    env: GcpLandingZoneEnv = GcpLandingZoneEnv("p")
    site_folder: str = ""


class Root(EnvBakebooks[BaseRootBakebook]):
    d: BaseRootBakebook = root_bakebook(RootD)
    n: BaseRootBakebook = root_bakebook(RootN)
    p: BaseRootBakebook = root_bakebook(RootP)


bakebook = Root.get()
