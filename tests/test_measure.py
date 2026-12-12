"""The measurement seam: sampling a running stage and aggregating the samples, with fake probes instead of Docker."""

import json
import stat
import threading
from pathlib import Path

import pytest

from undercurrents.platform.core.measure import (
    DockerProbe,
    Measurement,
    OverBudget,
    measure,
    report,
)

MB = 1_000_000


class FakeProbe:
    """Plays back memory snapshots, one per sample, then reports nothing running."""

    def __init__(
        self, snapshots: list[dict[str, int]], images: dict[str, int] | None = None
    ) -> None:
        self.snapshots = list(snapshots)
        self.images = images or {}
        self.played = threading.Event()

    def memory(self) -> dict[str, int]:
        if self.snapshots:
            return self.snapshots.pop(0)
        self.played.set()
        return {}

    def image_sizes(self) -> dict[str, int]:
        return self.images


def test_total_peak_is_the_largest_sum_at_one_instant_not_the_sum_of_peaks() -> None:
    probe = FakeProbe(
        [
            {"kafka": 100 * MB, "flink": 500 * MB},
            {"kafka": 400 * MB, "flink": 300 * MB},
            {"kafka": 200 * MB},
        ]
    )

    result = measure(
        "streaming",
        lambda: probe.played.wait(5),
        probe,
        budget_bytes=8000 * MB,
        interval=0,
    )

    assert result.containers == {"flink": 500 * MB, "kafka": 400 * MB}
    assert result.total_peak_bytes == 700 * MB


class FakeStage:
    """A stage that uses 100 MB per container once started and 900 MB more while its workload runs."""

    def __init__(self) -> None:
        self.up = False
        self.busy = False
        self.sampled_busy = threading.Event()

    def start(self) -> None:
        self.up = True

    def workload(self) -> None:
        self.busy = True
        self.sampled_busy.wait(5)
        self.busy = False

    def memory(self) -> dict[str, int]:
        if not self.up:
            return {}
        if self.busy:
            self.sampled_busy.set()
        return {"trino": 100 * MB, "spark": (1000 if self.busy else 100) * MB}

    def image_sizes(self) -> dict[str, int]:
        return {}


def test_the_stage_is_sampled_idle_before_its_workload_and_both_peaks_are_reported() -> (
    None
):
    stage = FakeStage()

    result = measure(
        "batch",
        stage.workload,
        stage,
        budget_bytes=8000 * MB,
        start=stage.start,
        idle_seconds=0.05,
        interval=0.01,
    )

    assert result.idle_peak_bytes == 200 * MB
    assert result.workload_peak_bytes == 1100 * MB
    assert result.total_peak_bytes == 1100 * MB


def measurement(budget_bytes: int) -> Measurement:
    return Measurement(
        stage="batch",
        budget_bytes=budget_bytes,
        containers={"trino": 1500 * MB, "spark": 1200 * MB},
        total_peak_bytes=2500 * MB,
        idle_peak_bytes=900 * MB,
        workload_peak_bytes=2500 * MB,
        images={"trinodb/trino:484": 1800 * MB},
        duration_seconds=42.0,
        samples=21,
    )


def test_report_writes_the_stage_json_and_appends_a_table_to_the_job_summary(
    tmp_path: Path,
) -> None:
    summary = tmp_path / "summary.md"
    summary.write_text("earlier step\n")

    path = report(measurement(8000 * MB), tmp_path / "measurements", summary)

    assert path == tmp_path / "measurements" / "batch.json"
    assert json.loads(path.read_text()) == {
        "stage": "batch",
        "budget_bytes": 8000 * MB,
        "total_peak_bytes": 2500 * MB,
        "idle_peak_bytes": 900 * MB,
        "workload_peak_bytes": 2500 * MB,
        "over_budget": False,
        "containers": {"trino": 1500 * MB, "spark": 1200 * MB},
        "image_disk_bytes": 1800 * MB,
        "images": {"trinodb/trino:484": 1800 * MB},
        "duration_seconds": 42.0,
        "samples": 21,
    }
    assert summary.read_text() == (
        "earlier step\n"
        "### Stage batch: 2.50 GB of the 8.00 GB budget\n"
        "\n"
        "| Container | Peak memory (MB) |\n"
        "| --- | ---: |\n"
        "| trino | 1500 |\n"
        "| spark | 1200 |\n"
        "| **Total peak** | **2500** |\n"
        "\n"
        "Idle peak 900 MB, workload peak 2500 MB.\n"
        "\n"
        "Image disk 1.80 GB, 42.0 s, 21 samples.\n"
        "\n"
    )


def test_a_stage_over_its_budget_fails_after_its_measurement_is_written(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        OverBudget, match="batch peaked at 2.50 GB, over the 1.00 GB budget"
    ):
        report(measurement(1000 * MB), tmp_path, step_summary=None)

    assert json.loads((tmp_path / "batch.json").read_text())["over_budget"] is True


def fake_docker(tmp_path: Path, script: str) -> str:
    path = tmp_path / "docker"
    path.write_text("#!/bin/sh\n" + script)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


def test_docker_probe_reads_each_compose_service_s_memory_from_docker_stats(
    tmp_path: Path,
) -> None:
    docker = fake_docker(
        tmp_path,
        """case "$1" in
ps) printf 'aaa\\tpolaris\\nbbb\\tspark\\nccc\\tspark\\n' ;;
stats) printf 'aaa\\t1.5GiB / 7.6GiB\\nbbb\\t512MiB / 7.6GiB\\nccc\\t100kB / 7.6GiB\\n' ;;
esac
""",
    )

    probe = DockerProbe("e2e-measure", images=[], executable=docker)

    assert probe.memory() == {
        "polaris": 1_610_612_736,
        "spark": 536_870_912 + 100_000,
    }


def test_docker_probe_retries_when_a_container_exits_between_listing_and_stats(
    tmp_path: Path,
) -> None:
    calls = tmp_path / "stats-calls"
    docker = fake_docker(
        tmp_path,
        f"""case "$1" in
ps) printf 'aaa\\tpolaris\\n' ;;
stats)
    echo x >> {calls}
    if [ "$(wc -l < {calls})" -eq 1 ]; then echo 'No such container: bbb' >&2; exit 1; fi
    printf 'aaa\\t2GiB / 7.6GiB\\n' ;;
esac
""",
    )

    probe = DockerProbe("e2e-measure", images=[], executable=docker)

    assert probe.memory() == {"polaris": 2 * 1024**3}


def test_docker_probe_sizes_the_images_present_and_skips_the_rest(
    tmp_path: Path,
) -> None:
    docker = fake_docker(
        tmp_path,
        """if [ "$4" = "trino:484" ]; then echo 2580000000; else echo 'No such image' >&2; exit 1; fi
""",
    )

    probe = DockerProbe(
        "e2e-measure", images=["trino:484", "missing:1"], executable=docker
    )

    assert probe.image_sizes() == {"trino:484": 2_580_000_000}
