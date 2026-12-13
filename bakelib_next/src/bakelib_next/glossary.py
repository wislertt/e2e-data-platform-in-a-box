from functools import partial
from pathlib import Path

import typer
from bake import console
from bakelib import BaseFactory
from bakelib.factories.steering import (
    BAKE_ROWS,
    GLOSSARY_MAP,
    STEERING_MD,
    SteeringRow,
    render_rows,
)
from bakelib.managed_content import EXIT_ERROR, ManagedFile
from bakelib.managed_content.engine import ManagedContentError
from bakelib.spaces.base import LintStep, LintSteps, ManagedSyncStep

GLOSSARY_MD = "GLOSSARY.md"
DOMAIN_MD = "docs/agents/domain.md"
AGENTS_MD = "AGENTS.md"
CONTRIBUTING_MD = "CONTRIBUTING.md"
OWN_GLOSSARY_BESIDE_SHARED = "docs/reference/GLOSSARY.md"

Edit = tuple[str, str]

_TREE_MAP = "├── GLOSSARY-MAP.md                      ← where every glossary lives\n"
_TREE_OWN = "├── GLOSSARY.md                          ← this repo's own terms\n"

_SINGLE_GLOSSARY_DOMAIN: tuple[Edit, ...] = (
    (
        "- **`GLOSSARY-MAP.md`** at the repo root, and every glossary it lists.",
        "- **`GLOSSARY.md`** at the repo root.",
    ),
    (
        (
            "`GLOSSARY-MAP.md` at the root lists every glossary this repo uses, each with its path.\n"
            "\n"
            "- **A Shared glossary**, when the map lists one (`docs/reference/SHARED-GLOSSARY.md`): "
            "terms this repo shares with other repos. bake writes it, so never edit it or add terms "
            "to it; `bake mc sync` reverts any change.\n"
            "- **This repo's own glossaries**: every other entry in the map, wherever the map says "
            "they live. New terms go in one of these.\n"
        ),
        "`GLOSSARY.md` at the root holds this repo's terms. New terms go in it.\n",
    ),
    (_TREE_MAP, ""),
    (
        (
            "use the term as defined in the glossaries `GLOSSARY-MAP.md` lists. Don't drift to "
            "synonyms a glossary explicitly avoids."
        ),
        "use the term as defined in `GLOSSARY.md`. Don't drift to synonyms it explicitly avoids.",
    ),
    (
        "If the concept you need isn't in any of them yet",
        "If the concept you need isn't in it yet",
    ),
    (
        "which adds it to this repo's own glossary, never to a Shared glossary",
        "which adds it to `GLOSSARY.md`",
    ),
)
_SHARED_GLOSSARY_DOMAIN: tuple[Edit, ...] = (
    (
        _TREE_OWN,
        (
            "├── docs/reference/GLOSSARY.md           ← this repo's own terms\n"
            "├── docs/reference/SHARED-GLOSSARY.md    ← terms shared with other repos\n"
        ),
    ),
)
_SINGLE_GLOSSARY_AGENTS: tuple[Edit, ...] = (
    ("- **Domain docs**: multi-context.", "- **Domain docs**: single-context."),
)
_SINGLE_GLOSSARY_CONTRIBUTING: tuple[Edit, ...] = (
    (
        "- Read `GLOSSARY-MAP.md` and the glossaries it lists before naming something new.",
        "- Read `GLOSSARY.md` before naming something new.",
    ),
)
_GLOSSARY_MAP_ROW = "`GLOSSARY-MAP.md` and the glossaries it lists"
GLOSSARY_STARTER = """# Glossary

The words this repo uses for its domain. Write each term as its name in bold with a colon, a definition of one or two sentences on the next line, and an optional `_Avoid_:` line naming the synonyms not to use.
"""


