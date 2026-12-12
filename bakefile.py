from typing import ClassVar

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
