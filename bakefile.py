from pathlib import Path

from bakelib import (
    CiStep,
    LintStep,
    LintSteps,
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

    def _get_mise_tools(self) -> set[str]:
        return super()._get_mise_tools() | {"lychee"}

    def _get_required_cli_tools(self) -> dict[str, set[Path] | None]:
        return {**super()._get_required_cli_tools(), "lychee": None}

    def _get_lint_steps(self, **options: object) -> LintSteps:
        # offline, so an external site going down never fails lint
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
        # P0 runs without secrets, so the token-based uploads are left out
        steps = super()._get_ci_steps()
        del steps["upload-coverage-reports-to-codecov"]
        del steps["sonarqube-scan"]
        return steps


bakebook = RootBakebook()
