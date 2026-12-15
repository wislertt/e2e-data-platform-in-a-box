import json
import os
import subprocess
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from helpers import LEAF, bake_ok, store_under_test

from object_store import (
    Compose,
    Env,
    ObjectStore,
    project_down_command,
    project_name,
    worktree_root,
)
from object_store.buckets import s3_client

BUCKET = "raw-worktree"


@dataclass(frozen=True)
class Worktree:
    root: Path
    compose: Compose

    def bake(self, *args: str) -> None:
        bake_ok(*args, cwd=self.root)

    def s3(self) -> Any:
        return s3_client(self.compose.store, self.compose.s3_address())


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=LEAF, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def working_tree_commit() -> str:
    """A commit of HEAD plus the uncommitted changes to tracked files, so the worktrees test them too."""
    return git("stash", "create") or "HEAD"


def running_projects() -> set[str]:
    result = subprocess.run(
        ["docker", "compose", "ls", "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
    )
    return {project["Name"] for project in json.loads(result.stdout or "[]")}


def remove_project(compose: Compose) -> None:
    subprocess.run(
        project_down_command(compose.project, volumes=True),
        capture_output=True,
        check=False,
    )


def add_worktree(
    stack: ExitStack, path: Path, env: Env, store: ObjectStore
) -> Worktree:
    git("worktree", "add", "--detach", str(path), working_tree_commit())
    stack.callback(git, "worktree", "prune")
    stack.callback(git, "worktree", "remove", "--force", str(path))
    root = worktree_root(path)
    compose = Compose(project_name(env, root), store)
    stack.callback(remove_project, compose)
    return Worktree(root, compose)


@pytest.fixture(scope="module")
def worktrees(tmp_path_factory: pytest.TempPathFactory) -> Iterator[list[Worktree]]:
    env = cast(Env, os.environ.get("ENV", "d"))
    store = store_under_test()
    with ExitStack() as stack:
        pair = [
            add_worktree(stack, tmp_path_factory.mktemp(name) / "repo", env, store)
            for name in ("first", "second")
        ]
        for worktree in pair:
            worktree.bake("up")
        yield pair


def test_two_worktrees_run_their_stores_side_by_side(
    worktrees: list[Worktree],
) -> None:
    first, second = worktrees
    assert first.compose.project != second.compose.project
    assert {first.compose.project, second.compose.project} <= running_projects()
    assert first.compose.s3_address() != second.compose.s3_address()
    for worktree in worktrees:
        s3 = worktree.s3()
        s3.create_bucket(Bucket=BUCKET)
        s3.put_object(Bucket=BUCKET, Key="owner", Body=str(worktree.root).encode())
    for worktree in worktrees:
        body = worktree.s3().get_object(Bucket=BUCKET, Key="owner")["Body"].read()
        assert body == str(worktree.root).encode()


def test_down_volumes_in_one_worktree_leaves_the_other_running_with_its_data(
    worktrees: list[Worktree],
) -> None:
    first, second = worktrees
    s3 = second.s3()
    s3.create_bucket(Bucket="raw-kept")
    s3.put_object(Bucket="raw-kept", Key="kept", Body=b"kept")
    first.bake("down", "--volumes")
    assert first.compose.project not in running_projects()
    assert second.compose.project in running_projects()
    kept = second.s3().get_object(Bucket="raw-kept", Key="kept")
    assert kept["Body"].read() == b"kept"
