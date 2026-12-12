import os
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Annotated, ClassVar, Unpack

import typer
from bake import Skip, Step, SteppedOptions, Steps, command, stepped_command
from bakelib import (
    BaseEnv,
    BaseFactory,
    CiStep,
    EnvBakebook,
    EnvBakebooks,
    LocalMarkdownTrackerFactory,
    MetaBakebook,
    PreCommitSpace,
    PythonSpace,
    RenovateSpace,
    ZervFlowFactory,
    params,
)
from bakelib.bakebooks.environ.base import EnvPriorityOrderType
from bakelib.spaces.github_actions import (
    ZERV_CHECK_DEPLOY_ENV_LABELS,
    ZERV_FLOW,
    ZervFlowJob,
    ZervFlowJobs,
)
from bakelib_next.archived_repos import ArchivedReposSpace
from bakelib_next.github_settings import (
    Environment,
    GitHubSettings,
    GitHubSettingsSpace,
    Label,
    Pages,
    Ruleset,
)
from bakelib_next.state_store import StateSpace

from undercurrents.platform.core import state_volumes
from undercurrents.platform.core.measure import GB, DockerProbe, measure, report
from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.images import (
    VERSIONS_FILE,
    Crane,
    load_images,
    load_upstream_repos,
    mirror,
    render_env,
)
from undercurrents.platform.stages.ai import smoke as ai_smoke
from undercurrents.platform.stages.batch import stage as batch_stage
from undercurrents.platform.stages.catalog import smoke as catalog_smoke
from undercurrents.platform.stages.site import pages
from undercurrents.platform.stages.site import smoke as site_smoke
from undercurrents.platform.stages.site import stage as site_stage
from undercurrents.platform.stages.streaming import smoke as streaming_smoke
from undercurrents.platform.stores.protocol import ObjectStoreName

IMAGES_ENV_FILE = VERSIONS_FILE.parent / ".env.images"
REPO = VERSIONS_FILE.parents[2]
MEASUREMENTS_DIR = REPO / "measurements"
# its own Compose project, since a measurement ends by deleting the stage's volumes
MEASURE_PROJECT = "e2e-measure"
MEASURE_LOADED_AT = datetime(2026, 1, 2, tzinfo=UTC)
MEASURE_DAY = MEASURE_LOADED_AT.date()

SQUASH_PULL_REQUEST = {
    "type": "pull_request",
    "parameters": {
        "allowed_merge_methods": ["squash"],
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": False,
        "require_code_owner_review": False,
        "require_last_push_approval": False,
        "required_review_thread_resolution": False,
    },
}

GITHUB_SETTINGS = GitHubSettings(
    repo="wislertt/e2e-data-platform-in-a-box",
    labels=[
        Label("deploy-d", "0e8a16", "Deploy this PR to d and hold d's env lock"),
        Label("deploy-n", "fbca04", "Deploy this PR to n and hold n's env lock"),
        Label("deploy-p", "d93f0b", "Deploy this PR to p and hold p's env lock"),
        Label("pre-release", "5319e7", "Give this PR a zerv pre-release version"),
    ],
    rulesets=[
        Ruleset(
            "main",
            include=["refs/heads/main"],
            rules=[
                {"type": "deletion"},
                {"type": "non_fast_forward"},
                SQUASH_PULL_REQUEST,
            ],
        ),
        # no deletion rule: develop is deleted and recreated from main at each milestone
        Ruleset(
            "develop",
            include=["refs/heads/develop"],
            rules=[{"type": "non_fast_forward"}, SQUASH_PULL_REQUEST],
        ),
    ],
    pages=Pages(branch="gh-pages"),
    environments=[
        Environment("d"),
        Environment("n"),
        Environment("p", reviewers=["wislertt"]),
    ],
)


class Stage(StrEnum):
    """A stage of the staged run; the members are in run order."""

    batch = "batch"
    site = "site"


class MeasuredStage(StrEnum):
    """Every stage's Compose profile, in run order."""

    streaming = "streaming"
    batch = "batch"
    catalog = "catalog"
    ai = "ai"
    site = "site"


