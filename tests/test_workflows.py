"""The CI pattern: only the entry workflows have their own trigger, CI cancels a superseded run and CD never cancels."""

import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

from bakefile import Stage

ROOT = Path(__file__).parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
ENTRY_WORKFLOWS = {
    "ci.yml",
    "cd.yml",
    "semantic-pull-request.yml",
    "security.yml",
    "pr-unlock.yml",
}
ZERV = "wislertt/zerv/.github/workflows/"
ENVS = ["d", "n", "p"]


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


def test_ci_runs_the_e2e_chain_in_one_arm_job_with_no_secrets_and_publishes_nothing() -> (
    None
):
    caller = called(WORKFLOWS, "ci.yml")["e2e.yml"]
    workflow = load(WORKFLOWS / "e2e.yml")
    (job,) = workflow["jobs"].values()

    assert "secrets" not in caller
    assert "secrets." not in (WORKFLOWS / "e2e.yml").read_text()
    assert job["runs-on"] == "ubuntu-24.04-arm"
    assert steps_using(job, "upload-artifact") == []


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


def test_a_manual_ci_run_passes_an_empty_label_list_to_both_label_checks() -> None:
    jobs = load(WORKFLOWS / "ci.yml")["jobs"]

    for name in ("check-pre-release", "check-deploy-env-labels"):
        assert (
            jobs[name]["with"]["labels"]
            == "${{ !github.event.pull_request && '[]' || '' }}"
        )


@pytest.mark.parametrize("env", ENVS)
def test_ci_deploys_an_env_only_with_its_label_and_only_after_e2e_passes(
    env: str,
) -> None:
    job = load(WORKFLOWS / "ci.yml")["jobs"][f"deploy-{env}"]
    condition = job["if"]

    assert job["uses"] == "$/.github/workflows/deploy-env.yml"
    assert job["with"]["env"] == env
    assert {"e2e", "check-deploy-env-labels"} <= needs_of(job)
    assert "needs.check-deploy-env-labels.outputs.labels" in condition
    assert f"['deploy-{env}']" in condition
    for other in set(ENVS) - {env}:
        assert f"'deploy-{other}'" not in condition
    assert "github.event.pull_request.labels" not in condition
    # a status function in `if` would run the deploy after a failed or skipped e2e
    for status in ("always()", "failure()", "cancelled()"):
        assert status not in condition


@pytest.mark.parametrize("env", ENVS)
def test_a_pr_deploy_owns_the_lock_as_its_pr_and_never_releases_it(env: str) -> None:
    job = load(WORKFLOWS / "ci.yml")["jobs"][f"deploy-{env}"]

    # the owner shared-pr-unlock.yml releases when the PR closes or loses the label
    assert (
        job["with"]["lock_owner"]
        == "refs/pull/${{ github.event.pull_request.number }}/merge"
    )
    assert job["with"].get("release_lock", False) is False


def cd_deploy() -> dict[str, Any]:
    (job,) = [
        job
        for job in load(WORKFLOWS / "cd.yml")["jobs"].values()
        if job.get("uses") == "$/.github/workflows/deploy-env.yml"
    ]
    return job


def test_main_deploys_d_n_and_p_from_one_matrix_where_one_failure_stops_no_other() -> (
    None
):
    job = cd_deploy()

    assert job["strategy"]["matrix"] == {"env": ENVS}
    assert job["strategy"]["fail-fast"] is False
    assert job["with"]["env"] == "${{ matrix.env }}"


def test_main_deploys_only_from_main_on_the_logical_date_computed_once() -> None:
    jobs = load(WORKFLOWS / "cd.yml")["jobs"]
    job = cd_deploy()

    assert jobs["logical-date"]["uses"] == "$/.github/workflows/logical-date.yml"
    assert needs_of(job) == {"logical-date"}
    assert (
        job["with"]["logical_date"] == "${{ needs.logical-date.outputs.logical_date }}"
    )
    assert job["if"] == "${{ github.ref == 'refs/heads/main' }}"


def test_a_main_deploy_owns_the_lock_as_its_commit_and_releases_it() -> None:
    job = cd_deploy()

    assert job["with"]["lock_owner"] == "${{ github.sha }}"
    assert job["with"]["release_lock"] is True


