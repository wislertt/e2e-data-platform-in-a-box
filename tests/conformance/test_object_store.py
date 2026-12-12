"""The S3 contract the platform relies on, checked against the store OBJECT_STORE picks (default rustfs)."""

import os
import subprocess
import time
from pathlib import Path

import pyarrow as pa
import pytest
from botocore.exceptions import ClientError
from conftest import CoreRun, catalog

from undercurrents.platform.core.s3 import S3

BUCKETS = [
    "bkt-d-pay-raw-k3f9",
    "bkt-d-pay-int-k3f9",
    "bkt-d-pay-stg-k3f9",
    "bkt-d-pay-fact-k3f9",
    "bkt-d-pay-dim-k3f9",
    "bkt-d-pay-mart-k3f9",
    "bkt-d-pay-mart-ml-k3f9",
    "bkt-d-pay-log-airflow-k3f9",
    "bkt-d-pay-exp-site-k3f9",
    "bkt-d-pay-tfstate-k3f9",
]


def test_up_creates_every_bucket_by_the_naming_convention(core: CoreRun) -> None:
    assert sorted(core.platform.s3_root().bucket_names()) == sorted(BUCKETS)


def test_second_up_changes_nothing(core: CoreRun) -> None:
    for step in ("state bucket", "terraform core", "store iam", "polaris"):
        assert f"{step}: nothing changed" in core.second_up
    assert "polaris: nothing changed" not in core.first_up


def test_second_conditional_put_of_the_same_key_is_refused(core: CoreRun) -> None:
    s3 = core.platform.s3_root().client
    bucket, key = "bkt-d-pay-int-k3f9", "conformance/conditional-put"
    s3.put_object(Bucket=bucket, Key=key, Body=b"first", IfNoneMatch="*")

    with pytest.raises(ClientError) as refused:
        s3.put_object(Bucket=bucket, Key=key, Body=b"second", IfNoneMatch="*")

    assert refused.value.response["Error"]["Code"] == "PreconditionFailed"
    assert s3.get_object(Bucket=bucket, Key=key)["Body"].read() == b"first"


def test_a_table_written_through_polaris_reads_back(core: CoreRun) -> None:
    schema = pa.schema([("id", pa.int64()), ("note", pa.string())])
    writer = catalog(core.platform, "sa-spark")
    table = writer.create_table("raw.conformance_roundtrip", schema=schema)
    table.append(pa.table({"id": [1], "note": ["hello"]}, schema=schema))

    rows = (
        catalog(core.platform, "sa-trino")
        .load_table("raw.conformance_roundtrip")
        .scan()
        .to_arrow()
        .to_pylist()
    )

    assert rows == [{"id": 1, "note": "hello"}]


def test_vended_credentials_reach_only_their_table_location(core: CoreRun) -> None:
    schema = pa.schema([("id", pa.int64())])
    table = catalog(core.platform, "sa-spark").create_table(
        "raw.conformance_sts", schema=schema
    )
    props = table.io.properties
    vended = S3(
        core.platform.s3_endpoint(),
        props["s3.access-key-id"],
        props["s3.secret-access-key"],
        "us-east-1",
        session_token=props["s3.session-token"],
    ).client
    bucket, table_prefix = table.location().removeprefix("s3://").split("/", 1)

    vended.put_object(Bucket=bucket, Key=f"{table_prefix}/data/probe", Body=b"inside")

    for other_bucket, key in [
        (bucket, "elsewhere/probe"),
        ("bkt-d-pay-int-k3f9", "probe"),
    ]:
        with pytest.raises(ClientError) as refused:
            vended.put_object(Bucket=other_bucket, Key=key, Body=b"outside")
        assert refused.value.response["Error"]["Code"] == "AccessDenied"


@pytest.mark.parametrize("namespace", ["raw", "int", "stg", "fact", "dim", "mart"])
def test_each_namespace_lives_in_its_prefix_bucket(
    core: CoreRun, namespace: str
) -> None:
    properties = catalog(core.platform, "sa-trino").load_namespace_properties(namespace)

    assert properties["location"] == f"s3://bkt-d-pay-{namespace}-k3f9/"


LOCK_PROJECT = Path(__file__).parent / "lock-project"


def test_two_concurrent_terraform_operations_block_each_other(
    core: CoreRun, tmp_path: Path
) -> None:
    platform = core.platform
    state_bucket = platform.config.state_bucket
    env = {
        **os.environ,
        "AWS_ACCESS_KEY_ID": platform.store.root_user,
        "AWS_SECRET_ACCESS_KEY": platform.store.root_secret,
    }
    backend = tmp_path / "backend.hcl"
    backend.write_text(platform.terraform_backend())

    def terraform(*args: str) -> list[str]:
        return ["terraform", f"-chdir={LOCK_PROJECT}", *args]

    def env_for(data_dir: str) -> dict[str, str]:
        return {**env, "TF_DATA_DIR": str(tmp_path / data_dir)}

    for op in ("first", "second"):
        subprocess.run(
            terraform("init", "-input=false", f"-backend-config={backend}"),
            env=env_for(op),
            check=True,
            capture_output=True,
        )

    first = subprocess.Popen(
        terraform("apply", "-auto-approve", "-input=false", "-var=hold_seconds=20"),
        env=env_for("first"),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    s3 = platform.s3_root().client
    deadline = time.monotonic() + 60
    while not s3.list_objects_v2(
        Bucket=state_bucket, Prefix="conformance/lock.tfstate.tflock"
    ).get("KeyCount"):
        assert time.monotonic() < deadline, "the first operation never took the lock"
        time.sleep(0.5)

    second = subprocess.run(
        terraform("plan", "-input=false", "-lock-timeout=0s", "-var=hold_seconds=1"),
        env=env_for("second"),
        capture_output=True,
        text=True,
        check=False,
    )

    first_output, _ = first.communicate(timeout=120)
    assert second.returncode != 0
    assert "Error acquiring the state lock" in second.stdout + second.stderr
    assert first.returncode == 0, first_output
