from functools import partial
from pathlib import Path
from typing import Unpack

from bake import Step, SteppedOptions, Steps, command, spawn_env, stepped_command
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
from bakelib.spaces.github_actions import ZERV_FLOW
from object_store import Env, current_project, project_down_command

from bakelib_next import GlossaryLayoutFactory

OBJECT_STORE_LEAF = Path("undercurrents/platform/object-store")
CORE_LEAVES = [OBJECT_STORE_LEAF]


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
        project = current_project(
            self.env, Path(__file__).parent, self.compose_project_name
        )
        self.ctx.run(project_down_command(project, volumes))

    @command()
    def console(self) -> None:
        """Print the URL and login of the running object store's web console."""
        self._run_leaf(OBJECT_STORE_LEAF, "console")

    def _run_leaf(self, leaf: Path, *args: str) -> None:
        if not (leaf / ".venv").exists():
            # bake's own first-use sync cannot import a leaf's package in the same process
            self.ctx.run(
                ["uv", "sync", "--frozen", "--all-groups", "--all-extras"],
                cwd=leaf,
                env=spawn_env(leaf),
            )
        self.ctx.run(
            ["bake", "-C", str(leaf), *args], env=spawn_env(leaf, prepend_venv=True)
        )

    def test(self, durations: params.DurationsOption = None) -> None:
        self._test(
            tests_paths=["tests/", "bakelib_next/tests/"],
            coverage_report=False,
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
    sub_bakebooks=list(map(str, CORE_LEAVES)),
    foreach_commands={"lint": ForeachCommand(), "test": ForeachCommand()},
)
