"""#230: what the factory creates carries the team's labels, assignees and reviewers. Failures are notes."""

OWNERS = """
[issues]
labels = ["team:data"]
assignees = ["@me"]

[pr]
labels = ["team:data"]
assignees = ["ghost"]
reviewers = ["acme/data"]
"""


def test_factory_issues_jobs_and_prs_carry_their_owners(world):
    world.configure(OWNERS)
    world.set_gh(lambda state: state.update(labels=["extra"]))
    made = world.cli("issue", "create", "--queue", "--label", "extra", "--label", "nope", "Build", "it",
                     input="Please.")
    assert made.returncode == 0, made.stderr
    number = made.stdout.strip().rsplit("/", 1)[1]
    assert world.labels(number) == ["factory", "team:data", "extra"]
    assert [a["login"] for a in world.gh["issues"][number]["assignees"]] == ["operator"]
    assert world.calls("label create")[0][:3] == ["label", "create", "team:data"]
    assert not [c for c in world.calls("label create") if "--force" in c or "nope" in c]
    assert "label nope doesn't exist" in made.stderr

    unassigned = world.issue(title="Second thing")
    world.create(unassigned)
    assert [a["login"] for a in world.gh["issues"][str(unassigned)]["assignees"]] == ["operator"]
