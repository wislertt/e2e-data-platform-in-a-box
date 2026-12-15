import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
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


def loaded_bakebook(
    monkeypatch: pytest.MonkeyPatch, path: Path, env: str | None
) -> Any:
    """The `bakebook` a bakefile at `path` gives with `ENV` set to `env`, or unset."""
    if env is None:
        monkeypatch.delenv("ENV", raising=False)
    else:
        monkeypatch.setenv("ENV", env)
    spec = importlib.util.spec_from_file_location(
        f"bakefile_{path.parent.name}_{env}", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # pydantic looks its generic models' module up in sys.modules
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module.bakebook
