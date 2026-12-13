import subprocess
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Annotated, Unpack

import typer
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
    ForeachCommand,
    LintStep,
    LintSteps,
    LocalMarkdownTrackerFactory,
    MetaBakebook,
    PreCommitSpace,
    PythonSpace,
    RenovateSpace,
    SecurityGitHubActionsSpace,
    ZervFlowFactory,
    params,
)
from bakelib.bakebooks.meta.bakebook import _ForeachOptions
from bakelib.spaces.github_actions import ZERV_FLOW
from bakelib_next.pages import publish
from object_store import (
    DEFAULT_OBJECT_STORE,
    Compose,
    Env,
    aws_config_path,
    current_project,
    get_store,
    project_down_command,
)
from object_store.naming import Bucket, bucket_name, load_platform_config
from object_store.store import S3_CONTAINER_PORT, S3_SERVICE

from bakelib_next import GlossaryLayoutFactory

OBJECT_STORE_LEAF = Path("undercurrents/platform/object-store")
CORE_LEAVES = [OBJECT_STORE_LEAF]
BATCH_INGEST_LEAF = Path("producer/1-ingestion/batch-ingest")
SITE_LEAF = Path("consumer/site")
JOB_LEAVES = [BATCH_INGEST_LEAF, SITE_LEAF]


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


def core_running(project: str) -> bool:
    result = subprocess.run(
        ["docker", "compose", "--project-name", project, "ps"]
        + ["--status", "running", "--services"],
        capture_output=True,
        text=True,
        check=True,
    )
    return S3_SERVICE in result.stdout.split()


class RootBakebook(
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
    env: Env = "d"
    compose_project_name: str = ""
    object_store: str = DEFAULT_OBJECT_STORE
    local_aws_config: str = ""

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
            core_running(project),
            up=lambda: self.ctx.run(["bake", "up"]),
            down=lambda: self.down(volumes=False),
        ):
            for each in stages_to_run(stage):
                console.echo(f"stage {each.value}", highlight=False)
                self._run_stage(each, day, loaded_at, project)

    def _run_stage(
        self, stage: Stage, day: date, loaded_at: datetime, project: str
    ) -> None:
        config = load_platform_config()
        endpoint = (
            f"http://{Compose(project, get_store(self.object_store)).s3_address()}"
        )
        match stage:
            case Stage.batch:
                self._run_leaf(
                    BATCH_INGEST_LEAF,
                    "write-hello",
                    "--logical-date",
                    day.isoformat(),
                    "--loaded-at",
                    loaded_at.isoformat(),
                    "--raw-bucket",
                    bucket_name(self.env, Bucket("raw"), config),
                    "--s3-endpoint",
                    endpoint,
                )
            case Stage.site:
                # the site's jobs run in containers, which reach the store over the project's network
                network_endpoint = f"http://{S3_SERVICE}:{S3_CONTAINER_PORT}"
                exp_bucket = bucket_name(self.env, Bucket("exp", "site"), config)
                self._run_leaf(
                    SITE_LEAF,
                    "export",
                    "--raw-bucket",
                    bucket_name(self.env, Bucket("raw"), config),
                    "--exp-bucket",
                    exp_bucket,
                    "--s3-endpoint",
                    network_endpoint,
                    "--compose-project",
                    project,
                )
                self._run_leaf(
                    SITE_LEAF,
                    "build",
                    "--exp-bucket",
                    exp_bucket,
                    "--s3-endpoint",
                    network_endpoint,
                    "--compose-project",
                    project,
                )

    @command()
    def publish_site(
        self,
        site: Annotated[Path, typer.Option(help="The built site to publish")],
        remote: Annotated[
            str, typer.Option(help="The git remote to push to")
        ] = "origin",
    ) -> None:
        """Replace ENV's folder on the remote's gh-pages branch with the built site."""
        if self.env == "p":
            console.error("publishing p to the root of gh-pages arrives in P0 PR 10")
            raise typer.Exit(1)
        try:
            commit = publish(
                Path(__file__).parent, site, folder=self.env, remote=remote
            )
        except RuntimeError as error:
            console.error(str(error), markup=False)
            raise typer.Exit(1) from error
        console.echo(
            f"published {site} to gh-pages/{self.env}/ as {commit}", highlight=False
        )

    def _project(self) -> str:
        return current_project(
            self.env, Path(__file__).parent, self.compose_project_name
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
        self.ctx.run(
            ["bake", "-C", str(leaf), *args],
            env=spawn_env(leaf, prepend_venv=True)
            | {
                "AWS_CONFIG_FILE": aws_config,
                "AWS_SHARED_CREDENTIALS_FILE": aws_config,
            },
        )

    def test(self, durations: params.DurationsOption = None) -> None:
        self._test(
            tests_paths=["tests/", "bakelib_next/tests/"],
            coverage_report=False,
            # the e2e test needs Docker and runs in its own CI job
            extra_args="--ignore=tests/e2e",
            durations=durations,
        )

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


bakebook = RootBakebook(
    sub_bakebooks=list(map(str, CORE_LEAVES + JOB_LEAVES)),
    foreach_commands={"lint": ForeachCommand(), "test": ForeachCommand()},
)
