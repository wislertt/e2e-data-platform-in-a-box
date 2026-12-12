from pathlib import Path
from typing import ClassVar, Unpack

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
    ZervFlowFactory,
    params,
)
from bakelib.bakebooks.environ.base import EnvPriorityOrderType
from bakelib.spaces.github_actions import ZERV_FLOW

from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.images import (
    VERSIONS_FILE,
    Crane,
    load_images,
    mirror,
    render_env,
)
from undercurrents.platform.stores.protocol import ObjectStoreName

IMAGES_ENV_FILE = VERSIONS_FILE.parent / ".env.images"


class PlatformEnv(BaseEnv):
    ENV_PRIORITY_ORDER: ClassVar[EnvPriorityOrderType] = ("d", "n", "p")


class RootBakebook(
    ZervFlowFactory,
    PythonSpace,
    MetaBakebook,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    BaseFactory,
    EnvBakebook[PlatformEnv],
):
    bake_manage_content = True
    zerv_flow = ZERV_FLOW
    image_registry: str = "ghcr.io/wislertt/e2e-data-platform-in-a-box"
    object_store: ObjectStoreName = "rustfs"

    @command()
    def images_env(self, output: Path = IMAGES_ENV_FILE) -> None:
        """Write the Compose env file that names every pinned image in the mirror registry."""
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
        return self._get_up_steps()

    def _get_up_steps(self) -> Steps[Step]:
        platform = self.platform()

        def changed(what: str, result: bool | list[str]) -> Skip | None:
            if not result:
                return Skip(f"{what}: nothing changed")
            for change in result if isinstance(result, list) else []:
                print(change)
            return None

        return Steps(
            {
                "images-env": Step(lambda: self.images_env()),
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

    @command()
    def down(self, volumes: bool = False) -> None:
        """Stop the platform core; with --volumes, also delete the store and Postgres volumes."""
        self.platform().down(volumes=volumes)

    @command()
    def conformance(self) -> None:
        """Run the object store conformance suite against OBJECT_STORE on a throwaway platform core."""
        self._python_run("uv run pytest tests/conformance -v")

    def platform(self) -> Platform:
        return Platform(env=str(self.env), object_store=self.object_store)

    def test(self, durations: params.DurationsOption = None) -> None:
        # no package code yet, so coverage has nothing to measure
        self._test(
            tests_paths="tests/",
            coverage_report=False,
            durations=durations,
            # needs Docker and minutes; `bake conformance` runs it
            extra_args="--ignore=tests/conformance",
        )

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
