import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from bake.cli.bake.main import main as bake_main
from bake.ui.logger import strip_ansi

RunBake = Callable[..., tuple[int, str]]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """The folder holding the bakefile under test; `bake` runs from it."""
    path = tmp_path / "project"
    path.mkdir()
    return path


@pytest.fixture
def run_bakefile(
    project: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> RunBake:
    """Run `bake` in-process on a bakefile with the given source."""

    def run(source: str, *args: str) -> tuple[int, str]:
        (project / "bakefile.py").write_text(source)
        monkeypatch.setattr(sys, "argv", ["bake", "-C", str(project), *args])
        capfd.readouterr()
        with pytest.raises(SystemExit) as exit_info:
            bake_main()
        captured = capfd.readouterr()
        code = exit_info.value.code
        return (code if isinstance(code, int) else 1), strip_ansi(
            captured.out + captured.err
        )

    return run
