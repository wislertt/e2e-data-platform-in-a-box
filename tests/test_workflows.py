"""Workflow rules: only ci and cd start work, where the backup object store runs, and that no deploy is cancelled."""

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).parents[1] / ".github" / "workflows"
COMPAT = WORKFLOWS / "compat.yml"


def load(path: Path) -> dict[str, Any]:
    # YAML 1.1 reads the `on:` key as True
    workflow = yaml.safe_load(path.read_text())
    workflow["on"] = workflow.pop(True, workflow.get("on"))
    return workflow


def steps(workflow: dict[str, Any]) -> list[dict[str, Any]]:
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


# the only workflows with their own trigger; every other one is called by ci.yml or cd.yml
ENTRY_WORKFLOWS = {
    "ci.yml",
    "cd.yml",
    "pr-unlock.yml",
    "semantic-pull-request.yml",
    "security.yml",
}


def called(caller: str) -> dict[str, dict[str, Any]]:
    return {
        job["uses"].removeprefix("$/.github/workflows/"): job
        for job in load(WORKFLOWS / caller)["jobs"].values()
        if job.get("uses", "").startswith("$/")
    }


def test_only_the_entry_workflows_have_their_own_trigger() -> None:
    for path in WORKFLOWS.glob("*.yml"):
        if path.name not in ENTRY_WORKFLOWS:
            assert set(load(path)["on"]) == {"workflow_call"}, path.name


def test_every_called_workflow_runs_from_ci_or_cd() -> None:
    callers = called("ci.yml").keys() | called("cd.yml").keys()

    for path in WORKFLOWS.glob("*.yml"):
        if path.name not in ENTRY_WORKFLOWS:
            assert path.name in callers, path.name


def test_compat_runs_on_every_pr_and_main_run_after_the_mirror() -> None:
    for caller in ("ci.yml", "cd.yml"):
        assert called(caller)["compat.yml"]["needs"] == "mirror-images"


def test_deploys_wait_for_the_mirror() -> None:
    assert "mirror-images" in called("ci.yml")["deploy-env.yml"]["needs"]
    assert called("cd.yml")["deploy-env.yml"]["needs"] == "mirror-images"


def runs(job: dict[str, Any]) -> str:
    return "\n".join(step.get("run", "") for step in job.get("steps", []))


def test_compat_runs_the_conformance_suite_and_the_stub_chain_on_seaweedfs() -> None:
    seaweedfs = load(COMPAT)["jobs"]["seaweedfs"]

    assert seaweedfs["env"]["OBJECT_STORE"] == "seaweedfs"
    assert "bake conformance" in runs(seaweedfs)
    assert "pytest tests/e2e/test_staged_run.py tests/e2e/test_batch_stage.py" in runs(
        seaweedfs
    )


def test_compat_runs_only_the_conformance_suite_on_rustfs() -> None:
    workflow = load(COMPAT)
    rustfs = workflow["jobs"]["rustfs"]

    assert "OBJECT_STORE" not in {**workflow.get("env", {}), **rustfs.get("env", {})}
    assert "bake conformance" in runs(rustfs)
    assert "tests/e2e" not in runs(rustfs)


def test_compat_produces_nothing_to_keep() -> None:
    uses = [step.get("uses", "") for step in steps(load(COMPAT))]

    assert not any("upload-artifact" in u for u in uses)
    assert "publish-site" not in COMPAT.read_text()


def test_only_the_compat_seaweedfs_job_picks_the_object_store() -> None:
    others = [p.name for p in WORKFLOWS.glob("*.yml") if p != COMPAT]
    compat = load(COMPAT)
    compat_jobs = [
        name for name, job in compat["jobs"].items() if "OBJECT_STORE" in str(job)
    ]

    assert [
        name for name in others if "OBJECT_STORE" in (WORKFLOWS / name).read_text()
    ] == []
    assert "OBJECT_STORE" not in compat.get("env", {})
    assert compat_jobs == ["seaweedfs"]


def test_a_deploy_is_never_cancelled_mid_run() -> None:
    for caller in ("ci.yml", "cd.yml"):
        workflow = load(WORKFLOWS / caller)

        assert workflow["concurrency"]["cancel-in-progress"] is False
        for job in workflow["jobs"].values():
            assert "concurrency" not in job


def test_ci_deploys_each_env_with_a_label_and_cd_deploys_all() -> None:
    ci = called("ci.yml")["deploy-env.yml"]
    cd = called("cd.yml")["deploy-env.yml"]

    assert [e["env"] for e in ci["strategy"]["matrix"]["include"]] == ["d", "n", "p"]
    assert ci["with"]["unlock_after_deploy"] is False
    assert cd["strategy"]["matrix"]["env"] == ["d", "n", "p"]
    assert "enabled" not in cd["with"]
    assert cd["with"]["unlock_after_deploy"] is True


def test_the_weekly_jobs_skip_a_push_to_main() -> None:
    (schedule,) = load(WORKFLOWS / "cd.yml")["on"]["schedule"]
    _minute, _hour, day_of_month, month, day_of_week = schedule["cron"].split()
    jobs = called("cd.yml")

    assert (day_of_month, month) == ("*", "*")
    assert day_of_week.isdigit()
    for name in ("measure-stages.yml", "dependency-health.yml"):
        assert jobs[name]["if"] == "${{ github.event_name != 'push' }}"
    assert jobs["deploy-env.yml"]["if"] == "${{ github.event_name != 'schedule' }}"
