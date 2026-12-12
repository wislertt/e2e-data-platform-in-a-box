from pathlib import Path
from typing import ClassVar

from bake import command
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

from undercurrents.platform.images import (
    VERSIONS_FILE,
    Crane,
    load_images,
    mirror,
    render_env,
)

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

    def test(self, durations: params.DurationsOption = None) -> None:
        # no package code yet, so coverage has nothing to measure
        self._test(tests_paths="tests/", coverage_report=False, durations=durations)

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
