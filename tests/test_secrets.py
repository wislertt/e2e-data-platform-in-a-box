import re
from pathlib import Path

import yaml

REPO = Path(__file__).parent.parent
SECRETS_FILE = REPO / "undercurrents/security/secrets.yaml"
WORKFLOW_SECRET = re.compile(r"secrets\.([A-Za-z0-9_]+)")


def listed_secrets() -> dict[str, dict[str, str]]:
    return yaml.safe_load(SECRETS_FILE.read_text())["secrets"]


def test_lists_the_docker_hub_token_and_the_claude_key_with_a_purpose() -> None:
    secrets = listed_secrets()

    assert {
        "DOCKERHUB_USERNAME",
        "DOCKERHUB_TOKEN",
        "ANTHROPIC_API_KEY",
    } <= secrets.keys()
    assert all(entry["purpose"].strip() for entry in secrets.values())


def test_p0_runs_with_no_secret_set() -> None:
    assert [
        name for name, entry in listed_secrets().items() if entry["needed_from"] == "P0"
    ] == []


def test_every_secret_a_workflow_reads_is_listed() -> None:
    read = {
        name
        for path in (REPO / ".github/workflows").glob("*.y*ml")
        for name in WORKFLOW_SECRET.findall(path.read_text())
    }

    assert read - {"GITHUB_TOKEN"} <= listed_secrets().keys()
