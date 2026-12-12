"""A stand-in for the `gh` CLI that serves `gh api` and `gh release` from a JSON file of one repo's settings, releases
and other repos' metadata; release assets are files beside it."""

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

STATE = Path(os.environ["FAKE_GH_STATE"])
ASSETS = STATE.parent / "release-assets"


def not_found() -> None:
    print(json.dumps({"message": "Not Found", "status": "404"}))
    print("gh: Not Found (HTTP 404)", file=sys.stderr)
    raise SystemExit(1)


def labels(state: dict[str, Any], method: str, rest: list[str], body: Any) -> Any:
    if method == "GET" and not rest:
        return state["labels"]
    if method == "POST" and not rest:
        state["labels"].append(body)
        return body
    if method == "PATCH" and len(rest) == 1:
        for label in state["labels"]:
            if label["name"].lower() == unquote(rest[0]).lower():
                new_name = body.pop("new_name", label["name"])
                label.update(body, name=new_name)
                return label
    return not_found()


def rulesets(state: dict[str, Any], method: str, rest: list[str], body: Any) -> Any:
    rulesets = state["rulesets"]
    if method == "GET" and not rest:
        return [{"id": r["id"], "name": r["name"]} for r in rulesets]
    if method == "POST" and not rest:
        ruleset = {**body, "id": len(rulesets) + 1, "source_type": "Repository"}
        rulesets.append(ruleset)
        return ruleset
    matches = [r for r in rulesets if rest and str(r["id"]) == rest[0]]
    if not matches:
        return not_found()
    if method == "GET":
        return matches[0]
    if method == "PUT":
        matches[0].update(body)
        return matches[0]
    return not_found()


def pages(state: dict[str, Any], method: str, rest: list[str], body: Any) -> Any:
    if method == "GET":
        return state["pages"] or not_found()
    state["pages"] = {"build_type": body["build_type"], "source": body["source"]}
    return state["pages"]


def environments(state: dict[str, Any], method: str, rest: list[str], body: Any) -> Any:
    envs = state["environments"]
    if method == "GET" and not rest:
        return {"total_count": len(envs), "environments": envs}
    if method == "PUT" and len(rest) == 1:
        users = {u["id"]: u for u in state["users"]}
        reviewers = [
            {"type": r["type"], "reviewer": users[r["id"]]}
            for r in body.get("reviewers") or []
        ]
        rules = (
            [{"type": "required_reviewers", "reviewers": reviewers}]
            if reviewers
            else []
        )
        env = {"name": rest[0], "protection_rules": rules}
        state["environments"] = [e for e in envs if e["name"] != rest[0]] + [env]
        return env
    return not_found()


ROUTES = {
    "labels": labels,
    "rulesets": rulesets,
    "pages": pages,
    "environments": environments,
}


def option(args: list[str], name: str) -> str | None:
    return args[args.index(name) + 1] if name in args else None


def release(args: list[str]) -> Any:
    state = json.loads(STATE.read_text())
    action, tag = args[0], args[1]
    if option(args, "--repo") != state["repo"]:
        return release_not_found()
    releases = state["releases"]
    if action == "create":
        state["writes"].append(f"release create {tag}")
        releases[tag] = {
            "prerelease": "--prerelease" in args,
            "latest": "--latest=false" not in args,
            "assets": [],
        }
        (ASSETS / tag).mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state))
        return None
    if tag not in releases:
        return release_not_found()
    assets = releases[tag]["assets"]
    if action == "view":
        assert option(args, "--json") == "assets", args
        return {"assets": [{"name": name} for name in assets]}
    if action == "upload":
        file = Path(args[2])
        assert file.name not in assets, f"asset {file.name} already exists"
        shutil.copyfile(file, ASSETS / tag / file.name)
        assets.append(file.name)
    elif action == "download":
        name, folder = option(args, "--pattern"), option(args, "--dir")
        assert name is not None and name in assets and folder is not None, args
        shutil.copyfile(ASSETS / tag / name, Path(folder) / name)
        return None
    elif action == "delete-asset":
        assert "--yes" in args and args[2] in assets, args
        (ASSETS / tag / args[2]).unlink()
        assets.remove(args[2])
    else:
        raise AssertionError(f"unexpected gh release {action}")
    state["writes"].append(f"release {action} {tag}")
    STATE.write_text(json.dumps(state))
    return None


def release_not_found() -> None:
    print("release not found", file=sys.stderr)
    raise SystemExit(1)


def main(args: list[str]) -> Any:
    if args[0] == "release":
        return release(args[1:])
    assert args[0] == "api", args
    method, path, paginate, body = "GET", "", False, None
    i = 1
    while i < len(args):
        arg = args[i]
        if arg in ("-X", "--method"):
            method, i = args[i + 1], i + 1
        elif arg == "--input":
            body, i = json.loads(sys.stdin.read()), i + 1
        elif arg == "--paginate":
            paginate = True
        elif arg == "--slurp":
            pass
        else:
            path = arg
        i += 1
    state = json.loads(STATE.read_text())
    parts = urlsplit(path).path.strip("/").split("/")
    if method != "GET":
        state["writes"].append(f"{method} {'/'.join(parts)}")
    if parts[0] == "repos" and len(parts) == 3:
        name = f"{parts[1]}/{parts[2]}".lower()
        matches = [r for n, r in state["repos"].items() if n.lower() == name]
        result = matches[0] if matches else not_found()
    elif parts[0] == "users":
        matches = [u for u in state["users"] if u["login"] == parts[1]]
        result = matches[0] if matches else not_found()
    else:
        owner, repo, kind, *rest = parts[1:]
        if f"{owner}/{repo}" != state["repo"] or kind not in ROUTES:
            return not_found()
        result = ROUTES[kind](state, method, rest, body)
    STATE.write_text(json.dumps(state))
    return [result] if paginate else result


if __name__ == "__main__":
    if (output := main(sys.argv[1:])) is not None:
        print(json.dumps(output))
