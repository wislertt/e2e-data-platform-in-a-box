# Bake in this repo

How this repo extends bake (the `bakefile` package: the `bake` CLI and the `bakelib` library), for the facts its source does not show at a glance.

## Where the source is

- The locked version is the `bakefile` entry in `uv.lock`. Its source is in the root `.venv`: `.venv/lib/python3.15/site-packages/bake/` (the CLI, `command`, `console`, `Bakebook`) and `.../bakelib/` (the Spaces and bakebooks the root and the leaves inherit).
- Import `command`, `console`, `spawn_env` and `strip_ansi` from `bake`, not `bakelib`.
- Bitwarden secrets support is `FnoxSpace` in `bakelib/spaces/misc/fnox.py`.

## Commands

- `@command(group_name="handoff", name="save")` makes `bake handoff save`.
- A bakebook field reads the env var of the same name, upper-cased (pydantic settings): `compose_project_name` reads `COMPOSE_PROJECT_NAME`, with no parsing code.
- A command fails cleanly with `console.error(..., markup=False)` then `raise typer.Exit(1)`. A raised exception prints a full traceback.
- `bake -n <command>` prints the commands it would run without running them, the cheapest check of what a command does without Docker.

## Leaves

- `bake leaf new <group>/<name> --description ...` creates a Python leaf and prints the steps left by hand.
- The root lists every leaf in `CORE_LEAVES` or `JOB_LEAVES` in `bakefile.py`; `root_bakebook()` passes them to `MetaBakebook` as `sub_bakebooks`, at construction, because class attributes fail ruff `RUF012` and pydantic.
- The root overrides bakelib's private `MetaBakebook._run_foreach` to run `uv sync` in a leaf with no `.venv`, since bake's own first-use sync cannot import the leaf's package in the same process. Recheck it on every bakefile upgrade.
- A leaf with no `pyproject.toml` (`consumer/site`) runs in the root's environment, so root `ruff`, `ty` and `deptry` check it.

## Managed files

- A file headed `managed by bakefile` is written by bake. `bake mc view <path>` shows the blocks you may edit; bake refuses a change anywhere else. `docs/agents/steering.md` › Maintenance rules gives the order for fixing a wrong managed line.
- After a hand edit to an editable block, `bake lint` rewrites its hash in `bake.lock` and passes; commit `bake.lock` with the edit.

## Lint

- `bake lint` runs `ruff format` and `ruff check --fix` as fixers that exit non-zero when they change a file, so the first run after an edit can fail on a fix alone. Run it again: the second run checks the fixed files.
