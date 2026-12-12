"""A state store: numbered snapshots of a bakebook's state, kept as files in a local folder or as GitHub release assets."""

import json
import os
import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, ClassVar, Literal, Protocol

import typer
from bake import Bakebook, GroupKwargs, command, console

from bakelib_next.gh import Gh, GhNotFoundError

__all__ = [
    "GitHubReleaseBackend",
    "LocalBackend",
    "Snapshot",
    "StateBackend",
    "StateSpace",
    "StateStore",
]

STATE_GROUP = "state"
SUFFIX = ".tar.gz"
LABEL = re.compile(r"[A-Za-z0-9._-]+")


@dataclass(frozen=True, order=True)
class Snapshot:
    """One saved state, named `<name>-<number>-<label>.tar.gz`; a higher number is newer."""

    number: int
    name: str
    label: str

    @property
    def asset(self) -> str:
        return f"{self.name}-{self.number:06d}-{self.label}{SUFFIX}"


class StateBackend(Protocol):
    """Where snapshot files live, listed, uploaded, downloaded and deleted by file name."""

    def assets(self) -> list[str]: ...

    def upload(self, file: Path) -> None: ...

    def download(self, asset: str, folder: Path) -> Path: ...

    def delete(self, asset: str) -> None: ...


@dataclass(frozen=True)
class LocalBackend:
    """Snapshot files in a local folder."""

    folder: Path

    def assets(self) -> list[str]:
        if not self.folder.is_dir():
            return []
        return [path.name for path in self.folder.iterdir() if path.is_file()]

    def upload(self, file: Path) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, self.folder / file.name)

    def download(self, asset: str, folder: Path) -> Path:
        return Path(shutil.copyfile(self.folder / asset, folder / asset))

    def delete(self, asset: str) -> None:
        (self.folder / asset).unlink()


@dataclass(frozen=True)
class GitHubReleaseBackend:
    """Snapshot files as assets of one GitHub release, created on first upload as a prerelease never marked latest."""

    repo: str
    tag: str = "state"
    gh: Gh = field(default_factory=Gh)

    def assets(self) -> list[str]:
        try:
            out = self.gh.run(
                "release", "view", self.tag, "--repo", self.repo, "--json", "assets"
            )
        except GhNotFoundError:
            return []
        return [asset["name"] for asset in json.loads(out)["assets"]]

    def upload(self, file: Path) -> None:
        try:
            self.gh.run(
                "release", "view", self.tag, "--repo", self.repo, "--json", "assets"
            )
        except GhNotFoundError:
            self.gh.run(
                "release",
                "create",
                self.tag,
                "--repo",
                self.repo,
                "--title",
                self.tag,
                "--notes",
                "State snapshots; `bake state` manages the assets.",
                "--prerelease",
                "--latest=false",
            )
        self.gh.run("release", "upload", self.tag, str(file), "--repo", self.repo)

    def download(self, asset: str, folder: Path) -> Path:
        self.gh.run(
            "release",
            "download",
            self.tag,
            "--repo",
            self.repo,
            "--pattern",
            asset,
            "--dir",
            str(folder),
        )
        return folder / asset

    def delete(self, asset: str) -> None:
        self.gh.run(
            "release", "delete-asset", self.tag, asset, "--repo", self.repo, "--yes"
        )


class StateStore:
    """The snapshots of one state name on a backend, keeping the newest `keep`."""

    def __init__(self, backend: StateBackend, name: str, keep: int = 3) -> None:
        self.backend = backend
        self.name = name
        self.keep = keep
        self._pattern = re.compile(
            rf"{re.escape(name)}-(\d{{6}})-({LABEL.pattern}){re.escape(SUFFIX)}"
        )

    def snapshots(self) -> list[Snapshot]:
        """Every snapshot of this state, newest first."""
        found = []
        for asset in self.backend.assets():
            if match := self._pattern.fullmatch(asset):
                found.append(Snapshot(int(match[1]), self.name, match[2]))
        return sorted(found, reverse=True)

    def latest(self) -> Snapshot | None:
        snapshots = self.snapshots()
        return snapshots[0] if snapshots else None

    def push(self, folder: Path, label: str) -> tuple[Snapshot, list[Snapshot]]:
        """Save `folder` as the newest snapshot, then drop all but the newest `keep`; return both."""
        if not LABEL.fullmatch(label):
            raise ValueError(f"label {label!r} must match {LABEL.pattern}")
        latest = self.latest()
        snapshot = Snapshot((latest.number if latest else 0) + 1, self.name, label)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / snapshot.asset
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(folder, arcname=".")
            self.backend.upload(archive)
        dropped = self.snapshots()[self.keep :]
        for old in dropped:
            self.backend.delete(old.asset)
        return snapshot, dropped

    def pull(self, folder: Path) -> Snapshot | None:
        """Extract the newest snapshot into `folder`; None when there is no state."""
        snapshot = self.latest()
        if snapshot is None:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            archive = self.backend.download(snapshot.asset, Path(tmp))
            with tarfile.open(archive) as tar:
                tar.extractall(folder, filter="data")
        return snapshot

    def rollback_plan(self, to: str | None = None) -> list[Snapshot]:
        """The snapshots newer than `to` (default: the second newest), which a rollback drops."""
        snapshots = self.snapshots()
        if to is None:
            if len(snapshots) < 2:
                raise ValueError("no older snapshot to roll back to")
            return snapshots[:1]
        assets = [s.asset for s in snapshots]
        if to not in assets:
            raise ValueError(f"no snapshot {to}; snapshots: {', '.join(assets)}")
        return snapshots[: assets.index(to)]

    def drop(self, snapshots: list[Snapshot]) -> None:
        for snapshot in snapshots:
            self.backend.delete(snapshot.asset)


