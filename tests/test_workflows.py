"""The CI pattern: only the entry workflows have their own trigger, CI cancels a superseded run and CD never cancels."""

import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
ENTRY_WORKFLOWS = {"ci.yml", "cd.yml", "semantic-pull-request.yml", "security.yml"}


def load(path: Path) -> dict[str, Any]:
    # YAML 1.1 reads the `on:` key as True
    workflow = yaml.safe_load(path.read_text())
    workflow["on"] = workflow.pop(True, workflow.get("on"))
    return workflow


def called(workflows: Path, caller: str) -> dict[str, dict[str, Any]]:
    return {
        job["uses"].removeprefix("$/.github/workflows/"): job
        for job in load(workflows / caller)["jobs"].values()
        if job.get("uses", "").startswith("$/")
    }


def pattern_problems(workflows: Path) -> list[str]:
    callers = called(workflows, "ci.yml").keys() | called(workflows, "cd.yml").keys()
    problems = []
    for path in sorted(workflows.glob("*.y*ml")):
        if path.name in ENTRY_WORKFLOWS:
            continue
        if set(load(path)["on"] or {}) != {"workflow_call"}:
            problems.append(f"{path.name} has its own trigger")
        if path.name not in callers:
            problems.append(f"{path.name} is not called from ci.yml or cd.yml")
    return problems


def test_only_the_entry_workflows_have_their_own_trigger_and_ci_or_cd_calls_the_rest() -> (
    None
):
    assert pattern_problems(WORKFLOWS) == []


def test_the_check_fails_on_a_workflow_with_its_own_trigger(tmp_path: Path) -> None:
    for path in WORKFLOWS.glob("*.yml"):
        (tmp_path / path.name).write_text(path.read_text())
    (tmp_path / "rogue.yml").write_text(
        "on:\n    push:\njobs:\n    x:\n        runs-on: ubuntu-latest\n"
    )

    assert pattern_problems(tmp_path) == [
        "rogue.yml has its own trigger",
        "rogue.yml is not called from ci.yml or cd.yml",
    ]


@pytest.mark.parametrize(
    ("caller", "cancels"),
    [pytest.param("ci.yml", True, id="ci"), pytest.param("cd.yml", False, id="cd")],
)
def test_ci_cancels_a_superseded_run_and_cd_never_cancels(
    caller: str, cancels: bool
) -> None:
    workflow = load(WORKFLOWS / caller)

    assert workflow["concurrency"]["cancel-in-progress"] is cancels
    for job in workflow["jobs"].values():
        assert "concurrency" not in job


@pytest.mark.parametrize("caller", ["ci.yml", "cd.yml"])
def test_ci_and_cd_lint_and_test_every_leaf(caller: str) -> None:
    workflows = called(WORKFLOWS, caller)

    assert "foreach-lint.yml" in workflows
    assert "foreach-test.yml" in workflows


def test_no_workflow_starts_or_stops_the_core_directly() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        for job in load(path)["jobs"].values():
            for step in job.get("steps", []):
                for line in step.get("run", "").splitlines():
                    assert line.split()[:2] not in (["bake", "up"], ["bake", "down"])


def test_ci_runs_the_e2e_chain_in_one_arm_job_with_no_secrets_and_uploads_the_site() -> (
    None
):
    caller = called(WORKFLOWS, "ci.yml")["e2e.yml"]
    workflow = load(WORKFLOWS / "e2e.yml")
    (job,) = workflow["jobs"].values()

    assert "secrets" not in caller
    assert "secrets." not in (WORKFLOWS / "e2e.yml").read_text()
    assert job["runs-on"] == "ubuntu-24.04-arm"
    assert any(
        step.get("uses", "").startswith("actions/upload-artifact@")
        for step in job["steps"]
    )


def test_a_push_reruns_ci_and_a_label_change_does_not() -> None:
    types = load(WORKFLOWS / "ci.yml")["on"]["pull_request"]["types"]

    assert "synchronize" in types
    assert not {"labeled", "unlabeled"} & set(types)


def test_ci_reads_the_deploy_labels_when_it_runs() -> None:
    job = load(WORKFLOWS / "ci.yml")["jobs"]["check-deploy-env-labels"]

    assert job["uses"].startswith(
        "wislertt/zerv/.github/workflows/shared-check-pr-labels-with-prefix.yml@"
    )
    assert job["with"]["prefix"] == "deploy-"
    # without it the check falls back to the labels frozen in the event
    assert job["permissions"]["pull-requests"] == "read"


def test_ci_deploys_d_only_with_the_deploy_d_label_and_only_after_e2e_passes() -> None:
    caller = called(WORKFLOWS, "ci.yml")["deploy.yml"]
    condition = caller["if"]
    needs = caller["needs"]

    assert {"e2e", "check-deploy-env-labels"} <= set(
        [needs] if isinstance(needs, str) else needs
    )
    assert "needs.check-deploy-env-labels.outputs.labels" in condition
    assert "'deploy-d'" in condition
    assert "github.event.pull_request.labels" not in condition
    # a status function in `if` would run the deploy after a failed or skipped e2e
    for status in ("always()", "failure()", "cancelled()"):
        assert status not in condition


def test_the_deploy_publishes_the_site_the_e2e_job_uploaded() -> None:
    (e2e,) = load(WORKFLOWS / "e2e.yml")["jobs"].values()
    (deploy,) = load(WORKFLOWS / "deploy.yml")["jobs"].values()

    def artifacts(job: dict[str, Any], action: str) -> list[str]:
        return [
            step["with"]["name"]
            for step in job["steps"]
            if step.get("uses", "").startswith(f"actions/{action}@")
        ]

    assert artifacts(deploy, "download-artifact") == artifacts(e2e, "upload-artifact")
    assert any(
        step.get("run", "").startswith("bake publish-site") for step in deploy["steps"]
    )


# bake writes these jobs into the managed ci.yml and cd.yml
MANAGED_WRITERS = {
    ("ci.yml", "tag-pre-release"),
    ("cd.yml", "semantic-release"),
    ("cd.yml", "create-version-prefix-tags"),
}


def contents_writers(workflows: Path) -> set[tuple[str, str]]:
    writers = set()
    for path in sorted(workflows.glob("*.y*ml")):
        workflow = load(path)
        for scope, permissions in [("", workflow.get("permissions"))] + [
            (name, job.get("permissions")) for name, job in workflow["jobs"].items()
        ]:
            if permissions == "write-all" or (
                isinstance(permissions, dict) and permissions.get("contents") == "write"
            ):
                writers.add((path.name, scope))
    return writers


def test_only_the_deploy_job_and_its_caller_can_write_contents() -> None:
    assert contents_writers(WORKFLOWS) - MANAGED_WRITERS == {
        ("ci.yml", "deploy-d"),
        ("deploy.yml", "deploy"),
    }


def test_every_secret_is_optional_and_says_what_it_is_for() -> None:
    secrets = tomllib.loads((ROOT / "fnox.toml").read_text())["secrets"]

    assert {"DOCKERHUB_USERNAME", "DOCKERHUB_TOKEN", "ANTHROPIC_API_KEY"} <= set(
        secrets
    )
    for name, secret in secrets.items():
        assert secret.get("if_missing") == "ignore", name
        assert secret.get("description", "").strip(), name


def test_git_ignores_a_local_secrets_list() -> None:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", "--no-index", "fnox.local.toml"],
        cwd=ROOT,
        check=False,
    )

    assert result.returncode == 0
