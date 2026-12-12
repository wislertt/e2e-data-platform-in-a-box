import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import yaml

VERSIONS_FILE = Path(__file__).parent / "images.yaml"
COMPOSE_GLOBS = ("compose*.y*ml", "docker-compose*.y*ml")
# a `:-default` would let a hard-coded image back in, so only the error forms pass
IMAGE_VARIABLE = re.compile(r"\$\{(IMAGE_[A-Z0-9_]+)(:?\?[^}]*)?\}")
# GHCR answers DENIED for a package that was never pushed
MISSING_MARKERS = ("MANIFEST_UNKNOWN", "NAME_UNKNOWN", "NOT_FOUND", "DENIED")


@dataclass(frozen=True)
class Image:
    key: str
    repository: str
    tag: str
    digest: str

    @property
    def env_name(self) -> str:
        return "IMAGE_" + self.key.upper().replace("-", "_")

    @property
    def source_ref(self) -> str:
        return f"{self.repository}:{self.tag}@{self.digest}"

    def mirror_ref(self, registry: str) -> str:
        """The pinned ref under `registry`; an empty registry gives the upstream ref itself."""
        return f"{registry}/{self.source_ref}" if registry else self.source_ref


def parse_ref(key: str, ref: str) -> Image:
    name, digest = ref.split("@")
    repository, tag = name.rsplit(":", 1)
    return Image(key=key, repository=repository, tag=tag, digest=digest)


def load_images(path: Path = VERSIONS_FILE) -> list[Image]:
    versions = yaml.safe_load(path.read_text())
    return [parse_ref(key, ref) for key, ref in versions["images"].items()]


def load_jars(path: Path = VERSIONS_FILE) -> dict[str, str]:
    """Each pinned jar as `group:artifact` to version."""
    return dict(yaml.safe_load(path.read_text())["jars"])


def load_upstream_repos(path: Path = VERSIONS_FILE) -> list[str]:
    """The GitHub repos (`owner/name`) behind every pinned image and jar, each once."""
    versions = yaml.safe_load(path.read_text())
    upstreams = versions.get("upstreams") or {}
    pinned = [*versions["images"], *versions["jars"]]
    if missing := [entry for entry in pinned if entry not in upstreams]:
        raise ValueError(f"{path.name} names no upstream for: {', '.join(missing)}")
    return sorted({upstreams[entry] for entry in pinned})


def render_env(images: list[Image], registry: str) -> str:
    return "".join(
        f"{image.env_name}={image.mirror_ref(registry)}\n" for image in images
    )


class Registries(Protocol):
    def has(self, ref: str) -> bool: ...

    def copy(self, source: str, target: str) -> None: ...


@dataclass(frozen=True)
class Crane:
    executable: str = "crane"

    def has(self, ref: str) -> bool:
        result = subprocess.run(
            [self.executable, "manifest", ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return True
        if any(marker in result.stderr for marker in MISSING_MARKERS):
            return False
        raise RuntimeError(f"crane manifest {ref} failed: {result.stderr.strip()}")

    def copy(self, source: str, target: str) -> None:
        subprocess.run([self.executable, "copy", source, target], check=True)


@dataclass
class MirrorReport:
    copied: list[str] = field(default_factory=list)
    present: list[str] = field(default_factory=list)


def mirror(
    images: list[Image], registry: str, client: Registries, *, dry_run: bool = False
) -> MirrorReport:
    if not registry:
        raise ValueError(
            "set IMAGE_REGISTRY to the mirror registry; empty means upstream"
        )
    report = MirrorReport()
    for image in images:
        if client.has(image.mirror_ref(registry)):
            report.present.append(image.key)
            continue
        if not dry_run:
            client.copy(image.source_ref, f"{registry}/{image.repository}:{image.tag}")
        report.copied.append(image.key)
    return report


def compose_image_problems(root: Path, images: list[Image]) -> list[str]:
    known = {image.env_name for image in images}
    problems = []
    files = sorted({path for pattern in COMPOSE_GLOBS for path in root.rglob(pattern)})
    for path in files:
        services = (yaml.safe_load(path.read_text()) or {}).get("services") or {}
        for name, service in services.items():
            if "image" not in service:
                continue
            where = f"{path.relative_to(root)}: service {name}"
            image = service["image"]
            match = IMAGE_VARIABLE.fullmatch(image)
            if match is None:
                problems.append(f"{where} hard-codes image {image}")
            elif match.group(1) not in known:
                problems.append(
                    f"{where} uses {image}, which images.yaml does not define"
                )
    return problems