def test_ci_computes_the_logical_date_once_as_yesterday_in_utc() -> None:
    jobs = load(WORKFLOWS / "ci.yml")["jobs"]
    (step,) = [
        step
        for step in load(WORKFLOWS / "logical-date.yml")["jobs"]["logical-date"][
            "steps"
        ]
        if "date" in step.get("run", "")
    ]

    assert jobs["logical-date"]["uses"] == "$/.github/workflows/logical-date.yml"
    assert "date -u -d yesterday +%F" in step["run"]
    for env in ENVS:
        assert "logical-date" in needs_of(jobs[f"deploy-{env}"])
        assert (
            jobs[f"deploy-{env}"]["with"]["logical_date"]
            == "${{ needs.logical-date.outputs.logical_date }}"
        )


def test_every_stage_runs_the_logical_date_it_was_given_and_never_reads_the_clock() -> (
    None
):
    workflow = load(WORKFLOWS / "deploy-env.yml")

    assert workflow["on"]["workflow_call"]["inputs"]["logical_date"]["required"] is True
    assert workflow["env"]["LOGICAL_DATE"] == "${{ inputs.logical_date }}"
    for stage, job in zip(Stage, stage_jobs(), strict=True):
        runs = [step.get("run", "") for step in job["steps"]]
        assert f'bake e2e {stage.value} --logical-date "$LOGICAL_DATE"' in runs
    for job in workflow["jobs"].values():
        for step in job.get("steps", []):
            assert not re.search(r"(?<![-\w])date(?![-\w])", step.get("run", ""))


