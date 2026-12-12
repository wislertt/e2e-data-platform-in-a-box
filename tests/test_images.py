import stat
from pathlib import Path

import pytest

from undercurrents.platform.images import (
    Crane,
    compose_image_problems,
    load_images,
    load_upstream_repos,
    mirror,
    render_env,
)

REPO = Path(__file__).parent.parent

DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64


def write_versions(tmp_path: Path) -> Path:
    path = tmp_path / "images.yaml"
    path.write_text(
        "images:\n"
        f"    postgres: postgres:18.7@{DIGEST_A}\n"
        f"    polaris-admin-tool: apache/polaris-admin-tool:1.9.1@{DIGEST_B}\n"
        "jars:\n"
        "    org.apache.iceberg:iceberg-aws-bundle: 1.12.0\n"
    )
    return path


def test_env_file_names_each_image_by_its_upstream_path_in_the_registry(
    tmp_path: Path,
) -> None:
    images = load_images(write_versions(tmp_path))

    env = render_env(images, registry="ghcr.io/owner/repo")

    assert env == (
        f"IMAGE_POSTGRES=ghcr.io/owner/repo/postgres:18.7@{DIGEST_A}\n"
        f"IMAGE_POLARIS_ADMIN_TOOL=ghcr.io/owner/repo/apache/polaris-admin-tool:1.9.1@{DIGEST_B}\n"
    )


def test_empty_registry_names_each_image_by_its_pinned_ref(tmp_path: Path) -> None:
    images = load_images(write_versions(tmp_path))

    env = render_env(images, registry="")

    assert env == (
        f"IMAGE_POSTGRES=postgres:18.7@{DIGEST_A}\n"
        f"IMAGE_POLARIS_ADMIN_TOOL=apache/polaris-admin-tool:1.9.1@{DIGEST_B}\n"
    )


class FakeRegistries:
    """Stands in for crane: knows which refs exist and records copies."""

    def __init__(self, present: set[str]) -> None:
        self.present = set(present)
        self.copies: list[tuple[str, str]] = []

    def has(self, ref: str) -> bool:
        return ref in self.present

    def copy(self, source: str, target: str) -> None:
        self.copies.append((source, target))


def test_mirror_copies_only_images_missing_from_the_registry(tmp_path: Path) -> None:
    images = load_images(write_versions(tmp_path))
    registries = FakeRegistries(
        present={f"ghcr.io/owner/repo/postgres:18.7@{DIGEST_A}"}
    )

    report = mirror(images, registry="ghcr.io/owner/repo", client=registries)

    assert registries.copies == [
        (
            f"apache/polaris-admin-tool:1.9.1@{DIGEST_B}",
            "ghcr.io/owner/repo/apache/polaris-admin-tool:1.9.1",
        )
    ]
    assert report.copied == ["polaris-admin-tool"]
    assert report.present == ["postgres"]


def test_mirror_dry_run_reports_missing_images_without_copying(tmp_path: Path) -> None:
    images = load_images(write_versions(tmp_path))
    registries = FakeRegistries(present=set())

    report = mirror(
        images, registry="ghcr.io/owner/repo", client=registries, dry_run=True
    )

    assert registries.copies == []
    assert report.copied == ["postgres", "polaris-admin-tool"]


def test_mirror_refuses_an_empty_registry(tmp_path: Path) -> None:
    images = load_images(write_versions(tmp_path))
    registries = FakeRegistries(present=set())

    with pytest.raises(ValueError, match="IMAGE_REGISTRY"):
        mirror(images, registry="", client=registries)

    assert registries.copies == []


def fake_crane(tmp_path: Path, stderr: str, exit_code: int) -> Path:
    path = tmp_path / "crane"
    path.write_text(f"#!/bin/sh\necho '{stderr}' >&2\nexit {exit_code}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


@pytest.mark.parametrize(
    "stderr",
    [
        pytest.param(
            "GET https://ghcr.io/token: DENIED: requested access to the resource is denied",
            id="ghcr-anonymous-package-never-pushed",
        ),
        pytest.param(
            "GET http://localhost:5055/v2/x/postgres/manifests/sha256:6: MANIFEST_UNKNOWN",
            id="registry-2-repository-without-this-digest",
        ),
    ],
)
def test_crane_reports_a_ref_the_registry_lacks_as_missing(
    tmp_path: Path, stderr: str
) -> None:
    crane = Crane(executable=str(fake_crane(tmp_path, stderr, exit_code=1)))

    assert crane.has("ghcr.io/o/r/postgres:18.7") is False


def test_crane_raises_when_the_registry_cannot_be_reached(tmp_path: Path) -> None:
    stderr = 'Get "https://localhost:5999/v2/": dial tcp [::1]:5999: connect: connection refused'
    crane = Crane(executable=str(fake_crane(tmp_path, stderr, exit_code=1)))

    with pytest.raises(RuntimeError, match="connection refused"):
        crane.has("localhost:5999/x/postgres:18.7")


def test_crane_reports_a_ref_it_can_fetch_as_present(tmp_path: Path) -> None:
    crane = Crane(executable=str(fake_crane(tmp_path, "", exit_code=0)))

    assert crane.has("ghcr.io/o/r/postgres:18.7") is True


def test_compose_check_flags_hard_coded_and_unknown_images(tmp_path: Path) -> None:
    images = load_images(write_versions(tmp_path))
    (tmp_path / "compose.yaml").write_text(
        "services:\n"
        "    postgres:\n"
        "        image: ${IMAGE_POSTGRES}\n"
        "    trino:\n"
        "        image: trinodb/trino:484\n"
        "    spark:\n"
        "        image: ${IMAGE_SPARK}\n"
        "    builder:\n"
        "        build: .\n"
    )

    problems = compose_image_problems(tmp_path, images)

    assert problems == [
        "compose.yaml: service trino hard-codes image trinodb/trino:484",
        "compose.yaml: service spark uses ${IMAGE_SPARK}, which images.yaml does not define",
    ]


def test_repo_compose_files_take_every_image_from_the_versions_file() -> None:
    assert compose_image_problems(REPO / "undercurrents", load_images()) == []


def test_upstream_repos_are_listed_once_each(tmp_path: Path) -> None:
    path = write_versions(tmp_path)
    path.write_text(
        path.read_text() + "upstreams:\n"
        "    postgres: docker-library/postgres\n"
        "    polaris-admin-tool: apache/polaris\n"
        "    org.apache.iceberg:iceberg-aws-bundle: apache/iceberg\n"
        "    polaris: apache/polaris\n"
    )

    assert load_upstream_repos(path) == [
        "apache/iceberg",
        "apache/polaris",
        "docker-library/postgres",
    ]


def test_an_image_or_jar_without_an_upstream_is_refused(tmp_path: Path) -> None:
    path = write_versions(tmp_path)
    path.write_text(
        path.read_text() + "upstreams:\n    postgres: docker-library/postgres\n"
    )

    with pytest.raises(
        ValueError, match="polaris-admin-tool, org.apache.iceberg:iceberg-aws-bundle"
    ):
        load_upstream_repos(path)


def test_repo_versions_file_names_an_upstream_for_every_image_and_jar() -> None:
    assert load_upstream_repos()
