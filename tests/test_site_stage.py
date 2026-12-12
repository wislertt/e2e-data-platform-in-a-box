import pytest

from undercurrents.platform.stages.site.stage import base_path


@pytest.mark.parametrize(("env", "path"), [("p", "/"), ("n", "/n/"), ("d", "/d/")])
def test_p_serves_at_the_root_and_d_and_n_under_their_own_path(
    env: str, path: str
) -> None:
    assert base_path(env) == path
