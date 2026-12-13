"""The site leaf's commands, run as the root runs them, before they reach Docker."""

from pathlib import Path

from tests.helpers import run_bake


def test_export_without_aws_config_file_fails_and_names_it(tmp_path: Path) -> None:
    (tmp_path / ".aws").mkdir()
    (tmp_path / ".aws" / "config").write_text(
        "[default]\naws_access_key_id = a\naws_secret_access_key = b\nregion = r\n"
    )
    code, output = run_bake(
        *["-C", "consumer/site", "export", "--raw-bucket", "raw"],
        *["--exp-bucket", "exp", "--s3-endpoint", "http://x", "--network", "none"],
        env={"HOME": str(tmp_path)},
        unset=("AWS_CONFIG_FILE",),
    )
    assert code != 0
    assert "AWS_CONFIG_FILE" in output
