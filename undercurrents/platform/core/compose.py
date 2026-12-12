import os
import subprocess
from collections.abc import Sequence
from pathlib import Path


class Compose:
    """`docker compose` for one project, with a fixed set of files, env file and variables."""

    def __init__(
        self,
        project: str,
        files: Sequence[Path],
        env_file: Path,
        env: dict[str, str],
        project_directory: Path | None = None,
    ) -> None:
        self.project = project
        self.project_directory = project_directory
        self.files = list(files)
        self.env_file = env_file
        self.env = env

    def run(
        self,
        *args: str,
        capture: bool = False,
        input: str | None = None,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        cmd = [
            "docker",
            "compose",
            "-p",
            self.project,
            "--env-file",
            str(self.env_file),
        ]
        if self.project_directory is not None:
            cmd += ["--project-directory", str(self.project_directory)]
        for file in self.files:
            cmd += ["-f", str(file)]
        result = subprocess.run(
            [*cmd, *args],
            env={**os.environ, **self.env},
            check=False,
            capture_output=capture,
            text=True,
            input=input,
        )
        if check and result.returncode:
            raise ComposeError(
                args, result.returncode, (result.stdout or "") + (result.stderr or "")
            )
        return result

    def host_address(self, service: str, port: int) -> str:
        """`host:port` where a service's published port is reachable from this machine."""
        return self.run("port", service, str(port), capture=True).stdout.strip()


class ComposeError(RuntimeError):
    def __init__(self, args: Sequence[str], code: int, output: str) -> None:
        super().__init__(f"docker compose {' '.join(args)} exited {code}\n{output}")
