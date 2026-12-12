"""Declare a GitHub repo's settings in a bakebook and apply them through `gh`, idempotently."""

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from bake import Bakebook, command

__all__ = [
    "Environment",
    "GitHubSettings",
    "GitHubSettingsSpace",
    "Label",
    "Pages",
    "Ruleset",
]


@dataclass(frozen=True)
class Label:
    name: str
    color: str
    description: str = ""


@dataclass(frozen=True)
class Pages:
    """Pages published from a branch (GitHub's legacy build type), not from an Actions workflow."""

    branch: str
    path: str = "/"


@dataclass(frozen=True)
class Environment:
    """A deployment environment; with reviewers, a job that targets it waits for one of them to approve."""

    name: str
    reviewers: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class Ruleset:
    """A repository ruleset on the refs in `include`; `rules` and `bypass_actors` use GitHub's REST shape."""

    name: str
    include: Sequence[str]
    rules: Sequence[dict[str, Any]]
    exclude: Sequence[str] = field(default_factory=tuple)
    target: str = "branch"
    enforcement: str = "active"
    bypass_actors: Sequence[dict[str, Any]] = field(default_factory=tuple)

    def body(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "target": self.target,
            "enforcement": self.enforcement,
            "conditions": {
                "ref_name": {
                    "include": list(self.include),
                    "exclude": list(self.exclude),
                }
            },
            "rules": list(self.rules),
            "bypass_actors": list(self.bypass_actors),
        }


@dataclass(frozen=True)
class GitHubSettings:
    """Every setting the task manages; settings it does not declare are left as they are."""

    repo: str
    labels: Sequence[Label] = field(default_factory=tuple)
    rulesets: Sequence[Ruleset] = field(default_factory=tuple)
    pages: Pages | None = None
    environments: Sequence[Environment] = field(default_factory=tuple)


