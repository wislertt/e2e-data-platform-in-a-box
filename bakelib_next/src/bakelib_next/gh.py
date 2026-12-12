"""GitHub's REST API through the `gh` CLI."""

import json
import subprocess
from typing import Any


class Gh:
    """GitHub's REST API through the `gh` CLI, so it uses the developer's `gh` login."""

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
