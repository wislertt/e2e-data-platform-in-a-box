from conftest import FakeGitHub, RunBake

DEPLOY_D = 'Label("deploy-d", color="0e8a16", description="Deploy the PR to d")'


def test_dry_run_lists_a_missing_label_and_changes_nothing(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    code, output = run_bake(
        f'GitHubSettings(repo="owner/repo", labels=[{DEPLOY_D}])',
        "--dry-run",
        "github-settings",
    )

    assert code == 0, output
    assert "would create label deploy-d" in output
    assert github["writes"] == []


def test_a_run_creates_a_missing_label(github: FakeGitHub, run_bake: RunBake) -> None:
    code, output = run_bake(
        f'GitHubSettings(repo="owner/repo", labels=[{DEPLOY_D}])', "github-settings"
    )

    assert code == 0, output
    assert github["labels"] == [
        {"name": "deploy-d", "color": "0e8a16", "description": "Deploy the PR to d"}
    ]


def test_a_label_with_another_color_or_description_is_updated(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(labels=[{"name": "Deploy-D", "color": "ffffff", "description": ""}])

    code, output = run_bake(
        f'GitHubSettings(repo="owner/repo", labels=[{DEPLOY_D}])', "github-settings"
    )

    assert code == 0, output
    assert "update label deploy-d" in output
    assert github["labels"] == [
        {"name": "deploy-d", "color": "0e8a16", "description": "Deploy the PR to d"}
    ]


GH_PAGES = 'GitHubSettings(repo="owner/repo", pages=Pages(branch="gh-pages"))'
GH_PAGES_STATE = {"build_type": "legacy", "source": {"branch": "gh-pages", "path": "/"}}


def test_a_run_turns_pages_on_in_branch_mode(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    code, output = run_bake(GH_PAGES, "github-settings")

    assert code == 0, output
    assert "turn on pages from branch gh-pages" in output
    assert github["pages"] == GH_PAGES_STATE


def test_a_run_moves_pages_from_actions_to_branch_mode(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(
        pages={"build_type": "workflow", "source": {"branch": "main", "path": "/"}}
    )

    code, output = run_bake(GH_PAGES, "github-settings")

    assert code == 0, output
    assert "set pages to branch gh-pages" in output
    assert github["pages"] == GH_PAGES_STATE


ENVS = (
    'GitHubSettings(repo="owner/repo", environments=['
    'Environment("d"), Environment("p", reviewers=["octocat"])])'
)
OCTOCAT = {"login": "octocat", "id": 583231}


def test_a_run_creates_environments_with_required_approval(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(users=[OCTOCAT])

    code, output = run_bake(ENVS, "github-settings")

    assert code == 0, output
    assert "create environment p with required approval by octocat" in output
    assert github["environments"] == [
        {"name": "d", "protection_rules": []},
        {
            "name": "p",
            "protection_rules": [
                {
                    "type": "required_reviewers",
                    "reviewers": [{"type": "User", "reviewer": OCTOCAT}],
                }
            ],
        },
    ]


def test_a_run_sets_the_approval_on_an_existing_environment(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(
        users=[OCTOCAT],
        environments=[
            {"name": "d", "protection_rules": []},
            {"name": "p", "protection_rules": []},
        ],
    )

    code, output = run_bake(ENVS, "github-settings")

    assert code == 0, output
    assert "set environment p to required approval by octocat" in output
    assert github["writes"] == ["PUT repos/owner/repo/environments/p"]


MAIN_RULESET = (
    'GitHubSettings(repo="owner/repo", rulesets=[Ruleset("main", include=["~DEFAULT_BRANCH"],'
    ' rules=[{"type": "deletion"}, {"type": "non_fast_forward"}])])'
)
MAIN_RULESET_STATE = {
    "id": 1,
    "name": "main",
    "target": "branch",
    "source_type": "Repository",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
    "rules": [{"type": "non_fast_forward"}, {"type": "deletion"}],
    "bypass_actors": [],
}


def test_a_run_creates_a_missing_ruleset(github: FakeGitHub, run_bake: RunBake) -> None:
    code, output = run_bake(MAIN_RULESET, "github-settings")

    assert code == 0, output
    assert "create ruleset main" in output
    (ruleset,) = github["rulesets"]
    assert ruleset["conditions"] == MAIN_RULESET_STATE["conditions"]
    assert ruleset["rules"] == [{"type": "deletion"}, {"type": "non_fast_forward"}]


def test_a_ruleset_github_reports_with_its_own_fields_and_order_is_left_alone(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(rulesets=[MAIN_RULESET_STATE])

    code, output = run_bake(MAIN_RULESET, "github-settings")

    assert code == 0, output
    assert github["writes"] == []


def test_a_ruleset_with_other_rules_is_replaced(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(rulesets=[MAIN_RULESET_STATE | {"rules": [{"type": "deletion"}]}])

    code, output = run_bake(MAIN_RULESET, "github-settings")

    assert code == 0, output
    assert "update ruleset main" in output
    assert github["writes"] == ["PUT repos/owner/repo/rulesets/1"]


ALL = (
    'GitHubSettings(repo="owner/repo",'
    f" labels=[{DEPLOY_D}],"
    ' rulesets=[Ruleset("main", include=["~DEFAULT_BRANCH"], rules=[{"type": "deletion"}])],'
    ' pages=Pages(branch="gh-pages"),'
    ' environments=[Environment("p", reviewers=["octocat"])])'
)


def test_dry_run_on_an_empty_repo_lists_every_change(
    github: FakeGitHub, run_bake: RunBake
) -> None:
    github.update(users=[OCTOCAT])

    code, output = run_bake(ALL, "--dry-run", "github-settings")

    assert code == 0, output
    assert output.splitlines() == [
        "would create label deploy-d",
        "would create ruleset main",
        "would turn on pages from branch gh-pages",
        "would create environment p with required approval by octocat",
    ]
    assert github["writes"] == []


def test_a_second_run_changes_nothing(github: FakeGitHub, run_bake: RunBake) -> None:
    github.update(users=[OCTOCAT])
    run_bake(ALL, "github-settings")
    github.update(writes=[])

    code, output = run_bake(ALL, "github-settings")

    assert code == 0, output
    assert output == "GitHub settings already match; nothing to change\n"
    assert github["writes"] == []
