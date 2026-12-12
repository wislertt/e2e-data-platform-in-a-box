import json
import os
import subprocess
from enum import IntEnum
from pathlib import Path

from undercurrents.platform.core.config import PLATFORM_DIR

CORE_DIR = PLATFORM_DIR / "terraform" / "core"


class DetailedPlanExit(IntEnum):
    """Exit codes of `terraform plan -detailed-exitcode` that are not errors."""

    NO_CHANGES = 0
    HAS_CHANGES = 2


class Terraform:
    """One Terraform project whose state lives in the object store."""

    def __init__(
        self, project_dir: Path, env: dict[str, str], data_dir: Path | None = None
    ) -> None:
        self.project_dir = project_dir
        self.data_dir = data_dir or project_dir / ".terraform"
        self.env = {**os.environ, **env, "TF_DATA_DIR": str(self.data_dir)}

    def init(self, backend_hcl: str) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        backend_file = self.data_dir / "backend.hcl"
        backend_file.write_text(backend_hcl)
        self._run(
            "init", "-input=false", "-reconfigure", f"-backend-config={backend_file}"
        )

    def apply_if_changed(self, variables: dict[str, object], *extra: str) -> bool:
        """Plan, apply only when the plan has changes; return whether it applied."""
        var_file = self._write_var_file(variables)
        plan = self._run(
            "plan",
            "-input=false",
            "-detailed-exitcode",
            f"-var-file={var_file}",
            f"-out={self.data_dir / 'tfplan'}",
            *extra,
            ok=tuple(DetailedPlanExit),
        )
        if plan == DetailedPlanExit.NO_CHANGES:
            return False
        self._run("apply", "-input=false", *extra, str(self.data_dir / "tfplan"))
        return True

    def plan_has_changes(self, variables: dict[str, object], *extra: str) -> bool:
        var_file = self._write_var_file(variables)
        code = self._run(
            "plan",
            "-input=false",
            "-detailed-exitcode",
            f"-var-file={var_file}",
            *extra,
            ok=tuple(DetailedPlanExit),
        )
        return code == DetailedPlanExit.HAS_CHANGES

    def _write_var_file(self, variables: dict[str, object]) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        var_file = self.data_dir / "bake.tfvars.json"
        var_file.write_text(json.dumps(variables))
        return var_file

    def _run(self, *args: str, ok: tuple[int, ...] = (0,)) -> int:
        result = subprocess.run(
            ["terraform", f"-chdir={self.project_dir}", *args],
            env=self.env,
            check=False,
        )
        if result.returncode not in ok:
            raise RuntimeError(f"terraform {args[0]} exited {result.returncode}")
        return result.returncode