class Gh:
    """GitHub's REST API through the `gh` CLI, so it uses the developer's `gh` login."""

    def api(
        self, method: str, path: str, body: Any = None, paginate: bool = False
    ) -> Any:
        args = ["gh", "api", "-X", method, path]
        if paginate:
            args += ["--paginate", "--slurp"]
        if body is not None:
            args += ["--input", "-"]
        result = subprocess.run(
            args,
            input=None if body is None else json.dumps(body),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 and "(HTTP 404)" in result.stderr:
            raise GhNotFoundError(path)
        if result.returncode != 0:
            raise GhError(f"gh api -X {method} {path}: {result.stderr.strip()}")
        return json.loads(result.stdout) if result.stdout.strip() else None

    def get_all(self, path: str) -> list[Any]:
        return [item for page in self.api("GET", path, paginate=True) for item in page]

    def get_or_none(self, path: str) -> Any:
        try:
            return self.api("GET", path)
        except GhNotFoundError:
            return None


class GhError(RuntimeError):
    pass


class GhNotFoundError(GhError):
    pass


@dataclass(frozen=True)
class Change:
    description: str
    apply: Callable[[], None]


def plan(settings: GitHubSettings, gh: Gh) -> list[Change]:
    """The changes that would make the repo match `settings`; empty when it already does."""
    return (
        _plan_labels(settings, gh)
        + _plan_rulesets(settings, gh)
        + _plan_pages(settings, gh)
        + _plan_environments(settings, gh)
    )


def _plan_labels(settings: GitHubSettings, gh: Gh) -> list[Change]:
    path = f"repos/{settings.repo}/labels"
    existing = {
        label["name"].lower(): label for label in gh.get_all(f"{path}?per_page=100")
    }
    changes = []
    for label in settings.labels:
        body = {
            "name": label.name,
            "color": label.color,
            "description": label.description,
        }
        current = existing.get(label.name.lower())
        if current is None:
            changes.append(
                Change(f"create label {label.name}", _call(gh, "POST", path, body))
            )
        elif {k: current.get(k) or "" for k in body} != body:
            update = {
                "new_name": label.name,
                "color": label.color,
                "description": label.description,
            }
            changes.append(
                Change(
                    f"update label {label.name}",
                    _call(
                        gh, "PATCH", f"{path}/{quote(current['name'], safe='')}", update
                    ),
                )
            )
    return changes


def _plan_rulesets(settings: GitHubSettings, gh: Gh) -> list[Change]:
    if not settings.rulesets:
        return []
    path = f"repos/{settings.repo}/rulesets"
    existing = {
        ruleset["name"]: ruleset["id"]
        for ruleset in gh.get_all(f"{path}?per_page=100&includes_parents=false")
    }
    changes = []
    for ruleset in settings.rulesets:
        body = ruleset.body()
        if ruleset.name not in existing:
            changes.append(
                Change(f"create ruleset {ruleset.name}", _call(gh, "POST", path, body))
            )
            continue
        ruleset_path = f"{path}/{existing[ruleset.name]}"
        if not _matches(body, gh.api("GET", ruleset_path)):
            changes.append(
                Change(
                    f"update ruleset {ruleset.name}",
                    _call(gh, "PUT", ruleset_path, body),
                )
            )
    return changes


def _matches(wanted: Any, actual: Any) -> bool:
    """Whether `actual` holds `wanted`, ignoring extra keys GitHub adds and the order of lists."""
    if isinstance(wanted, dict):
        return isinstance(actual, dict) and all(
            _matches(value, actual.get(key)) for key, value in wanted.items()
        )
    if isinstance(wanted, list):
        if not isinstance(actual, list) or len(wanted) != len(actual):
            return False
        unmatched = list(actual)
        for item in wanted:
            match = next((other for other in unmatched if _matches(item, other)), None)
            if match is None:
                return False
            unmatched.remove(match)
        return True
    return wanted == actual


def _plan_pages(settings: GitHubSettings, gh: Gh) -> list[Change]:
    if settings.pages is None:
        return []
    path = f"repos/{settings.repo}/pages"
    source = {"branch": settings.pages.branch, "path": settings.pages.path}
    body = {"build_type": "legacy", "source": source}
    current = gh.get_or_none(path)
    if current is None:
        return [
            Change(
                f"turn on pages from branch {source['branch']}",
                _call(gh, "POST", path, body),
            )
        ]
    if not _matches(body, current):
        return [
            Change(
                f"set pages to branch {source['branch']}", _call(gh, "PUT", path, body)
            )
        ]
    return []


def _plan_environments(settings: GitHubSettings, gh: Gh) -> list[Change]:
    path = f"repos/{settings.repo}/environments"
    if not settings.environments:
        return []
    existing = {
        env["name"]: _reviewer_logins(env)
        for env in gh.api("GET", f"{path}?per_page=100")["environments"]
    }
    changes = []
    for env in settings.environments:
        wanted = sorted(env.reviewers)
        approval = f" with required approval by {', '.join(wanted)}" if wanted else ""
        apply = _put_environment(gh, f"{path}/{quote(env.name, safe='')}", wanted)
        if env.name not in existing:
            changes.append(Change(f"create environment {env.name}{approval}", apply))
        elif existing[env.name] != wanted:
            to = (
                f"to required approval by {', '.join(wanted)}"
                if wanted
                else "to no required approval"
            )
            changes.append(Change(f"set environment {env.name} {to}", apply))
    return changes


def _reviewer_logins(env: dict[str, Any]) -> list[str]:
    return sorted(
        reviewer["reviewer"].get("login") or reviewer["reviewer"].get("slug")
        for rule in env.get("protection_rules") or []
        if rule["type"] == "required_reviewers"
        for reviewer in rule["reviewers"]
    )


def _put_environment(gh: Gh, path: str, reviewers: list[str]) -> Callable[[], None]:
    def apply() -> None:
        # the API takes user ids, not logins
        ids = [
            gh.api("GET", f"users/{quote(login, safe='')}")["id"] for login in reviewers
        ]
        gh.api("PUT", path, {"reviewers": [{"type": "User", "id": i} for i in ids]})

    return apply


def _call(gh: Gh, method: str, path: str, body: Any = None) -> Callable[[], None]:
    return lambda: gh.api(method, path, body)


class GitHubSettingsSpace(Bakebook):
    """Adds `bake github-settings`; a bakebook declares its settings in `_get_github_settings`."""

    def _get_github_settings(self) -> GitHubSettings:
        raise NotImplementedError("declare the repo's settings in _get_github_settings")

    @command()
    def github_settings(self) -> None:
        """Make the repo's GitHub settings match the bakebook; with --dry-run, list the changes only."""
        dry_run = self.ctx.obj.dry_run
        changes = plan(self._get_github_settings(), Gh())
        if not changes:
            print("GitHub settings already match; nothing to change")
        for change in changes:
            if not dry_run:
                change.apply()
            print(f"{'would ' if dry_run else ''}{change.description}")
