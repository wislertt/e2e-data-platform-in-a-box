"""The backup object store runs only in the compat workflow: weekly and on PRs touching the platform, never in a deploy."""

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


def test_compat_runs_the_conformance_suite_and_the_stub_chain_on_seaweedfs() -> None:
    workflow = load(COMPAT)
    runs = "\n".join(step.get("run", "") for step in steps(workflow))

    assert workflow["env"]["OBJECT_STORE"] == "seaweedfs"
    assert "bake conformance" in runs
    assert "pytest tests/e2e" in runs


def test_compat_produces_nothing_to_keep() -> None:
    uses = [step.get("uses", "") for step in steps(load(COMPAT))]

    assert not any("upload-artifact" in u for u in uses)
    assert "publish-site" not in COMPAT.read_text()


def test_no_other_workflow_picks_the_object_store() -> None:
    others = [p.name for p in WORKFLOWS.glob("*.yml") if p != COMPAT]

    assert [
        name for name in others if "OBJECT_STORE" in (WORKFLOWS / name).read_text()
    ] == []
