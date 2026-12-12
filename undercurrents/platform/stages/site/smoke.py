"""Stage 5 workload for `bake measure`: the real site build, beside Prometheus and Grafana answering their APIs."""

from undercurrents.platform.core.platform_core import Platform
from undercurrents.platform.stages.site import stage

PROFILE = ("--profile", "site")
SERVICES = ("prometheus", "grafana")


def run(platform: Platform) -> None:
    compose = platform.compose
    compose.run(*PROFILE, "up", "--detach", "--wait", *SERVICES)
    try:
        stage.run(platform)
        compose.run(
            "exec",
            "-T",
            "prometheus",
            "wget",
            "-q",
            "-O",
            "-",
            "http://localhost:9090/api/v1/query?query=up",
        )
        compose.run(
            "exec",
            "-T",
            "grafana",
            "wget",
            "-q",
            "-O",
            "-",
            "http://localhost:3000/api/health",
        )
    finally:
        compose.run(*PROFILE, "rm", "--stop", "--force", "--volumes", *SERVICES)
