from pathlib import Path

from object_store.images import load_images, render_env

DIGEST = "sha256:" + "a" * 64


def write_pins(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "images.yaml"
    path.write_text(text)
    return path


def test_env_file_names_each_image_under_the_registry(tmp_path: Path) -> None:
    pins = write_pins(tmp_path, f"images:\n    rustfs: rustfs/rustfs:1.0.7@{DIGEST}\n")

    env = render_env(load_images(pins), registry="ghcr.io/owner/repo")

    assert env == f"IMAGE_RUSTFS=ghcr.io/owner/repo/rustfs/rustfs:1.0.7@{DIGEST}\n"


def test_empty_registry_names_each_image_by_its_pinned_upstream_ref(
    tmp_path: Path,
) -> None:
    pins = write_pins(
        tmp_path,
        "images:\n"
        f"    rustfs: rustfs/rustfs:1.0.7@{DIGEST}\n"
        f"    rustfs-cli: rustfs/rc:v0.1.38@{DIGEST}\n",
    )

    env = render_env(load_images(pins), registry="")

    assert env == (
        f"IMAGE_RUSTFS=rustfs/rustfs:1.0.7@{DIGEST}\n"
        f"IMAGE_RUSTFS_CLI=rustfs/rc:v0.1.38@{DIGEST}\n"
    )


def test_leaf_pin_file_pins_only_rustfs() -> None:
    assert [(image.key, image.repository) for image in load_images()] == [
        ("rustfs", "rustfs/rustfs")
    ]
