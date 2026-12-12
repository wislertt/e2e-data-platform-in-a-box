"""Stage measurement: sample a stage's container memory idle and while its workload runs, and hold the stage to the runner budget."""

import json
import re
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

GB = 1_000_000_000
MB = 1_000_000
UNITS = {
    "B": 1,
    "kB": 1000,
    "KB": 1000,
    "MB": MB,
    "GB": GB,
    "KiB": 1024,
    "MiB": 1024**2,
    "GiB": 1024**3,
    "TiB": 1024**4,
}
SIZE = re.compile(r"([0-9.]+)\s*([A-Za-z]+)")
# a container that exits between `docker ps` and `docker stats` fails the whole stats call
STATS_ATTEMPTS = 3

Phase = Literal["startup", "idle", "workload"]


class Probe(Protocol):
    def memory(self) -> dict[str, int]:
        """Memory in bytes of each running container, by container name."""
        ...

    def image_sizes(self) -> dict[str, int]:
        """Disk in bytes of each image the stage uses, by image ref."""
        ...


@dataclass(frozen=True)
class Measurement:
    stage: str
    budget_bytes: int
    containers: dict[str, int]
    total_peak_bytes: int
    idle_peak_bytes: int
    workload_peak_bytes: int
    images: dict[str, int]
    duration_seconds: float
    samples: int

    @property
    def over_budget(self) -> bool:
        return self.total_peak_bytes > self.budget_bytes

    @property
    def image_disk_bytes(self) -> int:
        return sum(self.images.values())

    def to_json(self) -> str:
        return json.dumps(
            {
                "stage": self.stage,
                "budget_bytes": self.budget_bytes,
                "total_peak_bytes": self.total_peak_bytes,
                "idle_peak_bytes": self.idle_peak_bytes,
                "workload_peak_bytes": self.workload_peak_bytes,
                "over_budget": self.over_budget,
                "containers": self.containers,
                "image_disk_bytes": self.image_disk_bytes,
                "images": self.images,
                "duration_seconds": self.duration_seconds,
                "samples": self.samples,
            },
            indent=2,
        )

    def summary_table(self) -> str:
        rows = "".join(
            f"| {name} | {used // MB} |\n" for name, used in self.containers.items()
        )
        return (
            f"### Stage {self.stage}: {self.total_peak_bytes / GB:.2f} GB"
            f" of the {self.budget_bytes / GB:.2f} GB budget\n\n"
            "| Container | Peak memory (MB) |\n"
            "| --- | ---: |\n"
            f"{rows}"
            f"| **Total peak** | **{self.total_peak_bytes // MB}** |\n\n"
            f"Idle peak {self.idle_peak_bytes // MB} MB,"
            f" workload peak {self.workload_peak_bytes // MB} MB.\n\n"
            f"Image disk {self.image_disk_bytes / GB:.2f} GB,"
            f" {self.duration_seconds} s, {self.samples} samples.\n\n"
        )


class OverBudget(RuntimeError):
    pass


@dataclass(frozen=True)
class DockerProbe:
    """Reads a Compose project's containers from `docker stats`, by Compose service, and its images' sizes."""

    project: str
    images: list[str] = field(default_factory=list)
    executable: str = "docker"

    def memory(self) -> dict[str, int]:
        for _ in range(STATS_ATTEMPTS):
            services = dict(
                line.split("\t")
                for line in self._docker(
                    "ps",
                    "--filter",
                    f"label=com.docker.compose.project={self.project}",
                    "--format",
                    '{{.ID}}\t{{.Label "com.docker.compose.service"}}',
                ).stdout.splitlines()
                if line.strip()
            )
            if not services:
                return {}
            stats = self._docker(
                "stats",
                "--no-stream",
                "--format",
                "{{.ID}}\t{{.MemUsage}}",
                *services,
                check=False,
            )
            if stats.returncode == 0:
                memory: dict[str, int] = {}
                for line in stats.stdout.splitlines():
                    if not line.strip():
                        continue
                    container, usage = line.split("\t")
                    service = services.get(container, container)
                    memory[service] = memory.get(service, 0) + _bytes(
                        usage.split("/")[0]
                    )
                return memory
        return {}

    def image_sizes(self) -> dict[str, int]:
        sizes = {}
        for image in self.images:
            result = self._docker(
                "image", "inspect", "--format={{.Size}}", image, check=False
            )
            if result.returncode == 0:
                sizes[image] = int(result.stdout.strip())
        return sizes

    def _docker(
        self, *args: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [self.executable, *args], capture_output=True, text=True, check=check
        )


def _bytes(size: str) -> int:
    match = SIZE.fullmatch(size.strip())
    if match is None:
        raise ValueError(f"unknown size {size!r}")
    return round(float(match.group(1)) * UNITS[match.group(2)])


def measure(
    stage: str,
    workload: Callable[[], object],
    probe: Probe,
    *,
    budget_bytes: int,
    start: Callable[[], object] = lambda: None,
    idle_seconds: float = 0.0,
    interval: float = 1.0,
    clock: Callable[[], float] = time.monotonic,
) -> Measurement:
    """Start the stage, sample it idle for `idle_seconds`, then run the workload; the probe is sampled every `interval` seconds throughout."""
    snapshots: list[tuple[Phase, dict[str, int]]] = []
    phase: list[Phase] = ["startup"]
    done = threading.Event()

    def sample() -> None:
        while True:
            snapshots.append((phase[0], probe.memory()))
            if done.wait(interval):
                return

    sampler = threading.Thread(target=sample, daemon=True)
    begin = clock()
    sampler.start()
    try:
        start()
        phase[0] = "idle"
        snapshots.append(("idle", probe.memory()))
        time.sleep(idle_seconds)
        phase[0] = "workload"
        workload()
    finally:
        done.set()
        sampler.join()
    duration = clock() - begin
    snapshots.append(("workload", probe.memory()))

    containers: dict[str, int] = {}
    for _, snapshot in snapshots:
        for name, used in snapshot.items():
            containers[name] = max(containers.get(name, 0), used)

    def peak(*phases: Phase) -> int:
        return max(sum(s.values()) for p, s in snapshots if p in phases)

    return Measurement(
        stage=stage,
        budget_bytes=budget_bytes,
        containers=dict(sorted(containers.items(), key=lambda c: (-c[1], c[0]))),
        total_peak_bytes=peak("startup", "idle", "workload"),
        idle_peak_bytes=peak("idle"),
        workload_peak_bytes=peak("workload"),
        images=probe.image_sizes(),
        duration_seconds=round(duration, 1),
        samples=len(snapshots),
    )


def report(
    measurement: Measurement, output_dir: Path, step_summary: Path | None
) -> Path:
    """Write `<stage>.json` and append the table to the job summary; then fail if the stage is over its budget."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{measurement.stage}.json"
    path.write_text(measurement.to_json() + "\n")
    if step_summary is not None:
        with step_summary.open("a") as summary:
            summary.write(measurement.summary_table())
    if measurement.over_budget:
        raise OverBudget(
            f"stage {measurement.stage} peaked at {measurement.total_peak_bytes / GB:.2f} GB,"
            f" over the {measurement.budget_bytes / GB:.2f} GB budget; it needs a split"
        )
    return path