BusinessDayOption = Annotated[
    str, typer.Option(help="Business day to run, as YYYY-MM-DD")
]
StageOption = Annotated[
    Stage | None, typer.Option(help="Run only this stage (default: every stage)")
]
CatchUpOption = Annotated[
    bool,
    typer.Option(
        help="First run each business day after the newest state snapshot's, one day at a time"
    ),
]


def business_days(day: date, last_saved: date | None) -> list[date]:
    """The days a run loads to reach `day`: every day after `last_saved` in order, or `day` alone."""
    if last_saved is None or last_saved >= day:
        return [day]
    return [
        last_saved + timedelta(days=n) for n in range(1, (day - last_saved).days + 1)
    ]


def cancellable(job: ZervFlowJob) -> ZervFlowJob:
    """The CI job, cancelled by the PR's next run of it."""
    return ZervFlowJob(
        job.name,
        f"{job.text}concurrency:\n"
        f"    group: ci-{job.name}-${{{{ github.event.pull_request.number || github.ref }}}}\n"
        "    cancel-in-progress: true\n",
    )


class PlatformEnv(BaseEnv):
    ENV_PRIORITY_ORDER: ClassVar[EnvPriorityOrderType] = ("d", "n", "p")


class RootBakebook(
    ZervFlowFactory,
    PythonSpace,
    MetaBakebook,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    BaseFactory,
    GitHubSettingsSpace,
    ArchivedReposSpace,
    StateSpace,
    RenovateSpace,
    EnvBakebook[PlatformEnv],
):
    bake_manage_content = True
    zerv_flow = ZERV_FLOW
    image_registry: str = "ghcr.io/wislertt/e2e-data-platform-in-a-box"
    object_store: ObjectStoreName = "rustfs"

    @command()
    def images_env(self, output: Path = IMAGES_ENV_FILE) -> None:
        """Write the Compose env file that names every pinned image in IMAGE_REGISTRY; empty names the upstream refs."""
        output.write_text(render_env(load_images(), self.image_registry))

    @command()
    def mirror_images(self) -> None:
        """Copy each pinned image whose digest the mirror registry lacks, all architectures."""
        report = mirror(
            load_images(), self.image_registry, Crane(), dry_run=self.ctx.obj.dry_run
        )
        verb = "would copy" if self.ctx.obj.dry_run else "copied"
        print(f"{verb}: {', '.join(report.copied) or 'nothing'}")
        print(f"already mirrored: {', '.join(report.present) or 'nothing'}")

    @stepped_command(fail_fast=True)
    def up(self, **_: Unpack[SteppedOptions]) -> Steps[Step]:
        """Bring up the platform core (object store, Polaris, Postgres) and set it up; a rerun changes nothing."""
        return self._get_up_steps(self.platform())

    def _get_up_steps(self, platform: Platform) -> Steps[Step]:

        def changed(what: str, result: bool | list[str]) -> Skip | None:
            if not result:
                return Skip(f"{what}: nothing changed")
            for change in result if isinstance(result, list) else []:
                print(change)
            return None

        return Steps(
            {
                "store-and-postgres": Step(platform.start_store_and_postgres),
                "state-bucket": Step(
                    lambda: changed("state bucket", platform.ensure_state_bucket())
                ),
                "terraform-core": Step(
                    lambda: changed("terraform core", platform.apply_terraform_core())
                ),
                "store-iam": Step(
                    lambda: changed("store iam", platform.apply_store_iam())
                ),
                "polaris": Step(platform.start_polaris),
                "polaris-setup": Step(
                    lambda: changed("polaris", platform.setup_polaris())
                ),
            }
        )

    @stepped_command(fail_fast=True)
    def e2e(
        self,
        business_day: BusinessDayOption,
        stage: StageOption = None,
        catch_up: CatchUpOption = False,
        **_: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        """Run the stages for a business day on the platform core, starting and stopping each stage's services."""
        platform = self.platform()
        loaded_at = datetime.now(UTC)
        day = date.fromisoformat(business_day)
        latest = self.state_store().latest() if catch_up else None
        days = business_days(day, date.fromisoformat(latest.label) if latest else None)

        def batch(day: date) -> None:
            row = batch_stage.run(platform, day, loaded_at=loaded_at)
            print(f"stage batch: raw.hello holds {row}")

        def site(_: date) -> None:
            print(f"stage site: built {site_stage.run(platform)}")

        stages = {Stage.batch: batch, Stage.site: site}
        selected = [stage] if stage else list(Stage)
        steps = self._get_up_steps(platform)
        for d in days:
            suffix = f"-{d}" if len(days) > 1 else ""
            steps.add(
                {
                    f"stage-{s.value}{suffix}": Step(lambda s=s, d=d: stages[s](d))
                    for s in selected
                }
            )
        return steps

    @stepped_command(fail_fast=True)
    def measure(
        self,
        stage: Annotated[
            MeasuredStage, typer.Option(help="Stage whose Compose profile to measure")
        ],
        budget_gb: Annotated[
            float,
            typer.Option(
                help="Fail when the stage's total peak memory exceeds this many GB",
                envvar="MEASURE_BUDGET_GB",
            ),
        ] = 8.0,
        output_dir: Annotated[
            Path, typer.Option(help="Folder to write <stage>.json to")
        ] = MEASUREMENTS_DIR,
        idle_seconds: Annotated[
            float,
            typer.Option(
                help="Seconds to sample the stage idle, once it is up and before its workload"
            ),
        ] = 30.0,
        **_: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        """Run a stage's profile on a throwaway core, sample its memory idle and under its smoke workload, and hold it to the budget."""
        platform = self.platform(
            project=os.environ.get("COMPOSE_PROJECT_NAME") or MEASURE_PROJECT
        )
        workloads = {
            MeasuredStage.streaming: lambda: streaming_smoke.run(platform),
            MeasuredStage.batch: lambda: batch_stage.run(
                platform, MEASURE_DAY, MEASURE_LOADED_AT
            ),
            MeasuredStage.catalog: lambda: catalog_smoke.run(platform),
            MeasuredStage.ai: lambda: ai_smoke.run(platform),
            MeasuredStage.site: lambda: site_smoke.run(platform),
        }

        services = {
            MeasuredStage.streaming: streaming_smoke.SERVICES,
            MeasuredStage.batch: batch_stage.SERVICES,
            MeasuredStage.catalog: catalog_smoke.SERVICES,
            MeasuredStage.ai: ai_smoke.SERVICES,
            MeasuredStage.site: site_smoke.SERVICES,
        }

        def start() -> None:
            platform.compose.run(
                *platform.stage_profile(stage),
                "up",
                "--detach",
                "--wait",
                *services[stage],
            )

        def measure_stage() -> None:
            try:
                measurement = measure(
                    stage.value,
                    workloads[stage],
                    DockerProbe(platform.project, platform.stage_images(stage)),
                    budget_bytes=round(budget_gb * GB),
                    start=start,
                    idle_seconds=idle_seconds,
                )
            except Exception:
                platform.compose.run(
                    *platform.stage_profile(stage), "logs", "--tail", "50", check=False
                )
                raise
            finally:
                platform.down(volumes=True)
            print(measurement.summary_table())
            summary = os.environ.get("GITHUB_STEP_SUMMARY")
            path = report(measurement, output_dir, Path(summary) if summary else None)
            print(f"wrote {path}")

        steps = Steps({"pull": Step(lambda: platform.pull_stage(stage))})
        steps.add(self._get_up_steps(platform))
        if stage is MeasuredStage.site:

            def prepare_batch() -> None:
                batch_stage.run(platform, MEASURE_DAY, MEASURE_LOADED_AT)

            # the site exports what stage 2 wrote, so the batch stub runs first, unmeasured
            steps.add({"prepare-batch": Step(prepare_batch)})
        steps.add({"measure": Step(measure_stage)})
        return steps

    @command()
    def down(self, volumes: bool = False) -> None:
        """Stop the platform core; with --volumes, also delete the store and Postgres volumes."""
        self.platform().down(volumes=volumes)

    @command()
    def pack_state(
        self,
        to: Annotated[
            Path, typer.Option(help="Folder to write one tar per state volume to")
        ],
    ) -> None:
        """Stop the platform and pack its state volumes (object store, Polaris's Postgres) for the next stage's job."""
        self._pack_state(to)

    @command()
    def unpack_state(
        self,
        source: Annotated[
            Path, typer.Option("--from", help="Folder `bake pack-state` wrote")
        ],
    ) -> None:
        """Create the state volumes from `bake pack-state`'s tars; the volumes must not exist yet."""
        state_volumes.unpack(self.platform(), source)

    @command()
    def publish_site(self, remote: str = "origin") -> None:
        """Publish the env's built site to its gh-pages folder (root for p), one orphan commit, force-pushed."""
        built = site_stage.site_dir(self.platform())
        commit = pages.publish(REPO, built, env=str(self.env), remote=remote)
        print(f"published {built} to {pages.BRANCH} as {commit}")

    @command()
    def conformance(self) -> None:
        """Run the object store conformance suite against OBJECT_STORE on a throwaway platform core."""
        self._python_run("uv run pytest tests/conformance -v")

    def _get_github_settings(self) -> GitHubSettings:
        return GITHUB_SETTINGS

    def _get_state_name(self) -> str:
        return f"state-{self.env}"

    def _get_state_repo(self) -> str:
        return os.environ.get("GITHUB_REPOSITORY") or GITHUB_SETTINGS.repo

    def _pack_state(self, folder: Path) -> None:
        for archive in state_volumes.pack(self.platform(), folder):
            print(f"packed {archive.name}")

    def _unpack_state(self, folder: Path | None) -> None:
        platform = self.platform()
        platform.down(volumes=True)
        if folder is not None:
            state_volumes.unpack(platform, folder)

    def _get_upstream_repos(self) -> list[str]:
        return load_upstream_repos()

    def platform(self, project: str | None = None) -> Platform:
        """The platform core, with its images env file written for the current IMAGE_REGISTRY."""
        self.images_env(output=IMAGES_ENV_FILE)
        return Platform(
            env=str(self.env),
            object_store=self.object_store,
            project=project,
            images_env=IMAGES_ENV_FILE,
        )

    def test(self, durations: params.DurationsOption = None) -> None:
        # no package code yet, so coverage has nothing to measure
        self._test(
            tests_paths=["tests/", "bakelib_next/tests/"],
            coverage_report=False,
            durations=durations,
            # need Docker and minutes; `bake conformance` and `uv run pytest tests/e2e` run them
            extra_args="--ignore=tests/conformance --ignore=tests/e2e",
        )

    def _get_zerv_flow_jobs(self) -> ZervFlowJobs:
        jobs = super()._get_zerv_flow_jobs()
        # ci.yml has no run-wide concurrency, so a new push cancels the checks but never a deploy
        jobs.ci.checks.jobs = [cancellable(job) for job in jobs.ci.checks.jobs]
        jobs.ci.deploy_with_env.jobs.append(ZERV_CHECK_DEPLOY_ENV_LABELS)
        return jobs

    def _get_ci_steps(self) -> dict[str, CiStep]:
        # P0 runs without secrets, so the token-based uploads are left out
        steps = super()._get_ci_steps()
        del steps["upload-coverage-reports-to-codecov"]
        del steps["sonarqube-scan"]
        return steps


class DBakebook(RootBakebook):
    env: PlatformEnv = PlatformEnv("d")


class NBakebook(RootBakebook):
    env: PlatformEnv = PlatformEnv("n")


class PBakebook(RootBakebook):
    env: PlatformEnv = PlatformEnv("p")


class Bakebooks(EnvBakebooks[RootBakebook]):
    d = DBakebook()
    n = NBakebook()
    p = PBakebook()


bakebook = Bakebooks.get()