def test_the_deploy_publishes_the_site_its_last_stage_built() -> None:
    publish = deploy_jobs()["publish"]
    *_, last = list(Stage)

    assert needs_of(publish) == {f"stage-{last.value}", "approve"}
    assert [s["with"]["name"] for s in steps_using(publish, "download-artifact")] == [
        "site-${{ inputs.env }}"
    ]
    assert any(
        step.get("run", "").startswith("bake publish-site") for step in publish["steps"]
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


def test_only_the_lock_unlock_and_publish_jobs_and_their_callers_write_contents() -> (
    None
):
    # a called workflow cannot exceed its caller's permissions, so callers grant them too
    assert contents_writers(WORKFLOWS) - MANAGED_WRITERS == {
        ("ci.yml", "deploy-d"),
        ("ci.yml", "deploy-n"),
        ("ci.yml", "deploy-p"),
        ("cd.yml", "deploy"),
        ("deploy-env.yml", "lock"),
        ("deploy-env.yml", "publish"),
        ("deploy-env.yml", "release-lock"),
        ("pr-unlock.yml", "unlock"),
    }


def zerv_pin() -> str:
    """The zerv release the managed ci.yml pins."""
    uses = load(WORKFLOWS / "ci.yml")["jobs"]["zerv-versioning"]["uses"]
    return uses.split("@")[1]


def test_the_lock_is_taken_before_the_first_stage_and_fails_at_once_when_held() -> None:
    jobs = deploy_jobs()
    lock = jobs["lock"]
    first, *_ = stage_jobs()

    assert lock["uses"] == f"{ZERV}shared-lock.yml@{zerv_pin()}"
    assert lock["with"]["key"] == "${{ inputs.env }}"
    assert lock["with"]["key_owner"] == "${{ inputs.lock_owner }}"
    assert lock["with"]["wait_for_lock_timeout_in_sec"] == 0
    assert needs_of(first) == {"lock"}


def test_only_a_main_deploy_releases_the_lock_whatever_happened_before() -> None:
    jobs = deploy_jobs()
    release = jobs["release-lock"]

    assert release["uses"] == f"{ZERV}shared-unlock.yml@{zerv_pin()}"
    assert needs_of(release) == {"publish"}
    assert release["if"] == "${{ always() && inputs.release_lock }}"
    assert release["with"]["key"] == "${{ inputs.env }}"
    assert release["with"]["key_owner"] == "${{ inputs.lock_owner }}"
    assert release["with"]["fail_if_owner_mismatch"] is False


def test_the_stage_and_publish_jobs_run_in_the_envs_github_environment() -> None:
    jobs = deploy_jobs()

    for name in [f"stage-{stage.value}" for stage in Stage] + ["publish"]:
        assert jobs[name]["environment"] == "${{ inputs.env }}", name


def test_only_a_pr_deploy_of_p_waits_for_one_approval_right_before_publishing() -> None:
    ci = load(WORKFLOWS / "ci.yml")["jobs"]
    jobs = deploy_jobs()
    approve, publish = jobs["approve"], jobs["publish"]
    *_, last = list(Stage)

    assert ci["deploy-p"]["with"]["require_approval"] is True
    for env in set(ENVS) - {"p"}:
        assert "require_approval" not in ci[f"deploy-{env}"]["with"]
    assert "require_approval" not in cd_deploy()["with"]
    assert approve["if"] == "${{ inputs.require_approval }}"
    assert approve["environment"] == "${{ inputs.env }}-approval"
    assert needs_of(approve) == {f"stage-{last.value}"}
    # publish still runs when approval is skipped, but never after a failed stage
    assert "needs.approve.result" in publish["if"]
    assert f"needs.stage-{last.value}.result == 'success'" in publish["if"]
    assert "always()" not in publish["if"]


def test_closing_a_pr_or_removing_its_label_releases_its_locks() -> None:
    workflow = load(WORKFLOWS / "pr-unlock.yml")
    (job,) = workflow["jobs"].values()

    assert workflow["on"] == {"pull_request": {"types": ["closed", "unlabeled"]}}
    assert job["uses"] == f"{ZERV}shared-pr-unlock.yml@{zerv_pin()}"
    assert job["with"]["environments"] == '["d", "n", "p"]'
    assert job["with"]["deploy_label_prefix"] == "deploy-"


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


def deploy_jobs() -> dict[str, dict[str, Any]]:
    return load(WORKFLOWS / "deploy-env.yml")["jobs"]


def stage_jobs() -> list[dict[str, Any]]:
    """The deploy's stage jobs, in the order `needs` chains them."""
    jobs = deploy_jobs()
    return [jobs[f"stage-{stage.value}"] for stage in Stage]


def steps_using(job: dict[str, Any], action: str) -> list[dict[str, Any]]:
    return [
        step
        for step in job["steps"]
        if step.get("uses", "").startswith(f"actions/{action}@")
    ]


def needs_of(job: dict[str, Any]) -> set[str]:
    needs = job.get("needs", [])
    return {needs} if isinstance(needs, str) else set(needs)


def test_each_stage_is_one_arm_job_that_hands_its_volumes_to_the_next() -> None:
    jobs = stage_jobs()
    names = [f"stage-{stage.value}" for stage in Stage]

    for index, (stage, job) in enumerate(zip(Stage, jobs, strict=True)):
        assert job["runs-on"] == "ubuntu-24.04-arm"
        runs = "\n".join(step.get("run", "") for step in job["steps"])
        assert f"bake e2e {stage.value} " in runs
        assert "bake handoff save --to" in runs
        downloads = [s["with"]["name"] for s in steps_using(job, "download-artifact")]
        if index == 0:
            assert downloads == []
            assert "bake handoff load" not in runs
        else:
            assert names[index - 1] in needs_of(job)
            assert downloads == [
                f"state-${{{{ inputs.env }}}}-{list(Stage)[index - 1].value}"
            ]
            assert "bake handoff load --from" in runs


def test_the_handoff_artifacts_live_a_day_and_the_final_state_a_week() -> None:
    uploads = {
        step["with"]["name"]: step["with"]
        for job in stage_jobs()
        for step in steps_using(job, "upload-artifact")
    }
    *handed, _last = list(Stage)

    for stage in handed:
        assert (
            uploads[f"state-${{{{ inputs.env }}}}-{stage.value}"]["retention-days"] == 1
        )
    assert uploads["state-${{ inputs.env }}-final"]["retention-days"] == 7
    for upload in uploads.values():
        # a rerun of a failed stage replaces the artifact its first attempt wrote
        assert upload["overwrite"] is True
        assert upload["if-no-files-found"] == "error"
