"""Workflow rules: where the backup object store runs, which runs may be cancelled, and what triggers measurement."""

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


def test_compat_runs_weekly_and_on_prs_touching_the_platform() -> None:
    triggers = load(COMPAT)["on"]

    (schedule,) = triggers["schedule"]
    _minute, _hour, day_of_month, month, day_of_week = schedule["cron"].split()
    assert (day_of_month, month) == ("*", "*")
    assert day_of_week.isdigit()
    assert "undercurrents/platform/**" in triggers["pull_request"]["paths"]
    assert "push" not in triggers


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
    ci = load(WORKFLOWS / "ci.yml")
    deploys = {
        name: job
        for name, job in ci["jobs"].items()
        if job.get("uses", "").endswith("deploy-env.yml")
    }

    assert "concurrency" not in ci
    assert sorted(deploys) == ["deploy-d", "deploy-n", "deploy-p"]
    for name, job in deploys.items():
        assert job["concurrency"]["cancel-in-progress"] is False
        assert job["concurrency"]["group"].startswith(f"{name}-")


def test_the_ci_checks_are_cancelled_by_a_newer_run() -> None:
    jobs = load(WORKFLOWS / "ci.yml")["jobs"]

    for name in ("test", "lint"):
        assert jobs[name]["concurrency"]["cancel-in-progress"] is True


def test_stage_measurement_runs_weekly_and_on_dispatch_only() -> None:
    triggers = load(WORKFLOWS / "measure-stages.yml")["on"]

    assert set(triggers) == {"schedule", "workflow_dispatch"}
