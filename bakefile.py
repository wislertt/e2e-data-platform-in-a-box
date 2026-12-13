from bakelib import (
    CiStep,
    LocalMarkdownTrackerFactory,
    MetaBakebook,
    PreCommitSpace,
    PythonSpace,
    SecurityGitHubActionsSpace,
    ZervFlowFactory,
    params,
)
from bakelib.spaces.github_actions import ZERV_FLOW

from bakelib_next import GlossaryLayoutFactory


class RootBakebook(
    ZervFlowFactory,
    PythonSpace,
    MetaBakebook,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    GlossaryLayoutFactory,
    SecurityGitHubActionsSpace,
):
    bake_manage_content = True
    zerv_flow = ZERV_FLOW

    def test(self, durations: params.DurationsOption = None) -> None:
        # no package code at the root, so coverage has nothing to measure
        self._test(
            tests_paths=["bakelib_next/tests/"],
            coverage_report=False,
            durations=durations,
        )

    def _get_ci_steps(self) -> dict[str, CiStep]:
        # P0 runs without secrets, so the token-based uploads are left out
        steps = super()._get_ci_steps()
        del steps["upload-coverage-reports-to-codecov"]
        del steps["sonarqube-scan"]
        return steps


bakebook = RootBakebook()