class StateSpace(Bakebook):
    """Adds `bake state push|pull|list|rollback|reset`; a bakebook packs and unpacks its state in the hooks."""

    state_backend: Literal["local", "github-release"] = "local"
    state_local_dir: Path = Path(".state")
    state_keep: ClassVar[int] = 3

    def _get_state_name(self) -> str:
        raise NotImplementedError("name the state in _get_state_name")

    def _pack_state(self, folder: Path) -> None:
        raise NotImplementedError(
            "write the state's files into `folder` in _pack_state"
        )

    def _unpack_state(self, folder: Path | None) -> None:
        raise NotImplementedError(
            "replace the state with `folder`'s files, or empty it for None, in _unpack_state"
        )

    def _get_state_repo(self) -> str:
        """The repo whose `state` release holds the snapshots; Actions sets GITHUB_REPOSITORY."""
        if repo := os.environ.get("GITHUB_REPOSITORY"):
            return repo
        raise ValueError(
            "set GITHUB_REPOSITORY to owner/repo for the github-release backend"
        )

    def _get_state_backend(self) -> StateBackend:
        if self.state_backend == "github-release":
            return GitHubReleaseBackend(self._get_state_repo())
        return LocalBackend(self.state_local_dir)

    def state_store(self) -> StateStore:
        return StateStore(
            self._get_state_backend(), self._get_state_name(), self.state_keep
        )

    def get_group_kwargs(self) -> dict[str, GroupKwargs]:
        group_kwargs = super().get_group_kwargs()
        group_kwargs[STATE_GROUP] = GroupKwargs(
            help="Save and restore the state between runs"
        )
        return group_kwargs

    @command(name="push", group_name=STATE_GROUP)
    def state_push(
        self,
        label: Annotated[
            str, typer.Option(help="What the state holds, such as its last day")
        ],
    ) -> None:
        """Pack the state and save it as the newest snapshot, keeping the newest few."""
        store = self.state_store()
        with tempfile.TemporaryDirectory() as tmp:
            self._pack_state(Path(tmp))
            snapshot, dropped = store.push(Path(tmp), label)
        print(f"pushed {snapshot.asset}")
        for old in dropped:
            print(f"dropped {old.asset}")

    @command(name="pull", group_name=STATE_GROUP)
    def state_pull(self) -> None:
        """Replace the state with the newest snapshot; with none, empty it."""
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = self.state_store().pull(Path(tmp))
            self._unpack_state(Path(tmp) if snapshot else None)
        if snapshot is None:
            print("no state saved; the state is empty")
        else:
            print(f"restored {snapshot.asset}")

    @command(name="list", group_name=STATE_GROUP)
    def state_list(self) -> None:
        """List the saved snapshots, newest first."""
        snapshots = self.state_store().snapshots()
        for snapshot in snapshots:
            print(snapshot.asset)
        if not snapshots:
            print("no state saved")

    @command(name="rollback", group_name=STATE_GROUP)
    def state_rollback(
        self,
        to: Annotated[
            str | None,
            typer.Option(help="Snapshot to roll back to (default: the previous one)"),
        ] = None,
    ) -> None:
        """Drop the snapshots newer than the one rolled back to, so the next pull restores it."""
        store = self.state_store()
        try:
            newer = store.rollback_plan(to)
        except ValueError as error:
            console.error(str(error))
            raise typer.Exit(1) from error
        self._drop(store, newer)

    @command(name="reset", group_name=STATE_GROUP)
    def state_reset(self) -> None:
        """Drop every snapshot, so the next pull empties the state."""
        store = self.state_store()
        self._drop(store, store.snapshots())

    def _drop(self, store: StateStore, snapshots: list[Snapshot]) -> None:
        dry_run = self.ctx.obj.dry_run
        if not dry_run:
            store.drop(snapshots)
        for snapshot in snapshots:
            print(f"{'would drop' if dry_run else 'dropped'} {snapshot.asset}")
        if not snapshots:
            print("no state saved; nothing to drop")
