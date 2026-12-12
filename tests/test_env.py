import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

BAKEFILE = Path(__file__).parent.parent / "bakefile.py"


def load_bakefile() -> ModuleType:
    spec = importlib.util.spec_from_file_location("bakefile_under_test", BAKEFILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # pydantic looks up generic bakebook classes by their module
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    return module


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ENV", raising=False)


def test_env_defaults_to_d() -> None:
    assert str(load_bakefile().bakebook.env) == "d"


@pytest.mark.parametrize("env", ["d", "n", "p"])
def test_env_selects_its_bakebook(monkeypatch: pytest.MonkeyPatch, env: str) -> None:
    monkeypatch.setenv("ENV", env)
    assert str(load_bakefile().bakebook.env) == env


def test_env_outside_the_set_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "dev")
    with pytest.raises(ValueError, match="No bakebook found with env='dev'"):
        load_bakefile()


def test_images_env_points_at_the_registry_in_image_registry(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("IMAGE_REGISTRY", "localhost:5000/mirror")
    output = tmp_path / ".env.images"

    load_bakefile().bakebook.images_env(output=output)

    assert (
        "IMAGE_TRINO=localhost:5000/mirror/trinodb/trino:484@sha256:"
        "0d22d9d4333a49dbb3194118d9a14e6726ed90f7eb76afdfe883df90a8b6ece1\n"
    ) in output.read_text()


def test_images_env_defaults_to_the_public_ghcr_mirror(tmp_path: Path) -> None:
    output = tmp_path / ".env.images"

    load_bakefile().bakebook.images_env(output=output)

    assert output.read_text().startswith(
        "IMAGE_POSTGRES=ghcr.io/wislertt/e2e-data-platform-in-a-box/postgres:18.7@sha256:"
    )


def test_down_on_a_fresh_checkout_writes_the_images_env_it_reads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("IMAGE_REGISTRY", "")
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", "e2e-test-fresh-checkout")
    bakefile = load_bakefile()
    images_env = tmp_path / ".env.images"
    monkeypatch.setattr(bakefile, "IMAGES_ENV_FILE", images_env)

    bakefile.bakebook.down()

    assert images_env.read_text().startswith("IMAGE_POSTGRES=postgres:18.7@sha256:")
