import os
import subprocess
from pathlib import Path

from bake import strip_ansi

REPO = Path(__file__).parents[1]


def run_bake(
    *args: str, env: dict[str, str] | None = None, unset: tuple[str, ...] = ()
) -> tuple[int, str]:
    """Run root `bake` as a developer would, outside this test's venv and Compose project; return its exit code and output, without colours."""
    dropped = {"VIRTUAL_ENV", "COMPOSE_PROJECT_NAME", *unset}
    result = subprocess.run(
        ["bake", *args],
        cwd=REPO,
        env={k: v for k, v in os.environ.items() if k not in dropped} | (env or {}),
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, strip_ansi(result.stdout + result.stderr)
