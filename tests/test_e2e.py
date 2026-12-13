"""`bake e2e`: the stage list, and starting and stopping the core only when it started it."""

import os
import subprocess
from pathlib import Path

import pytest
from bake import strip_ansi

from bakefile import Stage, core_started_if_down, stages_to_run

REPO = Path(__file__).parents[1]


def bake_e2e(*args: str) -> tuple[int, str]:
    """Run `bake e2e` and return its exit code and its error output, without colours."""
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    result = subprocess.run(
        ["bake", "e2e", *args],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, strip_ansi(result.stderr)


def test_without_a_stage_every_stage_runs_in_number_order() -> None:
    assert [stage.value for stage in stages_to_run(None)] == ["2-batch", "5-site"]


def test_a_named_stage_runs_alone() -> None:
    assert stages_to_run(Stage("5-site")) == [Stage("5-site")]


def test_an_unknown_stage_fails_with_the_list_of_stage_names() -> None:
    code, errors = bake_e2e("9-nope", "--logical-date", "2026-01-01")
    assert code != 0
    assert "9-nope" in errors
    assert all(stage.value in errors for stage in Stage)


def test_without_a_logical_date_it_fails() -> None:
    code, errors = bake_e2e("2-batch")
    assert code != 0
    assert "--logical-date" in errors


def test_a_core_already_running_is_neither_started_nor_stopped() -> None:
    calls: list[str] = []
    with core_started_if_down(
        running=True, up=lambda: calls.append("up"), down=lambda: calls.append("down")
    ):
        calls.append("stage")
    assert calls == ["stage"]


def test_a_core_that_was_down_is_started_and_stopped_again() -> None:
    calls: list[str] = []
    with core_started_if_down(
        running=False, up=lambda: calls.append("up"), down=lambda: calls.append("down")
    ):
        calls.append("stage")
    assert calls == ["up", "stage", "down"]


def test_a_failed_stage_still_stops_the_core_it_started() -> None:
    calls: list[str] = []
    with (
        pytest.raises(RuntimeError),
        core_started_if_down(
            running=False,
            up=lambda: calls.append("up"),
            down=lambda: calls.append("down"),
        ),
    ):
        raise RuntimeError("stage failed")
    assert calls == ["up", "down"]
