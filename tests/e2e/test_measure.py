"""`bake measure` on a real stage profile, held to a deliberately low budget."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from undercurrents.platform.core.terraform import CORE_DIR

REPO = Path(__file__).parents[2]
PROJECT = "e2e-measure-test"
CORE_SERVICES = {"store", "postgres", "polaris"}


def test_a_stage_over_a_deliberately_low_budget_fails_after_writing_its_measurement(
    tmp_path: Path,
) -> None:
    env = {**os.environ, "ENV": "d", "COMPOSE_PROJECT_NAME": PROJECT}
    try:
        result = subprocess.run(
            ["bake", "measure", "--stage", "ai", "--budget-gb", "0.1"]
            + ["--output-dir", str(tmp_path)],
            cwd=REPO,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        shutil.rmtree(CORE_DIR / ".terraform" / PROJECT, ignore_errors=True)

    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "over the 0.10 GB budget" in output
    measurement = json.loads((tmp_path / "ai.json").read_text())
    assert measurement["over_budget"] is True
    assert measurement["total_peak_bytes"] > measurement["budget_bytes"]
    assert set(measurement["containers"]) >= CORE_SERVICES | {
        "redis",
        "feast",
        "ollama",
    }
    left = subprocess.run(
        [
            "docker",
            "ps",
            "-a",
            "-q",
            "--filter",
            f"label=com.docker.compose.project={PROJECT}",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert left.stdout == ""
