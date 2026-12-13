from pathlib import Path

import pytest

from object_store.naming import load_platform_config, platform_buckets


def write_config(tmp_path: Path, code: str = "abc", suffix: str = "x1y2") -> Path:
    path = tmp_path / "platform.yaml"
    path.write_text(
        "business_unit:\n"
        f"    code: {code}\n"
        "    name: example\n"
        f"bucket_suffix: {suffix}\n"
        "buckets:\n"
        "    - prefix: raw\n"
        "    - prefix: exp\n"
        "      platform: site\n"
    )
    return path


def test_bucket_names_carry_the_env_business_unit_prefix_platform_and_suffix(
    tmp_path: Path,
) -> None:
    config = load_platform_config(write_config(tmp_path))

    assert platform_buckets("d", config) == [
        "bkt-d-abc-raw-x1y2",
        "bkt-d-abc-exp-site-x1y2",
    ]
    assert platform_buckets("n", config) == [
        "bkt-n-abc-raw-x1y2",
        "bkt-n-abc-exp-site-x1y2",
    ]


@pytest.mark.parametrize("code", ["pa", "paym", "1ay", "Pay", "p-y"])
def test_a_business_unit_code_other_than_three_lowercase_characters_starting_with_a_letter_is_refused(
    tmp_path: Path, code: str
) -> None:
    with pytest.raises(ValueError, match="business unit code"):
        load_platform_config(write_config(tmp_path, code=code))


@pytest.mark.parametrize("suffix", ["k3f", "k3f9a", "K3F9", "k3-9"])
def test_a_bucket_suffix_other_than_four_lowercase_characters_is_refused(
    tmp_path: Path, suffix: str
) -> None:
    with pytest.raises(ValueError, match="bucket suffix"):
        load_platform_config(write_config(tmp_path, suffix=suffix))


def test_the_committed_config_loads() -> None:
    assert load_platform_config().business_unit.name == "payments"
