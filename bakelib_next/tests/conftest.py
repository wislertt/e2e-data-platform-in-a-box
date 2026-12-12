import json
import os
import stat
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from bake.cli.bake.main import main as bake_main
from bake.ui.logger import strip_ansi

FAKE_GH = Path(__file__).parent / "fake_gh.py"


class FakeGitHub:
    """One repo's settings, releases and other repos' metadata as the fake `gh` serves them, plus every write it received."""

    def __init__(self, path: Path, repo: str) -> None:
        self.path = path
        self.write(
            {
                "repo": repo,
                "labels": [],
                "rulesets": [],
                "pages": None,
                "environments": [],
                "users": [],
                "repos": {},
                "releases": {},
                "writes": [],
            }
        )

    def read(self) -> dict[str, Any]:
        return json.loads(self.path.read_text())

    def write(self, state: dict[str, Any]) -> None:
        self.path.write_text(json.dumps(state))

    def update(self, **values: Any) -> None:
        self.write(self.read() | values)

    def add_repo(self, name: str, *, archived: bool = False) -> None:
        repos = self["repos"] | {name: {"full_name": name, "archived": archived}}
        self.update(repos=repos)

    def __getitem__(self, key: str) -> Any:
        return self.read()[key]


@pytest.fixture
def github(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f'#!/bin/sh\nexec {sys.executable} -I {FAKE_GH} "$@"\n')
    gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_GH_STATE", str(tmp_path / "github.json"))
    return FakeGitHub(tmp_path / "github.json", repo="owner/repo")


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


@pytest.fixture
def run_bake(run_bakefile: RunBake) -> RunBake:
    """Run `bake` in-process on a bakefile whose bakebook declares `settings`, a Python expression."""

    def run(settings: str, *args: str) -> tuple[int, str]:
        return run_bakefile(
            "from bake import Bakebook\n"
            "from bakelib_next.github_settings import *\n\n\n"
            "class SettingsBakebook(GitHubSettingsSpace, Bakebook):\n"
            "    def _get_github_settings(self) -> GitHubSettings:\n"
            f"        return {settings}\n\n\n"
            "bakebook = SettingsBakebook()\n",
            *args,
        )

    return run
