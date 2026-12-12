"""GitHub's REST API and releases through the `gh` CLI."""

import json
import subprocess
from typing import Any


class Gh:
    """GitHub through the `gh` CLI, so it uses the developer's `gh` login (or `GH_TOKEN` in CI)."""

    def run(self, *args: str) -> str:
        """Run `gh <args>` and return its output; a missing release raises GhNotFoundError."""
        result = subprocess.run(
            ["gh", *args], capture_output=True, text=True, check=False
        )
        if result.returncode != 0 and "release not found" in result.stderr:
            raise GhNotFoundError(" ".join(args))
        if result.returncode != 0:
            raise GhError(f"gh {' '.join(args)}: {result.stderr.strip()}")
        return result.stdout

    def api(
        self, method: str, path: str, body: Any = None, paginate: bool = False
    ) -> Any:
        args = ["gh", "api", "-X", method, path]
        if paginate:
            args += ["--paginate", "--slurp"]
        if body is not None:
            args += ["--input", "-"]
        result = subprocess.run(
            args,
            input=None if body is None else json.dumps(body),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 and "(HTTP 404)" in result.stderr:
            raise GhNotFoundError(path)
        if result.returncode != 0:
            raise GhError(f"gh api -X {method} {path}: {result.stderr.strip()}")
        return json.loads(result.stdout) if result.stdout.strip() else None

    def get_all(self, path: str) -> list[Any]:
        return [item for page in self.api("GET", path, paginate=True) for item in page]

    def get_or_none(self, path: str) -> Any:
        try:
            return self.api("GET", path)
        except GhNotFoundError:
            return None


class GhError(RuntimeError):
    pass


class GhNotFoundError(GhError):
    pass