class GlossaryLayoutFactory(BaseFactory):
    """Write `GLOSSARY-MAP.md` only beside a Shared glossary; otherwise the repo has one root `GLOSSARY.md`.

    With a Shared glossary, the repo's own glossary sits beside it in `docs/reference/`. bake
    creates or moves the own glossary to its place but never manages its content, so term
    edits stay out of `bake.lock`.
    """

    def _own_glossary(self) -> str:
        return (
            OWN_GLOSSARY_BESIDE_SHARED if self._get_glossary_topics() else GLOSSARY_MD
        )

    def _get_managed_sync_steps(self) -> dict[str, ManagedSyncStep]:
        return {
            **super()._get_managed_sync_steps(),
            "own-glossary": self._place_own_glossary,
        }

    def _get_lint_steps(self, **options: object) -> LintSteps:
        check = partial(LintStep, tier="fast", at="pre-format", parallel=True)
        step = check(
            self._check_own_glossary, help="Check the repo's own glossary is in place"
        )
        return (
            super()
            ._get_lint_steps(**options)
            .add(self._if_managed({"own-glossary": step}))
        )

    def _place_own_glossary(self, *, dry_run: bool, force: bool) -> None:
        root, want = Path.cwd(), self._own_glossary()
        other = _other_place(want)
        if (root / want).is_file():
            if (root / other).is_file():
                _fail(_both_problem(want, other))
            return
        if (root / other).is_file():
            if dry_run:
                console.info(f"would move {other} to {want}", markup=False)
                return
            (root / want).parent.mkdir(parents=True, exist_ok=True)
            (root / other).rename(root / want)
            console.success(f"{want}: moved from {other}", markup=False)
            return
        if dry_run:
            console.info(f"would write {want}", markup=False)
            return
        (root / want).parent.mkdir(parents=True, exist_ok=True)
        (root / want).write_text(GLOSSARY_STARTER, encoding="utf-8")
        console.success(f"{want}: written from the starter", markup=False)

    def _check_own_glossary(self) -> None:
        root, want = Path.cwd(), self._own_glossary()
        other = _other_place(want)
        if (root / want).is_file() and (root / other).is_file():
            _fail(_both_problem(want, other))
        if (root / other).is_file():
            _fail(
                f"{other}: the repo's own glossary belongs at {want}; run `bake mc sync` to move it"
            )
        if not (root / want).is_file():
            _fail(f"{want}: missing; run `bake mc sync` to write it")

    def _get_managed_files(self) -> dict[str, ManagedFile]:
        files = super()._get_managed_files()
        if self._get_glossary_topics():
            files[GLOSSARY_MAP] = files[GLOSSARY_MAP].set_default(
                "repo",
                f"- [GLOSSARY.md](./{OWN_GLOSSARY_BESIDE_SHARED}): this repo's own terms\n",
            )
            files[DOMAIN_MD] = _patched(files[DOMAIN_MD], _SHARED_GLOSSARY_DOMAIN)
            return files
        del files[GLOSSARY_MAP]
        files[DOMAIN_MD] = _patched(files[DOMAIN_MD], _SINGLE_GLOSSARY_DOMAIN)
        files[AGENTS_MD] = _patched(files[AGENTS_MD], _SINGLE_GLOSSARY_AGENTS)
        files[CONTRIBUTING_MD] = _patched(
            files[CONTRIBUTING_MD], _SINGLE_GLOSSARY_CONTRIBUTING
        )
        files[STEERING_MD] = self._single_glossary_steering_md()
        return files

    def _single_glossary_steering_md(self) -> ManagedFile:
        steering = ManagedFile("bakelib.factories", "steering.md").take_over_hand_file()
        if retro := self._get_retro_read_steps():
            # the read steps run on into the template's own steps, so no blank line
            steering = steering.insert("retro_read", f"{retro.strip()}\n")
        rows = [
            _single_glossary_row(row)
            for row in [*BAKE_ROWS, *self._get_tracker_steering_rows()]
        ]
        return steering.insert("rows", render_rows(rows))


def _single_glossary_row(row: SteeringRow) -> SteeringRow:
    if row.file != _GLOSSARY_MAP_ROW:
        return row
    return SteeringRow(f"`{GLOSSARY_MD}`", row.load, row.read_by, row.edit_when)


def _patched(managed_file: ManagedFile, edits: tuple[Edit, ...]) -> ManagedFile:
    text = managed_file.read_template()
    for old, new in edits:
        if old not in text:
            # a bakefile upgrade reworded the template, so this patch needs updating
            raise ManagedContentError(
                f"template {managed_file.key}: patch text not found: {old!r}"
            )
        text = text.replace(old, new)
    patched = ManagedFile.from_text(
        text,
        package=managed_file.package,
        name=managed_file.name,
        location=managed_file.location,
    )
    if managed_file.hand_takeover:
        patched = patched.take_over_hand_file(
            managed_file.takeover_block, until=managed_file.takeover_until
        )
    for old_block, into in managed_file.moved_blocks:
        patched = patched.move_block(old_block, into)
    return patched


def _other_place(want: str) -> str:
    return (
        GLOSSARY_MD
        if want == OWN_GLOSSARY_BESIDE_SHARED
        else OWN_GLOSSARY_BESIDE_SHARED
    )


def _both_problem(want: str, other: str) -> str:
    return (
        f"{other}: also exists beside {want}; move its terms into {want} and delete it"
    )


def _fail(message: str) -> None:
    console.error(message, markup=False)
    raise typer.Exit(EXIT_ERROR)
