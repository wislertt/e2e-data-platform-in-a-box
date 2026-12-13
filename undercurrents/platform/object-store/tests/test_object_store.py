import json
import os
import subprocess
import urllib.request
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError
from helpers import (
    LEAF,
    LOCAL_AWS_CONFIG,
    MARKER_BUCKET,
    REPO,
    StoreRun,
    bake,
    bake_in_project,
    bake_ok,
    new_project,
    services,
)

from object_store import store_running
from object_store.images import ENV_FILE, load_images
from object_store.naming import platform_buckets


def test_put_then_get_returns_the_same_bytes(store_run: StoreRun) -> None:
    s3 = store_run.s3
    s3.create_bucket(Bucket="raw-put-get")
    s3.put_object(Bucket="raw-put-get", Key="a/b.bin", Body=b"\x00payload\xff")
    body = s3.get_object(Bucket="raw-put-get", Key="a/b.bin")["Body"].read()
    assert body == b"\x00payload\xff"


def test_a_second_up_changes_nothing(store_run: StoreRun) -> None:
    marker = store_run.s3.get_object(Bucket=MARKER_BUCKET, Key="marker")
    assert marker["Body"].read() == b"kept"
    assert [
        (service["Service"], service["CreatedAt"], service["State"])
        for service in store_run.after_second_up
    ] == [
        (service["Service"], service["CreatedAt"], "running")
        for service in store_run.before_second_up
    ]


def test_up_creates_the_platform_buckets_for_the_env(store_run: StoreRun) -> None:
    names = [bucket["Name"] for bucket in store_run.s3.list_buckets()["Buckets"]]
    assert set(platform_buckets("d")) <= set(names)
    assert all(name.startswith("bkt-d-") for name in platform_buckets("d"))


def test_a_second_up_leaves_the_platform_buckets_and_their_objects_alone(
    store_run: StoreRun,
) -> None:
    assert store_run.buckets_after_second_up == store_run.buckets_before_second_up
    for bucket in platform_buckets("d"):
        body = store_run.s3.get_object(Bucket=bucket, Key="marker")["Body"].read()
        assert body == b"kept"


def test_up_with_env_n_creates_buckets_named_for_n(store_run: StoreRun) -> None:
    bake_in_project("up", env={"ENV": "n"})
    names = [bucket["Name"] for bucket in store_run.s3.list_buckets()["Buckets"]]
    assert set(platform_buckets("n")) <= set(names)
    assert all(name.startswith("bkt-n-") for name in platform_buckets("n"))


def test_a_created_bucket_is_listed(store_run: StoreRun) -> None:
    store_run.s3.create_bucket(Bucket="raw-listed")
    names = [bucket["Name"] for bucket in store_run.s3.list_buckets()["Buckets"]]
    assert "raw-listed" in names


def test_a_second_conditional_put_of_the_same_key_is_refused(
    store_run: StoreRun,
) -> None:
    s3 = store_run.s3
    s3.create_bucket(Bucket="raw-lock")
    s3.put_object(Bucket="raw-lock", Key="lock", Body=b"first", IfNoneMatch="*")
    with pytest.raises(ClientError) as refused:
        s3.put_object(Bucket="raw-lock", Key="lock", Body=b"second", IfNoneMatch="*")
    assert refused.value.response["Error"]["Code"] == "PreconditionFailed"
    assert s3.get_object(Bucket="raw-lock", Key="lock")["Body"].read() == b"first"


def test_root_console_prints_a_url_that_serves_the_web_console(
    store_run: StoreRun,
) -> None:
    out = bake_ok("console", cwd=REPO, env={"COMPOSE_PROJECT_NAME": store_run.project})
    url = next(word for word in out.split() if word.startswith("http://127.0.0.1:"))
    with urllib.request.urlopen(url) as page:
        assert page.status == 200
        assert "<html" in page.read().decode().lower()
    assert "rustfsadmin" in out


def test_up_writes_an_aws_config_that_reaches_the_store_with_no_other_settings(
    store_run: StoreRun, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [k for k in os.environ if k.startswith("AWS_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("AWS_CONFIG_FILE", str(LOCAL_AWS_CONFIG))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(LOCAL_AWS_CONFIG))
    s3 = boto3.Session().client("s3")
    names = [bucket["Name"] for bucket in s3.list_buckets()["Buckets"]]
    assert MARKER_BUCKET in names


def test_an_unknown_object_store_fails_with_the_list_of_options() -> None:
    result = bake("up", cwd=LEAF, env={"OBJECT_STORE": "no-such-store"})
    assert result.returncode != 0
    assert (
        "unknown OBJECT_STORE 'no-such-store'; options: ["
        in result.stdout + result.stderr
    )


def test_a_leaf_down_keeps_another_components_containers_and_root_down_stops_them_all(
    tmp_path: Path,
) -> None:
    project = {"COMPOSE_PROJECT_NAME": new_project()}
    other = tmp_path / "compose.yaml"
    other.write_text("services:\n  other:\n    image: ${IMAGE_RUSTFS:?run bake up}\n")
    try:
        bake_ok("up", cwd=LEAF, env=project)
        subprocess.run(
            ["docker", "compose", "--env-file", str(ENV_FILE), "--file", str(other)]
            + ["create", "other"],
            env=os.environ | project,
            capture_output=True,
            check=True,
        )
        bake_ok("down", cwd=LEAF, env=project)
        names = {s["Service"] for s in services(project["COMPOSE_PROJECT_NAME"])}
        assert names == {"other"}
    finally:
        bake_ok("down", "--volumes", cwd=REPO, env=project)
    assert services(project["COMPOSE_PROJECT_NAME"]) == []


def test_store_running_is_true_only_for_a_project_whose_store_runs(
    store_run: StoreRun,
) -> None:
    assert store_running(store_run.project)
    assert not store_running(new_project())


def test_network_prints_the_network_and_the_s3_endpoint_containers_reach(
    store_run: StoreRun,
) -> None:
    printed = json.loads(bake_in_project("network"))
    assert printed == {
        "network": f"{store_run.project}_default",
        "s3_endpoint": "http://store:9000",
    }
    [store_image] = load_images()
    reached = subprocess.run(
        ["docker", "run", "--rm", "--network", printed["network"]]
        + ["--entrypoint", "curl", store_image.upstream_ref]
        + ["--fail", "--silent", f"{printed['s3_endpoint']}/health"],
        capture_output=True,
        check=False,
    )
    assert reached.returncode == 0, reached.stderr
