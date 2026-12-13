import subprocess
from pathlib import Path

from helpers import LEAF

from object_store.images import ENV_FILE, Image, compose_image_problems, load_images

RUSTFS = Image(
    key="rustfs", repository="rustfs/rustfs", tag="1.0.7", digest="sha256:" + "a" * 64
)


def test_guard_passes_a_service_that_takes_its_image_from_the_pin_file(
    tmp_path: Path,
) -> None:
    (tmp_path / "compose.yaml").write_text(
        "services:\n"
        "    rustfs:\n"
        "        image: ${IMAGE_RUSTFS:?run bake up}\n"
        "    builder:\n"
        "        build: .\n"
    )

    assert compose_image_problems(tmp_path, [RUSTFS]) == []


def test_guard_flags_hard_coded_images_and_undefined_image_variables(
    tmp_path: Path,
) -> None:
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "compose.yaml").write_text(
        "services:\n"
        "    trino:\n"
        "        image: trinodb/trino:484\n"
        "    spark:\n"
        "        image: ${IMAGE_SPARK:?run bake up}\n"
        "    fallback:\n"
        "        image: ${IMAGE_RUSTFS:-rustfs/rustfs:latest}\n"
    )

    assert compose_image_problems(tmp_path, [RUSTFS]) == [
        "nested/compose.yaml: service trino hard-codes image trinodb/trino:484",
        (
            "nested/compose.yaml: service spark uses ${IMAGE_SPARK:?run bake up},"
            " which the pin file does not define"
        ),
        (
            "nested/compose.yaml: service fallback hard-codes image"
            " ${IMAGE_RUSTFS:-rustfs/rustfs:latest}"
        ),
    ]


def test_leaf_compose_files_take_every_image_from_the_leaf_pin_file() -> None:
    assert compose_image_problems(LEAF, load_images()) == []


def test_env_file_is_gitignored() -> None:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", ENV_FILE], cwd=LEAF, check=False
    )
    assert result.returncode == 0
