"""The site leaf's commands, run as the root runs them, before they reach Docker."""

from pathlib import Path

import pytest

from tests.helpers import REPO, loaded_bakebook, run_bake

SITE_BAKEFILE = REPO / "consumer" / "site" / "bakefile.py"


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


@pytest.mark.parametrize(
    ("env", "code", "folder"),
    [(None, "d", "d"), ("d", "d", "d"), ("n", "n", "n"), ("p", "p", "")],
)
def test_each_env_picks_its_own_bakebook_and_site_folder(
    monkeypatch: pytest.MonkeyPatch, env: str | None, code: str, folder: str
) -> None:
    bakebook = loaded_bakebook(monkeypatch, SITE_BAKEFILE, env)
    assert (str(bakebook.env), bakebook.site_folder) == (code, folder)


@pytest.mark.parametrize("env", ["x", "s"])
def test_an_unknown_env_is_refused_at_load_naming_d_n_and_p(env: str) -> None:
    code, output = run_bake("-C", "consumer/site", "-n", "lint", env={"ENV": env})
    assert code != 0
    assert "Available envs: ['d', 'n', 'p']" in output, output
