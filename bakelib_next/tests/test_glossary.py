from pathlib import Path

from conftest import RunBake

BAKEFILE = """\
from bakelib import LocalMarkdownTrackerFactory
from bakelib.factories import GlossaryTerm, GlossaryTopic
from bakelib_next import GlossaryLayoutFactory


class ProjectBakebook(LocalMarkdownTrackerFactory, GlossaryLayoutFactory):
    bake_manage_content = True
{topics}

bakebook = ProjectBakebook()
"""
SHARED_TOPICS = """
    def _get_glossary_topics(self) -> list[GlossaryTopic]:
        return [GlossaryTopic("Shop", terms=(GlossaryTerm("Order", "A request to buy."),))]
"""


def sync(run_bakefile: RunBake, topics: str = "") -> None:
    code, output = run_bakefile(BAKEFILE.format(topics=topics), "mc", "sync")
    assert code == 0, output


def test_without_a_shared_glossary_the_repo_has_one_root_glossary_and_no_map(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile)

    assert not (project / "GLOSSARY-MAP.md").exists()
    assert not (project / "docs/reference/SHARED-GLOSSARY.md").exists()
    for path in (
        "AGENTS.md",
        "CONTRIBUTING.md",
        "docs/agents/domain.md",
        "docs/agents/steering.md",
    ):
        text = (project / path).read_text()
        assert "GLOSSARY-MAP" not in text, path
        assert "Shared glossary" not in text, path
    assert (
        "**`GLOSSARY.md`** at the repo root."
        in (project / "docs/agents/domain.md").read_text()
    )
    assert (
        "Read `GLOSSARY.md` before naming" in (project / "CONTRIBUTING.md").read_text()
    )
    assert "**Domain docs**: single-context." in (project / "AGENTS.md").read_text()
    assert "| `GLOSSARY.md` " in (project / "docs/agents/steering.md").read_text()


def test_with_a_shared_glossary_the_own_glossary_sits_beside_it_in_reference(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile, SHARED_TOPICS)

    glossary_map = (project / "GLOSSARY-MAP.md").read_text()
    assert "(./docs/reference/SHARED-GLOSSARY.md)" in glossary_map
    assert "[GLOSSARY.md](./docs/reference/GLOSSARY.md)" in glossary_map
    assert "(./GLOSSARY.md)" not in glossary_map
    domain = (project / "docs/agents/domain.md").read_text()
    assert "├── docs/reference/GLOSSARY.md " in domain
    assert "├── GLOSSARY.md " not in domain
    assert "**Domain docs**: multi-context." in (project / "AGENTS.md").read_text()


def test_dropping_the_shared_glossary_deletes_the_map(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile, SHARED_TOPICS)
    sync(run_bakefile)

    assert not (project / "GLOSSARY-MAP.md").exists()


def test_sync_writes_the_own_glossary_from_the_starter_once(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile)
    assert (project / "GLOSSARY.md").read_text().startswith("# Glossary\n")

    (project / "GLOSSARY.md").write_text("# Shop\n\n**Order**:\nA request to buy.\n")
    sync(run_bakefile)

    assert (
        project / "GLOSSARY.md"
    ).read_text() == "# Shop\n\n**Order**:\nA request to buy.\n"
    assert "GLOSSARY.md" not in (project / "bake.lock").read_text()


def test_the_own_glossary_moves_with_the_shared_glossary(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile)
    (project / "GLOSSARY.md").write_text("# Shop\n")

    sync(run_bakefile, SHARED_TOPICS)
    assert not (project / "GLOSSARY.md").exists()
    assert (project / "docs/reference/GLOSSARY.md").read_text() == "# Shop\n"

    sync(run_bakefile)
    assert not (project / "docs/reference/GLOSSARY.md").exists()
    assert (project / "GLOSSARY.md").read_text() == "# Shop\n"


def test_lint_flags_an_own_glossary_out_of_place_or_missing(
    run_bakefile: RunBake, project: Path
) -> None:
    sync(run_bakefile)
    source = BAKEFILE.format(topics="")
    (project / "docs/reference/GLOSSARY.md").write_text("# Shop\n")

    code, output = run_bakefile(
        source, "lint", "--no-tiers", "--include", "own-glossary", "--verbose"
    )
    assert code != 0
    assert "docs/reference/GLOSSARY.md: also exists beside GLOSSARY.md" in output

    (project / "GLOSSARY.md").unlink()
    code, output = run_bakefile(
        source, "lint", "--no-tiers", "--include", "own-glossary", "--verbose"
    )
    assert code != 0
    assert "belongs at GLOSSARY.md; run `bake mc sync` to move it" in output

    (project / "docs/reference/GLOSSARY.md").unlink()
    code, output = run_bakefile(
        source, "lint", "--no-tiers", "--include", "own-glossary", "--verbose"
    )
    assert code != 0
    assert "GLOSSARY.md: missing" in output
